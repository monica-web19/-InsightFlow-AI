from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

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


extra_origins = [o.strip().rstrip("/") for o in settings.cors_origins.split(",") if o.strip() and o.strip() != "*"]
allowed_origins = list(
    {
        *( [settings.frontend_url.rstrip("/")] if settings.frontend_url.strip() else [] ),
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        *extra_origins,
    }
)
origin_regex = settings.cors_origin_regex.strip() or None

# Registered last so CORSMiddleware is the outermost layer and handles preflights & error responses
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
)

app.include_router(api_router)


@app.get("/health", tags=["Health"])
def health_check():
    """Service health, database connectivity, and configuration readiness probe."""
    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False

    storage_ok = False
    try:
        storage_ok = settings.storage_root.exists()
    except Exception:
        storage_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.app_name,
        "environment": settings.app_env,
        "database": "ok" if db_ok else "error",
        "storage_ready": storage_ok,
        "groq_configured": settings.is_groq_configured,
        "groq_model": settings.groq_model,
    }
