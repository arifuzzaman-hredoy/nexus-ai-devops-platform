"""Incident CRUD, validation, authorization and AI analysis."""

from __future__ import annotations

PAYLOAD = {
    "title": "Checkout API returning 503 errors",
    "description": "Payment checkout requests fail with 503 after the latest deploy.",
    "service": "payments",
    "severity": "high",
    "tags": ["checkout", "deploy"],
}


def _create(client, headers, **overrides):
    payload = {**PAYLOAD, **overrides}
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_requires_api_key(client):
    response = client.post("/api/v1/incidents", json=PAYLOAD)
    assert response.status_code == 401


def test_create_rejects_wrong_api_key(client):
    response = client.post("/api/v1/incidents", json=PAYLOAD, headers={"X-API-Key": "wrong-key"})
    assert response.status_code == 401


def test_create_and_get_incident(client, auth_headers):
    created = _create(client, auth_headers)
    assert created["id"] > 0
    assert created["status"] == "open"
    assert created["resolved_at"] is None

    response = client.get(f"/api/v1/incidents/{created['id']}")
    assert response.status_code == 200
    assert response.json()["title"] == PAYLOAD["title"]


def test_validation_rejects_short_title(client, auth_headers):
    response = client.post(
        "/api/v1/incidents", json={**PAYLOAD, "title": "x"}, headers=auth_headers
    )
    assert response.status_code == 422


def test_list_filters_by_service(client, auth_headers):
    created = _create(client, auth_headers, service="search", title="Search latency spike")
    response = client.get("/api/v1/incidents", params={"service": "search"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert any(item["id"] == created["id"] for item in body["items"])


def test_update_sets_and_clears_resolved_at(client, auth_headers):
    created = _create(client, auth_headers)
    resolved = client.patch(
        f"/api/v1/incidents/{created['id']}",
        json={"status": "resolved"},
        headers=auth_headers,
    )
    assert resolved.status_code == 200
    assert resolved.json()["resolved_at"] is not None

    reopened = client.patch(
        f"/api/v1/incidents/{created['id']}",
        json={"status": "investigating"},
        headers=auth_headers,
    )
    assert reopened.status_code == 200
    assert reopened.json()["resolved_at"] is None


def test_delete_incident(client, auth_headers):
    created = _create(client, auth_headers)
    response = client.delete(f"/api/v1/incidents/{created['id']}", headers=auth_headers)
    assert response.status_code == 204
    assert client.get(f"/api/v1/incidents/{created['id']}").status_code == 404


def test_missing_incident_returns_404(client):
    assert client.get("/api/v1/incidents/999999").status_code == 404


def test_analyze_uses_ml_model_and_runbooks(client, auth_headers):
    created = _create(
        client,
        auth_headers,
        title="Database connection pool exhausted",
        description=(
            "API is returning 503 because the Postgres connection pool is exhausted "
            "and requests time out after 30 seconds."
        ),
        service="api-gateway",
        severity="high",
        context={
            "error_rate": 0.42,
            "latency_p95_ms": 5200,
            "cpu_percent": 88,
            "memory_percent": 79,
            "deploy_recent": True,
            "hour_of_day": 14,
            "requests_per_minute": 1800,
        },
    )
    response = client.post(f"/api/v1/incidents/{created['id']}/analyze", headers=auth_headers)
    assert response.status_code == 200, response.text
    analysis = response.json()

    assert analysis["predicted_severity"] in {"low", "medium", "high", "critical"}
    assert analysis["severity_source"] == "ml-model"
    assert analysis["model_version"]
    assert analysis["recommended_actions"], "runbook actions should be extracted"
    assert analysis["citations"], "runbook citations should be present"
    assert any("connection" in c["title"].lower() for c in analysis["citations"])

    persisted = client.get(f"/api/v1/incidents/{created['id']}").json()
    assert persisted["ai_analysis"] is not None
    assert persisted["severity"] == analysis["predicted_severity"]


def test_analyze_requires_api_key(client, auth_headers):
    created = _create(client, auth_headers)
    response = client.post(f"/api/v1/incidents/{created['id']}/analyze")
    assert response.status_code == 401
