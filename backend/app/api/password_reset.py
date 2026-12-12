
import httpx

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.core.config import settings

router = APIRouter(prefix="/auth", tags=["Password Reset"])


class PasswordResetRequest(BaseModel):
    access_token: str
    password: str = Field(min_length=8, max_length=128)


@router.get("/reset-password", response_class=HTMLResponse)
def reset_password_page():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>MediLens AI - Reset Password</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                font-family: Arial, sans-serif;
                background: #f3f6fb;
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
                margin: 0;
            }
            .card {
                background: white;
                padding: 30px;
                border-radius: 14px;
                width: 320px;
                box-shadow: 0 5px 25px #0001;
            }
            input, button {
                box-sizing: border-box;
                width: 100%;
                padding: 12px;
                margin-top: 14px;
                border-radius: 7px;
            }
            input { border: 1px solid #ccc; }
            button {
                background: #1769e0;
                color: white;
                border: 0;
                cursor: pointer;
            }
            #message { margin-top: 15px; }
        </style>
    </head>
    <body>
        <div class="card">
            <h2>MediLens AI</h2>
            <h3>Reset your password</h3>
            <form id="resetForm">
                <input
                    type="password"
                    id="password"
                    placeholder="New password (minimum 8 characters)"
                    minlength="8"
                    required
                >
                <input
                    type="password"
                    id="confirmPassword"
                    placeholder="Confirm new password"
                    minlength="8"
                    required
                >
                <button type="submit">Update Password</button>
            </form>
            <p id="message"></p>
        </div>

        <script>
            const params = new URLSearchParams(
                window.location.hash.substring(1)
            );
            const accessToken = params.get("access_token");
            const recoveryType = params.get("type");

            window.history.replaceState(
                null, "", window.location.pathname
            );

            const form = document.getElementById("resetForm");
            const message = document.getElementById("message");

            if (!accessToken || recoveryType !== "recovery") {
                form.style.display = "none";
                message.textContent =
                    "Invalid or expired recovery link. Request a new email.";
            }

            form.addEventListener("submit", async (event) => {
                event.preventDefault();

                const password =
                    document.getElementById("password").value;
                const confirmPassword =
                    document.getElementById("confirmPassword").value;

                if (password !== confirmPassword) {
                    message.textContent = "Passwords do not match.";
                    return;
                }

                try {
                    const response = await fetch(
                        "/auth/reset-password",
                        {
                            method: "POST",
                            headers: {
                                "Content-Type": "application/json"
                            },
                            body: JSON.stringify({
                                access_token: accessToken,
                                password: password
                            })
                        }
                    );

                    const result = await response.json();

                    if (!response.ok) {
                        throw new Error(
                            result.detail || "Password reset failed."
                        );
                    }

                    form.style.display = "none";
                    message.textContent =
                        "Password updated successfully. You can now log in.";
                } catch (error) {
                    message.textContent = error.message;
                }
            });
        </script>
    </body>
    </html>
    """


@router.post("/reset-password")
def update_password(data: PasswordResetRequest):
    try:
        response = httpx.put(
            f"{settings.SUPABASE_URL}/auth/v1/user",
            headers={
                "apikey": settings.SUPABASE_PUBLISHABLE_KEY,
                "Authorization": f"Bearer {data.access_token}",
                "Content-Type": "application/json",
            },
            json={"password": data.password},
            timeout=15,
        )

        if response.status_code != 200:
            raise HTTPException(
                status_code=400,
                detail="Password update failed. Request a fresh recovery email.",
            )

        return {
            "status": "success",
            "message": "Password updated successfully."
        }

    except HTTPException:
        raise
    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Unable to contact authentication service."
        )
