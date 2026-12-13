
import httpx

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.auth import router as auth_router
from app.api.patients import router as patients_router
from app.api.password_reset import router as password_reset_router
from app.api.reports import router as reports_router
from app.api.interpretation import router as interpretation_router


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Clinical Laboratory Report Interpretation "
        "and Visualization System"
    )
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://medi-lens-ai-psi.vercel.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# API Routers
app.include_router(auth_router)
app.include_router(patients_router)
app.include_router(password_reset_router)
app.include_router(reports_router)
app.include_router(interpretation_router)



@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(STATIC_DIR / "index.html")

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME
    }


@app.get("/health/supabase")
def supabase_health():
    try:
        response = httpx.get(
            f"{settings.SUPABASE_URL}/rest/v1/",
            headers={
                "apikey": settings.SUPABASE_PUBLISHABLE_KEY
            },
            timeout=15
        )

        if response.status_code < 500:
            return {
                "status": "connected",
                "database": "Supabase",
                "message": "Supabase API is reachable"
            }

        raise HTTPException(
            status_code=503,
            detail="Supabase API is unavailable"
        )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail="Unable to reach Supabase"
        )

from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

app.mount(
    "/assets",
    StaticFiles(directory=STATIC_DIR / "assets"),
    name="assets"
)

@app.get("/", include_in_schema=False)
def serve_frontend():
    return FileResponse(STATIC_DIR / "index.html")

