"""AI model serving endpoints."""

from __future__ import annotations

import time

from fastapi import APIRouter, HTTPException, status

from app.ml.registry import ModelNotAvailable, get_registry
from app.observability.metrics import SEVERITY_PREDICTIONS
from app.schemas.prediction import ModelInfo, PredictionResponse, TelemetryFeatures

router = APIRouter(prefix="/predictions", tags=["predictions"])


@router.get("/model", response_model=ModelInfo, summary="Model metadata")
def model_info() -> ModelInfo:
    return ModelInfo(**get_registry().info())


@router.post(
    "/severity",
    response_model=PredictionResponse,
    summary="Predict incident severity from telemetry",
)
def predict_severity(payload: TelemetryFeatures) -> PredictionResponse:
    started = time.perf_counter()
    try:
        result = get_registry().predict(payload.model_dump())
    except ModelNotAvailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    SEVERITY_PREDICTIONS.labels(severity=result.label, source="model").inc()
    return PredictionResponse(
        severity=result.label,
        confidence=round(result.confidence, 4),
        probabilities={key: round(value, 4) for key, value in result.probabilities.items()},
        model_version=result.model_version,
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
    )
