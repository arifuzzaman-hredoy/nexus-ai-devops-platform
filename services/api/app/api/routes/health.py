"""Health, readiness and system endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.ml.registry import get_registry

router = APIRouter(tags=["health"])


@router.get("/health/live", summary="Liveness probe")
def live() -> dict:
    settings = get_settings()
    return {
        "status": "alive",
        "service": settings.app_name,
        "version": settings.version,
        "environment": settings.environment,
    }


@router.get("/health/ready", summary="Readiness probe")
def ready(db: Session = Depends(get_db)) -> JSONResponse:
    checks: dict[str, str] = {}
    ready_state = True

    try:
        db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:  # noqa: BLE001
        checks["database"] = f"error: {type(exc).__name__}"
        ready_state = False

    model = get_registry().info()
    checks["model"] = "loaded" if model["loaded"] else "not_loaded"

    try:
        from app.rag.engine import get_rag_engine

        checks["rag"] = f"{get_rag_engine().store.count()} chunks"
    except Exception as exc:  # noqa: BLE001
        checks["rag"] = f"error: {type(exc).__name__}"

    return JSONResponse(
        status_code=200 if ready_state else 503,
        content={"status": "ready" if ready_state else "not_ready", "checks": checks},
    )
