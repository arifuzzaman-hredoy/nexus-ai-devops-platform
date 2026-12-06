"""Health, readiness, metrics and system endpoints."""

from __future__ import annotations


def test_liveness(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "alive"
    assert body["version"]


def test_readiness_includes_database_and_corpus(client):
    response = client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["model"] == "loaded"
    assert "chunks" in body["checks"]["rag"]


def test_root_exposes_docs_link(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["docs"] == "/docs"


def test_request_id_header_is_returned(client):
    response = client.get("/health/live", headers={"X-Request-ID": "trace-123"})
    assert response.headers["X-Request-ID"] == "trace-123"


def test_security_headers_are_present(client):
    response = client.get("/health/live")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_metrics_endpoint_exposes_prometheus_text(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "nexus_http_requests_total" in response.text
    assert "text/plain" in response.headers["content-type"]


def test_system_info_reports_components(client):
    response = client.get("/api/v1/system/info")
    assert response.status_code == 200
    body = response.json()
    assert body["components"]["embedding_provider"] == "hash"
    assert body["components"]["vector_store"] == "memory"
    assert body["model"]["loaded"] is True
    assert body["incidents"] >= 0


def test_openapi_schema_is_served(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert "/api/v1/incidents" in response.json()["paths"]
