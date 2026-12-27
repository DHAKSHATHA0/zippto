"""Health, readiness, and runtime operational metrics endpoints under /api/v1/health."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.config import get_settings
from backend.core.logging_config import runtime_metrics
from backend.database.connection import get_db

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("")
def health():
    return {"status": "ok", "service": "zippto-2.0-saas"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database connectivity check failed.") from exc

    settings = get_settings()
    storage_ok = settings.storage_root.exists() and settings.storage_root.is_dir()
    if not storage_ok:
        raise HTTPException(status_code=503, detail="Tenant storage root is unavailable.")

    return {
        "status": "ready",
        "database": "connected",
        "storage": "available",
        "environment": settings.app_env,
    }


@router.get("/metrics")
def metrics():
    return {"service": "zippto-2.0-saas", "metrics": runtime_metrics.snapshot()}
