
import httpx

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.supabase import get_supabase_client
from app.core.config import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])

RESET_REDIRECT_URL = "http://127.0.0.1:8000/auth/reset-password"


class SignupRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: str
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class ForgotPasswordRequest(BaseModel):
    email: str


@router.post("/signup")
def signup(data: SignupRequest):
    try:
        supabase = get_supabase_client()

        response = supabase.auth.sign_up({
            "email": data.email.strip().lower(),
            "password": data.password,
            "options": {
                "data": {
                    "full_name": data.full_name.strip()
                }
            }
        })

        user = response.user
        session = response.session

        if not user:
            raise HTTPException(
                status_code=400,
                detail="Signup failed. Please try again."
            )

        return {
            "status": "success",
            "message": (
                "Account created. Please verify your email."
                if not session
                else "Account created successfully."
            ),
            "user": {
                "id": str(user.id),
                "email": user.email
            },
            "access_token": session.access_token if session else None,
            "refresh_token": session.refresh_token if session else None,
            "token_type": "bearer"
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Signup failed. Check your details or email."
        )


@router.post("/login")
def login(data: LoginRequest):
    try:
        supabase = get_supabase_client()

        response = supabase.auth.sign_in_with_password({
            "email": data.email.strip().lower(),
            "password": data.password
        })

        user = response.user
        session = response.session

        if not user or not session:
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password."
            )

        return {
            "status": "success",
            "message": "Login successful.",
            "user": {
                "id": str(user.id),
                "email": user.email
            },
            "access_token": session.access_token,
            "refresh_token": session.refresh_token,
            "token_type": "bearer"
        }

    except HTTPException:
        raise

    except Exception as e:
        print(f"LOGIN ERROR: {type(e).__name__}: {str(e)}")

        raise HTTPException(
            status_code=401,
            detail="Login failed. Check your email and password."
        )


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest):
    try:
        response = httpx.post(
            f"{settings.SUPABASE_URL}/auth/v1/recover",
            params={
                "redirect_to": RESET_REDIRECT_URL
            },
            headers={
                "apikey": settings.SUPABASE_PUBLISHABLE_KEY,
                "Content-Type": "application/json"
            },
            json={
                "email": data.email.strip().lower()
            },
            timeout=20
        )

        if response.status_code == 429:
            raise HTTPException(
                status_code=429,
                detail="Email rate limit reached. Please wait before requesting another reset email."
            )

        if response.status_code not in (200, 204):
            raise HTTPException(
                status_code=400,
                detail="Password reset request failed. Check Supabase Auth settings."
            )

        return {
            "status": "success",
            "message": "If the account exists, a password reset email will be sent."
        }

    except HTTPException:
        raise
    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Unable to contact Supabase authentication service."
        )
