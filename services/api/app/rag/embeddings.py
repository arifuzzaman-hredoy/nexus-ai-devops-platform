"""Embedding providers.

The default ``hash`` embedder is deterministic, offline and dependency-light so
the whole RAG stack works in CI and on a laptop. Production-quality providers
(Ollama, sentence-transformers) are pluggable behind the same protocol.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Protocol

import numpy as np

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_+.-]*")


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> np.ndarray: ...


def _tokens(text: str) -> list[str]:
    words = _TOKEN_RE.findall(text.lower())
    # Unigrams plus bigrams give the hash embedder useful phrase sensitivity.
    bigrams = [f"{a}_{b}" for a, b in zip(words, words[1:], strict=False)]
    return words + bigrams


class HashEmbedder:
    """Signed feature-hashing embedder (no model download required)."""

    name = "hash"

    def __init__(self, dim: int = 384) -> None:
        if dim < 64:
            raise ValueError("embedding dimension must be >= 64")
        self.dim = dim

    def embed(self, texts: list[str]) -> np.ndarray:
        matrix = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            counts: dict[int, float] = {}
            for token in _tokens(text):
                digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
                index = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] & 1 else -1.0
                counts[index] = counts.get(index, 0.0) + sign
            for index, value in counts.items():
                matrix[row, index] = np.sign(value) * np.log1p(abs(value))
            norm = float(np.linalg.norm(matrix[row]))
            if norm > 0:
                matrix[row] /= norm
        return matrix


class OllamaEmbedder:
    """Embeddings from a local Ollama server (``/api/embed`` with fallback)."""

    name = "ollama"

    def __init__(
        self, base_url: str, model: str = "nomic-embed-text", timeout: float = 30.0
    ) -> None:
        import httpx

        self._client = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
        self.model = model
        probe = self.embed(["dimension probe"])
        self.dim = int(probe.shape[1])

    def embed(self, texts: list[str]) -> np.ndarray:
        response = self._client.post("/api/embed", json={"model": self.model, "input": texts})
        if response.status_code == 404:  # older Ollama API
            vectors = [
                self._client.post("/api/embeddings", json={"model": self.model, "prompt": text})
                .raise_for_status()
                .json()["embedding"]
                for text in texts
            ]
            return self._normalize(np.asarray(vectors, dtype=np.float32))
        payload = response.raise_for_status().json()
        return self._normalize(np.asarray(payload["embeddings"], dtype=np.float32))

    @staticmethod
    def _normalize(matrix: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return matrix / norms


class SentenceTransformerEmbedder:
    """Optional high-quality embeddings; requires the ``sentence-transformers`` extra."""

    name = "sentence-transformers"

    def __init__(self, model: str = "all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model)
        self.dim = int(self._model.get_sentence_embedding_dimension())

    def embed(self, texts: list[str]) -> np.ndarray:
        return np.asarray(
            self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False),
            dtype=np.float32,
        )


def build_embedder(provider: str, dim: int = 384, ollama_url: str = "") -> Embedder:
    provider = (provider or "hash").lower()
    if provider == "hash":
        return HashEmbedder(dim=dim)
    try:
        if provider == "ollama" and ollama_url:
            return OllamaEmbedder(base_url=ollama_url)
        if provider == "sentence-transformers":
            return SentenceTransformerEmbedder()
    except Exception as exc:  # noqa: BLE001 - degrade gracefully, never break startup
        logger.warning(
            "embedding provider %s unavailable (%s); falling back to hash", provider, exc
        )
    if provider not in {"hash", "ollama", "sentence-transformers"}:
        logger.warning("unknown embedding provider %r; falling back to hash", provider)
    return HashEmbedder(dim=dim)
