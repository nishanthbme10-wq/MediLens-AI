
import re
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from pypdf import PdfReader

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
)
from supabase import Client

from app.core.dependencies import get_user_supabase_client
from app.core.security import get_current_user


router = APIRouter(
    prefix="/reports",
    tags=["Medical Reports"],
)

BUCKET_NAME = "medical-reports"
MAX_FILE_SIZE = 10 * 1024 * 1024


# ==========================================
# COMMON HELPER FUNCTIONS
# ==========================================

def get_patient_id(supabase: Client, current_user):
    response = (
        supabase.table("patients")
        .select("id")
        .eq("user_id", str(current_user.id))
        .limit(1)
        .execute()
    )

    if not response.data:
        raise HTTPException(
            status_code=404,
            detail="Patient profile not found.",
        )

    return response.data[0]["id"]


def get_owned_report(
    supabase: Client,
    current_user,
    report_id: int,
):
    patient_id = get_patient_id(supabase, current_user)

    response = (
        supabase.table("medical_reports")
        .select("*")
        .eq("id", report_id)
        .eq("patient_id", patient_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise HTTPException(
            status_code=404,
            detail="Report not found.",
        )

    return response.data[0]


def extract_pdf_content(pdf_content: bytes):
    if not pdf_content:
        raise HTTPException(
            status_code=422,
            detail="PDF file is empty.",
        )

    try:
        reader = PdfReader(BytesIO(pdf_content))

        if reader.is_encrypted:
            raise HTTPException(
                status_code=422,
                detail="Password-protected PDFs are not supported.",
            )

        pages = []

        for page_number, page in enumerate(
            reader.pages,
            start=1,
        ):
            pages.append({
                "page": page_number,
                "text": (page.extract_text() or "").strip(),
            })

        full_text = "\n\n".join(
            page["text"] for page in pages
        )

        return pages, full_text

    except HTTPException:
        raise

    except Exception as e:
        print("PDF READING ERROR:", repr(e))

        raise HTTPException(
            status_code=422,
            detail="Unable to read this PDF file.",
        )


# ==========================================
# LABORATORY VALUE PARSER
# ==========================================

def parse_lab_results(extracted_text: str):
    """
    Supported row format:
    Test Name  Result  Unit  Reference Range

    Example:
    Hemoglobin 14.2 g/dL 13.0–17.0

    Unsupported formats are skipped rather than guessed.
    """

    pattern = re.compile(
        r"^\s*"
        r"(?P<test_name>[A-Za-z][A-Za-z0-9 /().,_-]*?)"
        r"\s+"
        r"(?P<value>\d+(?:\.\d+)?)"
        r"\s+"
        r"(?P<unit>\S+)"
        r"\s+"
        r"(?P<low>\d+(?:\.\d+)?)"
        r"\s*[–—-]\s*"
        r"(?P<high>\d+(?:\.\d+)?)"
        r"\s*$",
        re.MULTILINE,
    )

    results = []
    seen = set()

    for match in pattern.finditer(extracted_text):

        test_name = match.group("test_name").strip()
        value = float(match.group("value"))
        unit = match.group("unit")

        low = float(match.group("low"))
        high = float(match.group("high"))

        # Ignore invalid reference ranges
        if low > high:
            continue

        # Prevent duplicate rows within the same extraction
        duplicate_key = (
            test_name.lower(),
            value,
            unit.lower(),
            low,
            high,
        )

        if duplicate_key in seen:
            continue

        seen.add(duplicate_key)

        results.append({
            "test_name": test_name,
            "result_value": value,
            "unit": unit,
            "reference_range": (
                f"{match.group('low')}–{match.group('high')}"
            ),
            "interpretation": None,
        })

    return results


# ==========================================
# 1. UPLOAD MEDICAL REPORT
# ==========================================

@router.post("/upload")
async def upload_medical_report(
    file: UploadFile = File(...),
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    storage_path = None
    upload_completed = False

    try:
        if file.content_type != "application/pdf":
            raise HTTPException(
                status_code=400,
                detail="Only PDF files are allowed.",
            )

        file_content = await file.read(MAX_FILE_SIZE + 1)

        if not file_content:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file is empty.",
            )

        if len(file_content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File size must not exceed 10 MB.",
            )

        if not file_content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file.",
            )

        patient_id = get_patient_id(supabase, current_user)

        safe_filename = f"{uuid4()}.pdf"
        storage_path = f"{current_user.id}/{safe_filename}"

        supabase.storage.from_(BUCKET_NAME).upload(
            path=storage_path,
            file=file_content,
            file_options={
                "content-type": "application/pdf",
                "upsert": "false",
            },
        )

        upload_completed = True

        report_response = (
            supabase.table("medical_reports")
            .insert({
                "patient_id": patient_id,
                "file_name": Path(
                    file.filename or "report.pdf"
                ).name,
                "storage_path": storage_path,
                "report_type": "laboratory",
                "status": "uploaded",
            })
            .execute()
        )

        return {
            "status": "success",
            "message": "Medical report uploaded successfully.",
            "report": (
                report_response.data[0]
                if report_response.data
                else None
            ),
        }

    except HTTPException:
        raise

    except Exception as e:
        print("REPORT UPLOAD ERROR:", repr(e))

        if upload_completed and storage_path:
            try:
                supabase.storage.from_(BUCKET_NAME).remove(
                    [storage_path]
                )
            except Exception as cleanup_error:
                print("STORAGE CLEANUP ERROR:", repr(cleanup_error))

        raise HTTPException(
            status_code=500,
            detail="Unable to upload medical report.",
        )

    finally:
        await file.close()


# ==========================================
# 2. GET ALL MY REPORTS
# ==========================================

@router.get("/")
async def get_my_reports(
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    try:
        patient_id = get_patient_id(supabase, current_user)

        response = (
            supabase.table("medical_reports")
            .select("*")
            .eq("patient_id", patient_id)
            .order("uploaded_at", desc=True)
            .execute()
        )

        return {
            "status": "success",
            "total_reports": len(response.data),
            "reports": response.data,
        }

    except HTTPException:
        raise

    except Exception as e:
        print("GET REPORTS ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve reports.",
        )


# ==========================================
# 3. GET INDIVIDUAL REPORT DETAILS
# ==========================================

@router.get("/{report_id}")
async def get_report_details(
    report_id: int,
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    try:
        report = get_owned_report(
            supabase,
            current_user,
            report_id,
        )

        return {
            "status": "success",
            "report": report,
        }

    except HTTPException:
        raise

    except Exception as e:
        print("REPORT DETAILS ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve report details.",
        )


# ==========================================
# 4. SECURE PDF DOWNLOAD
# ==========================================

@router.get("/{report_id}/download")
async def download_report(
    report_id: int,
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    try:
        report = get_owned_report(
            supabase,
            current_user,
            report_id,
        )

        signed_response = (
            supabase.storage
            .from_(BUCKET_NAME)
            .create_signed_url(
                report["storage_path"],
                300,
            )
        )

        signed_url = (
            signed_response.get("signedURL")
            or signed_response.get("signedUrl")
        )

        if not signed_url:
            raise HTTPException(
                status_code=500,
                detail="Unable to generate download link.",
            )

        return {
            "status": "success",
            "file_name": report["file_name"],
            "download_url": signed_url,
            "expires_in_seconds": 300,
        }

    except HTTPException:
        raise

    except Exception as e:
        print("REPORT DOWNLOAD ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to generate report download link.",
        )


# ==========================================
# 5. EXTRACT TEXT FROM PDF
# ==========================================

@router.get("/{report_id}/extract-text")
async def extract_report_text(
    report_id: int,
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    try:
        report = get_owned_report(
            supabase,
            current_user,
            report_id,
        )

        pdf_content = (
            supabase.storage
            .from_(BUCKET_NAME)
            .download(report["storage_path"])
        )

        pages, full_text = extract_pdf_content(pdf_content)

        if not full_text.strip():
            return {
                "status": "no_text_found",
                "message": (
                    "No selectable text found. "
                    "OCR processing is required."
                ),
                "file_name": report["file_name"],
                "total_pages": len(pages),
                "extracted_text": "",
            }

        return {
            "status": "success",
            "message": "PDF text extracted successfully.",
            "report_id": report_id,
            "file_name": report["file_name"],
            "total_pages": len(pages),
            "extracted_pages": pages,
            "extracted_text": full_text,
        }

    except HTTPException:
        raise

    except Exception as e:
        print("PDF TEXT EXTRACTION ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to extract PDF text.",
        )


# ==========================================
# 6. EXTRACT AND SAVE LABORATORY RESULTS
# ==========================================

@router.post("/{report_id}/extract-results")
async def extract_and_save_lab_results(
    report_id: int,
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    try:
        # Verify report belongs to logged-in patient
        report = get_owned_report(
            supabase,
            current_user,
            report_id,
        )

        # Check whether this report was already processed
        existing_response = (
            supabase.table("test_results")
            .select("*")
            .eq("report_id", report_id)
            .execute()
        )

        if existing_response.data:
            return {
                "status": "already_processed",
                "message": "Results have already been extracted.",
                "report_id": report_id,
                "total_results": len(existing_response.data),
                "results": existing_response.data,
            }

        # Download original PDF from private storage
        pdf_content = (
            supabase.storage
            .from_(BUCKET_NAME)
            .download(report["storage_path"])
        )

        # Extract actual PDF text
        pages, full_text = extract_pdf_content(pdf_content)

        if not full_text.strip():
            raise HTTPException(
                status_code=422,
                detail=(
                    "No selectable text found. "
                    "OCR processing is required."
                ),
            )

        # Parse supported laboratory result rows
        parsed_results = parse_lab_results(full_text)

        if not parsed_results:
            raise HTTPException(
                status_code=422,
                detail=(
                    "No supported laboratory result rows found. "
                    "Manual review or OCR may be required."
                ),
            )

        # Prepare records for Supabase
        database_records = []

        for result in parsed_results:
            database_records.append({
                "report_id": report_id,
                "test_name": result["test_name"],
                "result_value": result["result_value"],
                "unit": result["unit"],
                "reference_range": result["reference_range"],
                "interpretation": None,
            })

        # Save extracted results
        save_response = (
            supabase.table("test_results")
            .insert(database_records)
            .execute()
        )

        saved_results = save_response.data or []

        return {
            "status": "success",
            "message": (
                "Laboratory results extracted and saved successfully."
            ),
            "report_id": report_id,
            "file_name": report["file_name"],
            "total_pages": len(pages),
            "total_results": len(saved_results),
            "results": saved_results,
        }

    except HTTPException:
        raise

    except Exception as e:
        print("LAB RESULT EXTRACTION ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to extract and save laboratory results.",
        )
