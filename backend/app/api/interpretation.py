
from fastapi import APIRouter, Depends, HTTPException
from supabase import Client

from app.core.dependencies import get_user_supabase_client
from app.core.security import get_current_user
from app.services.interpretation import interpret_multiple_results


router = APIRouter(
    prefix="/interpretation",
    tags=["Clinical Interpretation"],
)


@router.get("/reports/{report_id}")
async def interpret_report_results(
    report_id: int,
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    try:
        # 1. Get logged-in user's patient profile
        patient_response = (
            supabase.table("patients")
            .select("id")
            .eq("user_id", current_user.id)
            .limit(1)
            .execute()
        )

        if not patient_response.data:
            raise HTTPException(
                status_code=404,
                detail="Patient profile not found.",
            )

        patient_id = patient_response.data[0]["id"]

        # 2. Verify report ownership
        report_response = (
            supabase.table("medical_reports")
            .select("id, file_name, patient_id")
            .eq("id", report_id)
            .eq("patient_id", patient_id)
            .limit(1)
            .execute()
        )

        if not report_response.data:
            raise HTTPException(
                status_code=404,
                detail="Report not found.",
            )

        report = report_response.data[0]

        # 3. Retrieve laboratory results
        results_response = (
            supabase.table("test_results")
            .select("*")
            .eq("report_id", report_id)
            .execute()
        )

        if not results_response.data:
            raise HTTPException(
                status_code=404,
                detail="No extracted laboratory results found.",
            )

        original_results = results_response.data

        # 4. Interpret results
        interpreted_results = interpret_multiple_results(
            original_results
        )

        # 5. Save interpretations in Supabase
        updated_count = 0

        for original, interpreted in zip(
            original_results,
            interpreted_results
        ):
            result_id = original.get("id")

            if result_id is None:
                raise HTTPException(
                    status_code=500,
                    detail="Laboratory result ID is missing.",
                )

            supabase.table("test_results").update({
                "interpretation": interpreted["interpretation"]
            }).eq(
                "id", result_id
            ).eq(
                "report_id", report_id
            ).execute()

            updated_count += 1

        # 6. Return response
        return {
            "status": "success",
            "message": "Laboratory interpretation completed and saved.",
            "report_id": report_id,
            "file_name": report["file_name"],
            "total_results": len(interpreted_results),
            "updated_results": updated_count,
            "saved_to_database": True,
            "results": interpreted_results,
            "disclaimer": (
                "Automated reference-range comparison only. "
                "This is not a medical diagnosis. "
                "Clinical review is required."
            ),
        }

    except HTTPException:
        raise

    except Exception as e:
        print("CLINICAL INTERPRETATION ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to interpret and save laboratory results.",
        )
