"""Vector stores.

``InMemoryVectorStore`` is the default and is fully exercised by the test suite.
``ChromaVectorStore`` talks to a Chroma server over its HTTP API; it is
experimental until validated against the pinned image in docker-compose.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    title: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    vector: np.ndarray | None = None


@dataclass
class ScoredChunk:
    chunk: Chunk
    score: float


class VectorStore(Protocol):
    name: str

    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> int: ...
    def delete_doc(self, doc_id: str) -> None: ...
    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]: ...
    def count(self) -> int: ...


class InMemoryVectorStore:
    name = "memory"

    def __init__(self) -> None:
        self._chunks: dict[str, Chunk] = {}
        self._vectors: dict[str, np.ndarray] = {}

    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> int:
        for chunk, vector in zip(chunks, vectors, strict=True):
            self._chunks[chunk.chunk_id] = chunk
            self._vectors[chunk.chunk_id] = np.asarray(vector, dtype=np.float32)
        return len(chunks)

    def delete_doc(self, doc_id: str) -> None:
        stale = [cid for cid, chunk in self._chunks.items() if chunk.doc_id == doc_id]
        for cid in stale:
            self._chunks.pop(cid, None)
            self._vectors.pop(cid, None)

    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]:
        if not self._chunks:
            return []
        ids = list(self._chunks)
        matrix = np.vstack([self._vectors[cid] for cid in ids])
        scores = matrix @ np.asarray(vector, dtype=np.float32)
        order = np.argsort(-scores)[: max(k, 1)]
        return [
            ScoredChunk(chunk=self._chunks[ids[i]], score=float(np.clip(scores[i], 0.0, 1.0)))
            for i in order
        ]

    def count(self) -> int:
        return len(self._chunks)

    def distinct_documents(self) -> int:
        return len({chunk.doc_id for chunk in self._chunks.values()})


def _stringify_metadata(metadata: dict[str, Any]) -> dict[str, str | int | float | bool]:
    """Chroma metadata values must be scalar."""
    flat: dict[str, str | int | float | bool] = {}
    for key, value in metadata.items():
        if isinstance(value, (str, int, float, bool)):
            flat[key] = value
        else:
            flat[key] = json.dumps(value, default=str)
    return flat


class ChromaVectorStore:
    """Minimal Chroma HTTP client (experimental).

    Uses the v1 collections API exposed by Chroma <= 0.6. Validation against the
    compose image is tracked in docs/IMPLEMENTATION_LOG.md.
    """

    name = "chroma"

    def __init__(self, base_url: str, collection: str, timeout: float = 10.0) -> None:
        import httpx

        self._client = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
        self.collection = collection
        self._collection_id = self._ensure_collection()

    def _ensure_collection(self) -> str:
        response = self._client.post(
            "/api/v1/collections",
            params={"tenant": "default_tenant", "database": "default_database"},
            json={
                "name": self.collection,
                "get_or_create": True,
                "metadata": {"hnsw:space": "cosine"},
            },
        )
        response.raise_for_status()
        return str(response.json()["id"])

    def upsert(self, chunks: list[Chunk], vectors: np.ndarray) -> int:
        if not chunks:
            return 0
        response = self._client.post(
            f"/api/v1/collections/{self._collection_id}/upsert",
            json={
                "ids": [c.chunk_id for c in chunks],
                "embeddings": vectors.tolist(),
                "documents": [c.text for c in chunks],
                "metadatas": [
                    _stringify_metadata(
                        {**c.metadata, "doc_id": c.doc_id, "title": c.title, "chunk_id": c.chunk_id}
                    )
                    for c in chunks
                ],
            },
        )
        response.raise_for_status()
        return len(chunks)

    def delete_doc(self, doc_id: str) -> None:
        response = self._client.post(
            f"/api/v1/collections/{self._collection_id}/delete",
            json={"where": {"doc_id": doc_id}},
        )
        if response.status_code >= 400:  # collection may still be empty
            logger.warning("chroma delete failed: %s", response.text[:200])

    def search(self, vector: np.ndarray, k: int) -> list[ScoredChunk]:
        response = self._client.post(
            f"/api/v1/collections/{self._collection_id}/query",
            json={
                "query_embeddings": [vector.tolist()],
                "n_results": max(k, 1),
                "include": ["documents", "metadatas", "distances"],
            },
        )
        response.raise_for_status()
        payload = response.json()
        ids = (payload.get("ids") or [[]])[0]
        documents = (payload.get("documents") or [[]])[0]
        metadatas = (payload.get("metadatas") or [[]])[0]
        distances = (payload.get("distances") or [[]])[0]
        results: list[ScoredChunk] = []
        for cid, text, meta, distance in zip(ids, documents, metadatas, distances, strict=False):
            meta = meta or {}
            results.append(
                ScoredChunk(
                    chunk=Chunk(
                        chunk_id=cid,
                        doc_id=str(meta.get("doc_id", "unknown")),
                        title=str(meta.get("title", "untitled")),
                        text=text or "",
                        metadata={},
                    ),
                    score=float(np.clip(1.0 - float(distance), 0.0, 1.0)),
                )
            )
        return results

    def count(self) -> int:
        response = self._client.get(f"/api/v1/collections/{self._collection_id}/count")
        response.raise_for_status()
        return int(response.json())


def build_store(kind: str, chroma_url: str, collection: str) -> VectorStore:
    kind = (kind or "memory").lower()
    if kind == "chroma":
        try:
            store = ChromaVectorStore(chroma_url, collection)
            logger.info("using Chroma vector store at %s", chroma_url)
            return store
        except Exception as exc:  # noqa: BLE001
            logger.warning("Chroma unavailable (%s); using in-memory store", exc)
    elif kind != "memory":
        logger.warning("unknown vector store %r; using in-memory store", kind)
    return InMemoryVectorStore()
