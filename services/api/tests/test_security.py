"""API security behavior."""

from __future__ import annotations

PAYLOAD = {
    "title": "Test security incident",
    "description": "Security-focused request validation test.",
    "service": "auth-service",
}


def test_large_request_is_rejected(client):
    big = b"{" + b"x" * 2_100_000 + b"}"
    response = client.post(
        "/api/v1/incidents",
        content=big,
        headers={"Content-Type": "application/json", "X-API-Key": "test-key"},
    )
    assert response.status_code == 413
    assert response.json()["request_id"]


def test_invalid_key_is_not_echoed_in_body(client):
    response = client.post(
        "/api/v1/incidents", json=PAYLOAD, headers={"X-API-Key": "super-secret-guess"}
    )
    assert response.status_code == 401
    assert "super-secret-guess" not in response.text


def test_health_endpoints_do_not_require_auth(client):
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200


def test_read_endpoints_are_public(client):
    assert client.get("/api/v1/incidents").status_code == 200
    assert client.get("/api/v1/rag/stats").status_code == 200


def test_openapi_does_not_leak_api_key(client):
    schema = client.get("/openapi.json").text
    assert "test-key" not in schema
    assert "dev-local-key" not in schema
