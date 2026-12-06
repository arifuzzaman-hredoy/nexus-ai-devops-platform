"""Model registry and inference for the API.

The registry loads the artifact lazily and reloads when the file changes, so a
retrained model can be picked up without restarting the API (useful locally).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from typing import cast

from ml.schema import FEATURE_ORDER, MODEL_NAME

from app.core.config import Settings, get_settings
from app.domain import Severity

logger = logging.getLogger(__name__)


class ModelNotAvailable(RuntimeError):
    """Raised when no trained artifact exists or dependencies are missing."""


@dataclass
class PredictionResult:
    label: Severity
    confidence: float
    probabilities: dict[str, float]
    model_version: str


class ModelRegistry:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._lock = RLock()
        self._model = None
        self._metadata: dict = {}
        self._mtime: float | None = None
        self._attempted = False

    @property
    def model_path(self) -> Path:
        return Path(self.settings.model_dir) / f"{self.settings.model_name}.joblib"

    @property
    def metadata_path(self) -> Path:
        return Path(self.settings.model_dir) / f"{self.settings.model_name}.json"

    def _load(self) -> None:
        with self._lock:
            path = self.model_path
            if not path.exists():
                if not self._attempted:
                    logger.warning("model artifact not found at %s", path)
                self._attempted = True
                self._model = None
                self._metadata = {}
                return
            mtime = path.stat().st_mtime
            if self._model is not None and mtime == self._mtime:
                return
            import joblib

            self._model = joblib.load(path)
            self._mtime = mtime
            self._metadata = (
                json.loads(self.metadata_path.read_text(encoding="utf-8"))
                if self.metadata_path.exists()
                else {}
            )
            self._attempted = True
            logger.info("model loaded from %s (%s)", path, self._metadata.get("version"))

    def info(self) -> dict:
        self._load()
        metadata = self._metadata
        return {
            "loaded": self._model is not None,
            "model_name": MODEL_NAME,
            "version": metadata.get("version"),
            "trained_at": metadata.get("trained_at"),
            "classes": list(metadata.get("classes") or []),
            "metrics": metadata.get("metrics") or {},
            "features": list(metadata.get("features") or FEATURE_ORDER),
            "path": str(self.model_path) if self._model is not None else None,
        }

    def predict(self, features: dict) -> PredictionResult:
        self._load()
        if self._model is None:
            raise ModelNotAvailable(
                f"No trained model at {self.model_path}. Run: uv run python -m ml.training.train"
            )
        try:
            import pandas as pd
        except ImportError as exc:  # pragma: no cover - runtime dependency
            raise ModelNotAvailable("pandas is required for model serving") from exc

        row = {feature: features[feature] for feature in FEATURE_ORDER if feature in features}
        frame = pd.DataFrame([row])[list(FEATURE_ORDER)]
        probabilities = self._model.predict_proba(frame)[0]
        classes = list(self._model.classes_)
        mapping = {
            str(label): float(prob) for label, prob in zip(classes, probabilities, strict=True)
        }
        best = max(mapping, key=mapping.get)
        return PredictionResult(
            label=cast(Severity, best),
            confidence=float(mapping[best]),
            probabilities=mapping,
            model_version=str(self._metadata.get("version", "unknown")),
        )


_registry: ModelRegistry | None = None
_registry_lock = RLock()


def get_registry() -> ModelRegistry:
    global _registry
    with _registry_lock:
        if _registry is None:
            _registry = ModelRegistry()
        return _registry
