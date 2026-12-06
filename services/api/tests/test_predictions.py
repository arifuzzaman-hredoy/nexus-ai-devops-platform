"""Model metadata and severity prediction."""

from __future__ import annotations

LOW_RISK = {
    "service": "search",
    "error_rate": 0.001,
    "latency_p95_ms": 90,
    "cpu_percent": 8,
    "memory_percent": 22,
    "deploy_recent": False,
    "hour_of_day": 4,
    "requests_per_minute": 40,
    "open_incidents": 0,
}

HIGH_RISK = {
    "service": "payments",
    "error_rate": 0.45,
    "latency_p95_ms": 6200,
    "cpu_percent": 96,
    "memory_percent": 91,
    "deploy_recent": True,
    "hour_of_day": 15,
    "requests_per_minute": 4200,
    "open_incidents": 3,
}


def test_model_info_reports_trained_metrics(client, training_report):
    response = client.get("/api/v1/predictions/model")
    assert response.status_code == 200
    body = response.json()
    assert body["loaded"] is True
    assert body["version"] == training_report["version"]
    assert body["metrics"]["macro_f1"] >= 0.6
    assert body["classes"] == ["critical", "high", "low", "medium"] or set(body["classes"]) == {
        "low",
        "medium",
        "high",
        "critical",
    }


def test_predict_high_risk_is_elevated(client):
    response = client.post("/api/v1/predictions/severity", json=HIGH_RISK)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["severity"] in {"high", "critical"}
    assert body["confidence"] > 0.4
    assert 0.99 <= sum(body["probabilities"].values()) <= 1.01
    assert abs(body["latency_ms"]) < 5000


def test_predict_low_risk_is_not_critical(client):
    response = client.post("/api/v1/predictions/severity", json=LOW_RISK)
    assert response.status_code == 200, response.text
    assert response.json()["severity"] in {"low", "medium"}


def test_prediction_validates_feature_ranges(client):
    response = client.post("/api/v1/predictions/severity", json={**LOW_RISK, "error_rate": 2.5})
    assert response.status_code == 422
