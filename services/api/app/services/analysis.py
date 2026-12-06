"""Incident enrichment: RAG retrieval + ML severity + grounded action plan."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, cast

from app.db.models import Incident
from app.domain import SEVERITY_RANK, Severity
from app.ml.registry import ModelNotAvailable, get_registry
from app.rag.engine import get_rag_engine
from app.schemas.analysis import AnalysisResponse
from app.schemas.rag import Citation

logger = logging.getLogger(__name__)

_CRITICAL_TERMS = (
    "outage",
    "down",
    "unavailable",
    "data loss",
    "breach",
    "exhausted",
    "crashloop",
    "all replicas",
    "total failure",
)
_HIGH_TERMS = (
    "error",
    "latency",
    "timeout",
    "cpu",
    "memory",
    "disk",
    "failed",
    "degraded",
    "5xx",
    "oom",
    "saturated",
)
_LOW_TERMS = ("cosmetic", "typo", "informational", "minor", "question")

_REQUIRED_TELEMETRY = ("error_rate", "latency_p95_ms", "cpu_percent", "memory_percent")


def _telemetry(incident: Incident) -> dict[str, Any] | None:
    context = incident.context or {}
    if not all(key in context for key in _REQUIRED_TELEMETRY):
        return None
    return {
        "service": context.get("service", incident.service),
        "error_rate": float(context["error_rate"]),
        "latency_p95_ms": float(context["latency_p95_ms"]),
        "cpu_percent": float(context["cpu_percent"]),
        "memory_percent": float(context["memory_percent"]),
        "deploy_recent": bool(context.get("deploy_recent", False)),
        "hour_of_day": int(context.get("hour_of_day", incident.created_at.hour)),
        "requests_per_minute": float(context.get("requests_per_minute", 100)),
        "open_incidents": int(context.get("open_incidents", 0)),
    }


def _heuristic_severity(incident: Incident) -> tuple[str, float, str]:
    text = f"{incident.title} {incident.description}".lower()
    if any(term in text for term in _CRITICAL_TERMS):
        return "critical", 0.72, "heuristic:critical-keyword"
    hits = sum(1 for term in _HIGH_TERMS if term in text)
    if hits >= 2:
        return "high", 0.66, "heuristic:multi-signal"
    if any(term in text for term in _LOW_TERMS) and hits == 0:
        return "low", 0.6, "heuristic:low-keyword"
    return incident.severity, 0.5, "heuristic:default"


def _severity_assessment(incident: Incident) -> tuple[str, float, str, str | None]:
    telemetry = _telemetry(incident)
    if telemetry is not None:
        try:
            prediction = get_registry().predict(telemetry)
            return prediction.label, prediction.confidence, "ml-model", prediction.model_version
        except ModelNotAvailable as exc:
            logger.info("falling back to heuristic severity: %s", exc)
        except Exception as exc:  # noqa: BLE001
            logger.warning("model prediction failed: %s", exc)
    label, confidence, source = _heuristic_severity(incident)
    return label, confidence, source, None


def _actions_from_matches(matches: list) -> list[str]:
    actions: list[str] = []
    for match in matches:
        raw = (match.metadata or {}).get("actions")
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                raw = [raw]
        for action in raw or []:
            if isinstance(action, str) and action.strip() and action not in actions:
                actions.append(action.strip())
    return actions[:5]


def _dedupe(items: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        key = item.strip().lower()
        if key and key not in seen:
            seen.add(key)
            result.append(item.strip())
        if len(result) >= limit:
            break
    return result


def analyze_incident(incident: Incident) -> AnalysisResponse:
    started = time.perf_counter()
    engine = get_rag_engine()
    question = (
        f"{incident.title}. {incident.description} "
        f"Service: {incident.service}. Severity: {incident.severity}."
    )
    rag_answer = engine.query(question, top_k=3)
    matches = rag_answer.matches

    severity, confidence, source, model_version = _severity_assessment(incident)

    summary = (
        f"Incident on {incident.service}: {incident.title}. "
        f"Automated assessment flags {severity} severity "
        f"({source}, confidence {confidence:.2f})."
    )
    if matches:
        summary += (
            f" The closest runbook is '{matches[0].title}' "
            f"(similarity {matches[0].score:.2f}); follow its immediate actions while validating "
            "against live telemetry."
        )
    else:
        summary += (
            " No matching runbook was found; escalate to the service owner for manual triage."
        )

    actions = _actions_from_matches(matches)
    if not actions:
        actions = [
            "Acknowledge the incident and assign an accountable owner.",
            "Compare current telemetry with the pre-incident baseline.",
            "Check recent deployments, configuration changes, and feature flags.",
            "Capture logs and traces before applying a mitigation.",
        ]

    # Keep the richer manual severity if it outranks a weak automated signal.
    if SEVERITY_RANK[severity] < SEVERITY_RANK.get(incident.severity, 0) and confidence < 0.6:
        severity = incident.severity

    citations = [
        Citation(chunk_id=m.chunk_id, title=m.title, score=round(m.score, 4)) for m in matches
    ]

    return AnalysisResponse(
        incident_id=incident.id,
        summary=summary,
        predicted_severity=cast(Severity, severity),
        severity_confidence=round(confidence, 4),
        severity_source=source,
        recommended_actions=_dedupe(actions, 5),
        citations=citations,
        model_version=model_version,
        generated_by=rag_answer.provider,
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
        context_used={"telemetry_available": _telemetry(incident) is not None},
    )
