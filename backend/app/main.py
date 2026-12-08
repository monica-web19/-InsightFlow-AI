from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import api_router
from app.config import get_settings
from app.database.migrations import run_schema_migrations
from app.database.session import engine
from app.models import analytics, user  # noqa: F401  Ensure all tables are registered

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and migrate SQLite schema on startup."""
    run_schema_migrations(engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.2.0",
    description="InsightFlow AI — Multi-Agent Data Analyst & Hybrid RAG Workspace",
    lifespan=lifespan,
)

extra_origins = [o.strip().rstrip("/") for o in settings.cors_origins.split(",") if o.strip()]
allowed_origins = list(
    {
        settings.frontend_url.rstrip("/"),
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        *extra_origins,
    }
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(Exception)
async def safe_unhandled_exception_handler(request: Request, exc: Exception):
    if settings.debug:
        raise exc
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )

app.include_router(api_router)


@app.get("/health", tags=["Health"])
def health_check():
    """Service health and configuration readiness probe."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
        "google_oauth_configured": settings.is_google_oauth_configured,
        "groq_configured": settings.is_groq_configured,
        "groq_model": settings.groq_model,
    }
