"""Train and evaluate the incident severity model.

Usage (from the repository root):
    uv run python -m ml.training.train --output-dir artifacts/models
    uv run python -m ml.training.train --tracking-uri file:./mlruns

The dataset is synthetic but not random noise: severity is a calibrated function
of error rate, latency, saturation, deploy recency, service criticality and load.
That keeps the pipeline reproducible without shipping production telemetry.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.schema import (
    CATEGORICAL_FEATURES,
    FEATURE_ORDER,
    MODEL_NAME,
    NUMERIC_FEATURES,
    SERVICE_RISK,
    SERVICES,
    SEVERITY_CLASSES,
)

logger = logging.getLogger(__name__)

RANDOM_STATE = 42


def generate_dataset(n_samples: int = 1800, seed: int = RANDOM_STATE) -> pd.DataFrame:
    """Generate a reproducible synthetic incident-telemetry dataset."""
    rng = np.random.default_rng(seed)

    service = rng.choice(list(SERVICES), size=n_samples)
    service_risk = np.array([SERVICE_RISK[s] for s in service])

    deploy_recent = rng.random(n_samples) < 0.22
    error_rate = np.clip(rng.beta(2, 18, n_samples) * np.where(deploy_recent, 1.9, 1.0), 0, 1)
    latency_p95_ms = rng.lognormal(mean=6.0, sigma=0.75, size=n_samples)
    latency_p95_ms = np.clip(latency_p95_ms * np.where(deploy_recent, 1.35, 1.0), 20, 60_000)
    cpu_percent = np.clip(rng.normal(45, 20, n_samples), 1, 100)
    memory_percent = np.clip(rng.normal(55, 18, n_samples), 1, 100)
    hour_of_day = rng.integers(0, 24, n_samples)
    requests_per_minute = np.clip(rng.lognormal(5.0, 1.0, n_samples), 1, 100_000)
    open_incidents = rng.poisson(0.6, n_samples)

    # Higher traffic amplifies saturation when CPU is already elevated.
    cpu_percent = np.clip(cpu_percent + (requests_per_minute > 1000) * 8, 1, 100)

    err_n = np.clip(error_rate / 0.15, 0, 2.0)
    lat_n = np.clip(latency_p95_ms / 1500, 0, 2.0)
    cpu_n = cpu_percent / 100
    mem_n = memory_percent / 100
    deploy_n = deploy_recent.astype(float)
    load_n = np.clip(np.log1p(requests_per_minute) / np.log(10_000), 0, 1.5)
    incident_n = np.clip(open_incidents / 4, 0, 1.0)

    risk = (
        0.40 * err_n
        + 0.22 * lat_n
        + 0.13 * cpu_n
        + 0.07 * mem_n
        + 0.06 * deploy_n
        + 0.05 * service_risk
        + 0.04 * load_n
        + 0.03 * incident_n
        + rng.normal(0, 0.055, n_samples)
    )

    # Calibrated risk bands; quantiles keep every class represented.
    low, medium, high = np.quantile(risk, [0.34, 0.66, 0.87])
    labels = np.select(
        [risk <= low, risk <= medium, risk <= high],
        ["low", "medium", "high"],
        default="critical",
    )

    return pd.DataFrame(
        {
            "service": service,
            "error_rate": np.round(error_rate, 4),
            "latency_p95_ms": np.round(latency_p95_ms, 1),
            "cpu_percent": np.round(cpu_percent, 1),
            "memory_percent": np.round(memory_percent, 1),
            "deploy_recent": deploy_recent,
            "hour_of_day": hour_of_day,
            "requests_per_minute": np.round(requests_per_minute, 1),
            "open_incidents": open_incidents,
            "severity": labels,
        }
    )


def build_pipeline(seed: int = RANDOM_STATE) -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), list(NUMERIC_FEATURES)),
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                list(CATEGORICAL_FEATURES),
            ),
        ],
        remainder="drop",
    )
    classifier = RandomForestClassifier(
        n_estimators=250,
        max_depth=10,
        min_samples_leaf=3,
        class_weight="balanced",
        random_state=seed,
        n_jobs=-1,
    )
    return Pipeline([("preprocessor", preprocessor), ("classifier", classifier)])


def _log_to_mlflow(
    tracking_uri: str,
    params: dict,
    metrics: dict,
    metadata: dict,
    model_path: Path,
    version: str,
) -> str | None:
    try:
        if tracking_uri.startswith("file:"):
            # MLflow 3 blocks the legacy filesystem store unless explicitly allowed.
            os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
        import mlflow

        mlflow.set_tracking_uri(tracking_uri)
        mlflow.set_experiment("nexus-incident-severity")
        with mlflow.start_run(run_name=version) as run:
            mlflow.log_params(params)
            mlflow.log_metrics(
                {k: float(v) for k, v in metrics.items() if isinstance(v, (int, float))}
            )
            mlflow.set_tags({"model": MODEL_NAME, "platform": "nexus-ai", "environment": "local"})
            mlflow.log_dict(metadata, "metadata.json")
            mlflow.log_artifact(str(model_path), artifact_path="model")
            return run.info.run_id
    except Exception as exc:  # noqa: BLE001 - tracking must never block training
        logger.warning("MLflow logging skipped: %s", exc)
        return None


def train_model(
    output_dir: str | Path = "artifacts/models",
    n_samples: int = 1800,
    seed: int = RANDOM_STATE,
    log_mlflow: bool = True,
    tracking_uri: str | None = None,
) -> dict:
    """Train, evaluate and persist the model plus metadata. Returns a report."""
    frame = generate_dataset(n_samples=n_samples, seed=seed)
    X = frame[list(FEATURE_ORDER)]
    y = frame["severity"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=seed, stratify=y
    )

    pipeline = build_pipeline(seed=seed)
    pipeline.fit(X_train, y_train)
    predictions = pipeline.predict(X_test)
    probabilities = pipeline.predict_proba(X_test)

    metrics = {
        "accuracy": float(accuracy_score(y_test, predictions)),
        "macro_f1": float(f1_score(y_test, predictions, average="macro")),
        "weighted_f1": float(f1_score(y_test, predictions, average="weighted")),
        "log_loss": float(
            -np.mean(
                np.log(
                    np.clip(
                        probabilities[
                            np.arange(len(y_test)), np.searchsorted(pipeline.classes_, y_test)
                        ],
                        1e-9,
                        1,
                    )
                )
            )
        ),
    }
    report = classification_report(y_test, predictions, output_dict=True, zero_division=0)

    version = "v" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    model_path = output / f"{MODEL_NAME}.joblib"
    joblib.dump(pipeline, model_path)

    hyperparameters = {
        "n_estimators": 250,
        "max_depth": 10,
        "min_samples_leaf": 3,
        "class_weight": "balanced",
        "random_state": seed,
    }

    metadata: dict = {
        "model_name": MODEL_NAME,
        "version": version,
        "trained_at": datetime.now(UTC).isoformat(),
        "n_samples": int(len(frame)),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
        "features": list(FEATURE_ORDER),
        "classes": list(pipeline.classes_),
        "metrics": metrics,
        "per_class": {
            label: {
                "precision": float(report[label]["precision"]),
                "recall": float(report[label]["recall"]),
                "f1_score": float(report[label]["f1-score"]),
                "support": int(report[label]["support"]),
            }
            for label in SEVERITY_CLASSES
            if label in report
        },
        "hyperparameters": hyperparameters,
        "dataset": "synthetic-incident-telemetry",
        "python": sys.version.split()[0],
        "pandas": pd.__version__,
        "mlflow_run_id": None,
    }

    tracking = tracking_uri or os.getenv("NEXUS_MLFLOW_TRACKING_URI")
    run_id = None
    if log_mlflow and tracking:
        run_id = _log_to_mlflow(
            tracking,
            {key: str(value) for key, value in hyperparameters.items()},
            metrics,
            metadata,
            model_path,
            version,
        )
        if run_id:
            metadata["mlflow_run_id"] = run_id

    metadata_path = output / f"{MODEL_NAME}.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    logger.info("model trained", extra={"service": "ml-training"})
    return {
        "model_path": str(model_path),
        "metadata_path": str(metadata_path),
        "version": version,
        "metrics": metrics,
        "per_class": metadata["per_class"],
        "mlflow_run_id": run_id,
        "n_train": metadata["n_train"],
        "n_test": metadata["n_test"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the NEXUS incident severity model")
    parser.add_argument("--output-dir", default="artifacts/models")
    parser.add_argument("--samples", type=int, default=1800)
    parser.add_argument("--seed", type=int, default=RANDOM_STATE)
    parser.add_argument(
        "--tracking-uri", default=None, help="MLflow tracking URI, e.g. file:./mlruns"
    )
    parser.add_argument("--no-mlflow", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    report = train_model(
        output_dir=args.output_dir,
        n_samples=args.samples,
        seed=args.seed,
        log_mlflow=not args.no_mlflow,
        tracking_uri=args.tracking_uri,
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
