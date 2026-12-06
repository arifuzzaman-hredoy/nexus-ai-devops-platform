"""Shared domain vocabulary."""

from __future__ import annotations

from typing import Literal

Severity = Literal["low", "medium", "high", "critical"]
IncidentStatus = Literal["open", "investigating", "mitigated", "resolved"]

SEVERITIES: tuple[str, ...] = ("low", "medium", "high", "critical")
INCIDENT_STATUSES: tuple[str, ...] = ("open", "investigating", "mitigated", "resolved")

# Ordered for severity ranking / comparisons.
SEVERITY_RANK: dict[str, int] = {name: rank for rank, name in enumerate(SEVERITIES)}
