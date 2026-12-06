"""OpenTelemetry tracing setup (opt-in via NEXUS_OTEL_EXPORTER_OTLP_ENDPOINT)."""

from __future__ import annotations

import logging

from fastapi import FastAPI

from app.core.config import Settings

logger = logging.getLogger(__name__)


def setup_telemetry(app: FastAPI, settings: Settings) -> None:
    endpoint = settings.otel_exporter_otlp_endpoint
    if not endpoint:
        logger.info("OTel exporter not configured; tracing disabled")
        return
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider(
            resource=Resource.create(
                {
                    "service.name": settings.otel_service_name,
                    "deployment.environment": settings.environment,
                    "service.version": settings.version,
                }
            )
        )
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
        trace.set_tracer_provider(provider)
        FastAPIInstrumentor.instrument_app(app)
        logger.info("OpenTelemetry tracing enabled -> %s", endpoint)
    except Exception as exc:  # noqa: BLE001 - observability must not break the API
        logger.warning("OpenTelemetry setup failed: %s", exc)
