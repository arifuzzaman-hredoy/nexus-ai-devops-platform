"""System information endpoint (no secrets are exposed)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Incident
from app.db.session import get_db
from app.ml.registry import get_registry
from app.rag.engine import get_rag_engine

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/info", summary="Platform configuration and component status")
def system_info(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    incidents = db.scalar(select(func.count(Incident.id))) or 0
    return {
        "application": {
            "name": settings.app_name,
            "version": settings.version,
            "environment": settings.environment,
        },
        "components": {
            "database": settings.database_url.split("://", 1)[0],
            "redis_cache": bool(settings.redis_url),
            "embedding_provider": get_rag_engine().embedder.name,
            "vector_store": get_rag_engine().store.name,
            "llm_provider": settings.llm_provider,
            "tracing": bool(settings.otel_exporter_otlp_endpoint),
        },
        "model": get_registry().info(),
        "rag": get_rag_engine().stats(),
        "incidents": incidents,
    }
