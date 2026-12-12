
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from supabase import Client

from app.core.dependencies import get_user_supabase_client
from app.core.security import get_current_user

router = APIRouter(prefix="/patients", tags=["Patients"])


class PatientCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    age: int = Field(ge=1, le=120)
    gender: str = Field(min_length=1, max_length=30)


class PatientUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    age: int | None = Field(default=None, ge=1, le=120)
    gender: str | None = Field(default=None, min_length=1, max_length=30)


@router.post("/me")
def create_patient_profile(
    data: PatientCreate,
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    try:
        patient_data = {
            "full_name": data.full_name.strip(),
            "age": data.age,
            "gender": data.gender.strip(),
            "user_id": str(current_user.id),
        }

        response = (
            supabase.table("patients")
            .insert(patient_data)
            .execute()
        )

        return {
            "status": "success",
            "message": "Patient profile created successfully.",
            "patient": response.data[0] if response.data else None,
        }

    except Exception as e:
        error_text = str(e)

        if "23505" in error_text or "duplicate key" in error_text.lower():
            raise HTTPException(
                status_code=409,
                detail="Patient profile already exists for this account.",
            )

        print("PATIENT CREATE ERROR:", repr(e))
        raise HTTPException(
            status_code=500,
            detail="Unable to create patient profile.",
        )


@router.get("/me")
def get_my_patient_profile(
    supabase: Client = Depends(get_user_supabase_client),
):
    try:
        response = (
            supabase.table("patients")
            .select("id, full_name, age, gender, created_at, user_id")
            .limit(1)
            .execute()
        )

        if not response.data:
            return {
                "status": "success",
                "message": "No patient profile found. Create your profile first.",
                "patient": None,
            }

        return {
            "status": "success",
            "patient": response.data[0],
        }

    except Exception as e:
        print("PATIENT PROFILE ERROR:", repr(e))
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve patient profile.",
        )


@router.put("/me")
def update_patient_profile(
    data: PatientUpdate,
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    try:
        update_data = data.dict(exclude_unset=True)

        if not update_data:
            raise HTTPException(
                status_code=400,
                detail="Provide at least one field to update.",
            )

        for field in ("full_name", "gender"):
            if field in update_data and update_data[field] is not None:
                update_data[field] = update_data[field].strip()

        response = (
            supabase.table("patients")
            .update(update_data)
            .eq("user_id", str(current_user.id))
            .select("id, full_name, age, gender, created_at, user_id")
            .execute()
        )

        if not response.data:
            raise HTTPException(
                status_code=404,
                detail="Patient profile not found.",
            )

        return {
            "status": "success",
            "message": "Patient profile updated successfully.",
            "patient": response.data[0],
        }

    except HTTPException:
        raise
    except Exception as e:
        print("PATIENT UPDATE ERROR:", repr(e))
        raise HTTPException(
            status_code=500,
            detail="Unable to update patient profile.",
        )

@router.delete("/me")
def delete_patient_profile(
    supabase: Client = Depends(get_user_supabase_client),
    current_user=Depends(get_current_user),
):
    try:
        # Find the logged-in user's patient profile
        patient_response = (
            supabase.table("patients")
            .select("id")
            .eq("user_id", str(current_user.id))
            .limit(1)
            .execute()
        )

        if not patient_response.data:
            raise HTTPException(
                status_code=404,
                detail="Patient profile not found.",
            )

        patient_id = patient_response.data[0]["id"]

        # Prevent deletion if medical reports exist
        reports_response = (
            supabase.table("medical_reports")
            .select("id")
            .eq("patient_id", patient_id)
            .limit(1)
            .execute()
        )

        if reports_response.data:
            raise HTTPException(
                status_code=409,
                detail="Cannot delete profile while medical reports exist.",
            )

        # Delete only this user's patient profile
        supabase.table("patients").delete().eq(
            "user_id", str(current_user.id)
        ).execute()

        return {
            "status": "success",
            "message": "Patient profile deleted successfully.",
        }

    except HTTPException:
        raise
    except Exception as e:
        print("PATIENT DELETE ERROR:", repr(e))
        raise HTTPException(
            status_code=500,
            detail="Unable to delete patient profile.",
        )

