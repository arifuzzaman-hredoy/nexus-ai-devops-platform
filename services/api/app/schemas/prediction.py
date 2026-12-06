"""Prediction request/response contracts."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.domain import Severity


class TelemetryFeatures(BaseModel):
    """Operational signals used by the incident severity model."""

    service: str = Field(min_length=1, max_length=100)
    error_rate: float = Field(ge=0, le=1, description="Fraction of failed requests (0-1)")
    latency_p95_ms: float = Field(ge=0, le=600_000)
    cpu_percent: float = Field(ge=0, le=100)
    memory_percent: float = Field(ge=0, le=100)
    deploy_recent: bool = False
    hour_of_day: int = Field(default=12, ge=0, le=23)
    requests_per_minute: float = Field(default=100, ge=0, le=1_000_000)
    open_incidents: int = Field(default=0, ge=0, le=10_000)


class PredictionResponse(BaseModel):
    severity: Severity
    confidence: float = Field(ge=0, le=1)
    probabilities: dict[str, float]
    model_version: str
    latency_ms: float


class ModelInfo(BaseModel):
    loaded: bool
    model_name: str
    version: str | None = None
    trained_at: str | None = None
    classes: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    features: list[str] = Field(default_factory=list)
    path: str | None = None
