"""Incident request/response contracts."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.domain import IncidentStatus, Severity


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=8000)
    service: str = Field(min_length=1, max_length=100)
    severity: Severity = "medium"
    source: str = Field(default="manual", max_length=50)
    tags: list[str] = Field(default_factory=list, max_length=20)
    context: dict[str, Any] = Field(
        default_factory=dict,
        description="Free-form telemetry/context. If it contains error_rate, latency_p95_ms, "
        "cpu_percent, memory_percent, deploy_recent, hour_of_day and requests_per_minute, "
        "the ML severity model is used instead of the heuristic.",
    )


class IncidentUpdate(BaseModel):
    severity: Severity | None = None
    status: IncidentStatus | None = None
    description: str | None = Field(default=None, min_length=5, max_length=8000)
    tags: list[str] | None = None
    context: dict[str, Any] | None = None


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    service: str
    severity: Severity
    status: IncidentStatus
    source: str
    tags: list[str]
    context: dict[str, Any]
    ai_analysis: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None


class IncidentList(BaseModel):
    items: list[IncidentRead]
    total: int
    limit: int
    offset: int
