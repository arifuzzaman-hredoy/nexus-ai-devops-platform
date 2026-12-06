"""NEXUS AI FastAPI application.

Run locally:
    uv run uvicorn app.main:app --app-dir services/api --reload --port 8000
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import health, incidents, metrics, predictions, rag, system
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import init_db
from app.ml.registry import get_registry
from app.observability.metrics import REQUEST_COUNT, REQUEST_LATENCY
from app.observability.telemetry import setup_telemetry
from app.rag.engine import get_rag_engine

logger = logging.getLogger("nexus.api")
settings = get_settings()

_QUIET_PATHS = {"/metrics", "/health/live", "/health/ready"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging(settings.log_level)
    logger.info("starting %s v%s (%s)", settings.app_name, settings.version, settings.environment)
    init_db()
    try:
        model_info = get_registry().info()
        if model_info["loaded"]:
            logger.info("severity model ready: %s", model_info["version"])
        else:
            logger.warning("severity model missing at %s", get_registry().model_path)
    except Exception as exc:  # noqa: BLE001 - the API can serve incidents without ML
        logger.warning("model warmup failed: %s", exc)
    try:
        counts = get_rag_engine().seed_default_corpus()
        logger.info(
            "runbook corpus ready: %s documents, %s chunks", counts["documents"], counts["chunks"]
        )
    except Exception as exc:  # noqa: BLE001 - the API can serve incidents without RAG
        logger.warning("RAG corpus seeding failed: %s", exc)
    yield
    logger.info("shutting down")


app = FastAPI(
    title=settings.app_name,
    description=(
        "Enterprise AI DevOps, MLOps and LLMOps platform: incident management, "
        "RAG over runbooks, ML severity prediction and observability."
    ),
    version=settings.version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=settings.cors_origin_list != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def observe_request(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    content_length = request.headers.get("content-length")
    if (
        content_length
        and content_length.isdigit()
        and int(content_length) > settings.max_request_bytes
    ):
        return JSONResponse(
            status_code=413,
            content={"detail": "Request body too large", "request_id": request_id},
        )

    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            "unhandled error",
            extra={"request_id": request_id, "method": request.method, "path": request.url.path},
        )
        raise
    elapsed = time.perf_counter() - started

    route = request.scope.get("route")
    path = getattr(route, "path", request.url.path)
    if settings.metrics_enabled:
        REQUEST_COUNT.labels(request.method, path, str(response.status_code)).inc()
        REQUEST_LATENCY.labels(request.method, path).observe(elapsed)

    response.headers["X-Request-ID"] = request_id
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")

    if request.url.path not in _QUIET_PATHS:
        logger.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": round(elapsed * 1000, 2),
            },
        )
    return response


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "name": settings.app_name,
        "version": settings.version,
        "docs": "/docs",
        "health": "/health/ready",
    }


app.include_router(health.router)
app.include_router(metrics.router)
app.include_router(incidents.router, prefix=settings.api_v1_prefix)
app.include_router(predictions.router, prefix=settings.api_v1_prefix)
app.include_router(rag.router, prefix=settings.api_v1_prefix)
app.include_router(system.router, prefix=settings.api_v1_prefix)

setup_telemetry(app, settings)
