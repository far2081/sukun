"""Operational health check routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from ai_emotional_support_mcp.api.config import WebBackendSettings, get_web_settings
from ai_emotional_support_mcp.api.dependencies import get_db_factory
from ai_emotional_support_mcp.db import session_scope

router = APIRouter(tags=["health"])


def _check_health(
    settings: WebBackendSettings,
    db_factory: sessionmaker[Session],
) -> dict[str, str]:
    try:
        with session_scope(db_factory) as db:
            db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connectivity check failed.",
        ) from exc

    return {
        "status": "ok",
        "api_version": settings.api_version,
        "database": db_status,
        "environment": settings.app_env,
    }


@router.get("/health")
def health(
    settings: WebBackendSettings = Depends(get_web_settings),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> dict[str, str]:
    """Return safe operational health status."""
    return _check_health(settings, db_factory)


@router.get("/api/v1/health")
def health_v1(
    settings: WebBackendSettings = Depends(get_web_settings),
    db_factory: sessionmaker[Session] = Depends(get_db_factory),
) -> dict[str, str]:
    """Versioned operational health status."""
    return _check_health(settings, db_factory)
