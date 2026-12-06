"""Feature schema shared by training and serving (no heavy imports)."""

from __future__ import annotations

MODEL_NAME = "incident_severity"

CATEGORICAL_FEATURES: tuple[str, ...] = ("service",)

NUMERIC_FEATURES: tuple[str, ...] = (
    "error_rate",
    "latency_p95_ms",
    "cpu_percent",
    "memory_percent",
    "deploy_recent",
    "hour_of_day",
    "requests_per_minute",
    "open_incidents",
)

FEATURE_ORDER: tuple[str, ...] = CATEGORICAL_FEATURES + NUMERIC_FEATURES

SERVICES: tuple[str, ...] = (
    "api-gateway",
    "auth-service",
    "payments",
    "search",
    "ml-inference",
    "rag-service",
    "frontend",
    "postgres",
)

# Relative baseline risk per service; taught to the model as a categorical signal.
SERVICE_RISK: dict[str, float] = {
    "api-gateway": 0.55,
    "auth-service": 0.50,
    "payments": 0.75,
    "search": 0.35,
    "ml-inference": 0.60,
    "rag-service": 0.45,
    "frontend": 0.30,
    "postgres": 0.70,
}

SEVERITY_CLASSES: tuple[str, ...] = ("low", "medium", "high", "critical")
