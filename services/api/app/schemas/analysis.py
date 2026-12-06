"""AI analysis contracts for incidents."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.domain import Severity
from app.schemas.rag import Citation


class AnalysisResponse(BaseModel):
    incident_id: int
    summary: str
    predicted_severity: Severity
    severity_confidence: float = Field(ge=0, le=1)
    severity_source: str
    recommended_actions: list[str]
    citations: list[Citation]
    model_version: str | None = None
    generated_by: str
    latency_ms: float
    context_used: dict[str, Any] = Field(default_factory=dict)
