"""Prometheus metrics.

Kept in one module so the middleware, routes and tests share the same registry.
"""

from __future__ import annotations

from prometheus_client import Counter, Histogram

REQUEST_COUNT = Counter(
    "nexus_http_requests_total",
    "Total HTTP requests handled by the API",
    ["method", "path", "status"],
)

REQUEST_LATENCY = Histogram(
    "nexus_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

INCIDENTS_CREATED = Counter(
    "nexus_incidents_created_total",
    "Incidents created through the API",
    ["severity"],
)

SEVERITY_PREDICTIONS = Counter(
    "nexus_severity_predictions_total",
    "Severity predictions served",
    ["severity", "source"],
)

RAG_QUERIES = Counter(
    "nexus_rag_queries_total",
    "RAG queries answered",
    ["provider", "cached"],
)
