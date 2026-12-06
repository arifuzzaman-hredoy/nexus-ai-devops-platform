"""Root test configuration.

Environment variables are set before the application is imported, and a small
model is trained into a temporary directory so serving tests exercise the real
artifact instead of a mock.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
for extra in (ROOT / "services" / "api", ROOT / "automation", ROOT):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

MODEL_DIR = Path(tempfile.mkdtemp(prefix="nexus-test-models-"))

os.environ["NEXUS_ENVIRONMENT"] = "test"
os.environ["NEXUS_DATABASE_URL"] = "sqlite://"
os.environ["NEXUS_API_KEY"] = "test-key"
os.environ["NEXUS_MODEL_DIR"] = str(MODEL_DIR)
os.environ["NEXUS_VECTOR_STORE"] = "memory"
os.environ["NEXUS_EMBEDDING_PROVIDER"] = "hash"
os.environ["NEXUS_LLM_PROVIDER"] = "extractive"
os.environ["NEXUS_LOG_LEVEL"] = "WARNING"
for optional in (
    "NEXUS_REDIS_URL",
    "NEXUS_MLFLOW_TRACKING_URI",
    "NEXUS_OTEL_EXPORTER_OTLP_ENDPOINT",
    "NEXUS_OPENAI_API_KEY",
):
    os.environ.pop(optional, None)

from ml.training.train import train_model  # noqa: E402

TRAINING_REPORT = train_model(
    output_dir=MODEL_DIR, n_samples=900, log_mlflow=False, tracking_uri=None
)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def auth_headers() -> dict[str, str]:
    return {"X-API-Key": "test-key"}


@pytest.fixture(scope="session")
def training_report() -> dict:
    return TRAINING_REPORT


@pytest.fixture(scope="session")
def model_dir() -> Path:
    return MODEL_DIR
