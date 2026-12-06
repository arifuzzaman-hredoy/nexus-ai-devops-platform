"""ML pipeline tests: data contract, metrics, artifacts and serving."""

from __future__ import annotations

import json
from pathlib import Path

from app.core.config import Settings
from app.ml.registry import ModelRegistry
from ml.schema import FEATURE_ORDER, MODEL_NAME, SEVERITY_CLASSES
from ml.training.train import generate_dataset, train_model


def test_generated_dataset_contract():
    frame = generate_dataset(n_samples=500, seed=7)
    assert set(FEATURE_ORDER).issubset(frame.columns)
    assert "severity" in frame.columns
    assert set(frame["severity"]).issubset(set(SEVERITY_CLASSES))
    assert len(set(frame["severity"])) == 4, "every severity band must be represented"
    assert frame["error_rate"].between(0, 1).all()
    assert frame["cpu_percent"].between(0, 100).all()


def test_training_reports_quality_and_writes_artifacts(training_report, model_dir):
    assert training_report["metrics"]["macro_f1"] >= 0.6
    assert training_report["metrics"]["accuracy"] >= 0.65
    assert Path(training_report["model_path"]).is_file()
    assert Path(training_report["metadata_path"]).is_file()

    metadata = json.loads(Path(training_report["metadata_path"]).read_text(encoding="utf-8"))
    assert metadata["model_name"] == MODEL_NAME
    assert metadata["version"] == training_report["version"]
    assert metadata["features"] == list(FEATURE_ORDER)
    assert metadata["mlflow_run_id"] is None  # tracking disabled in tests
    assert model_dir.is_dir()


def test_registry_predicts_with_probabilities(tmp_path):
    report = train_model(output_dir=tmp_path, n_samples=500, log_mlflow=False)
    settings = Settings(model_dir=tmp_path, model_name=MODEL_NAME)
    registry = ModelRegistry(settings=settings)

    info = registry.info()
    assert info["loaded"] is True
    assert info["version"] == report["version"]

    prediction = registry.predict(
        {
            "service": "payments",
            "error_rate": 0.5,
            "latency_p95_ms": 5000,
            "cpu_percent": 92,
            "memory_percent": 90,
            "deploy_recent": True,
            "hour_of_day": 12,
            "requests_per_minute": 3000,
            "open_incidents": 2,
        }
    )
    assert prediction.label in SEVERITY_CLASSES
    assert 0.0 <= prediction.confidence <= 1.0
    assert abs(sum(prediction.probabilities.values()) - 1.0) < 1e-6
