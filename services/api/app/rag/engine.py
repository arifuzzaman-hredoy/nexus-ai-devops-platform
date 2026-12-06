"""Retrieval-augmented generation engine.

Pipeline: chunk -> embed -> vector store -> retrieve -> grounded answer.
Answer generation has an offline deterministic default, with Ollama/OpenAI
providers available when configured.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from threading import RLock
from typing import Any

from app.core.config import Settings, get_settings
from app.rag.embeddings import Embedder, build_embedder
from app.rag.store import Chunk, ScoredChunk, VectorStore, build_store

logger = logging.getLogger(__name__)

NO_RESULT = (
    "No relevant runbook passage was found for this question. "
    "Ingest documentation first or add more context to the query."
)

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


@dataclass
class RagMatch:
    chunk_id: str
    doc_id: str
    title: str
    text: str
    score: float
    metadata: dict = field(default_factory=dict)


@dataclass
class RagAnswer:
    answer: str
    provider: str
    matches: list[RagMatch]
    latency_ms: float
    cached: bool = False


def _split_sections(text: str) -> list[tuple[str, str]]:
    """Split markdown into (heading, body) sections."""
    parts = re.split(r"(?m)^(##\s+.+)$", text)
    sections: list[tuple[str, str]] = [("", parts[0])]
    for index in range(1, len(parts), 2):
        heading = parts[index].strip()
        body = parts[index + 1] if index + 1 < len(parts) else ""
        sections.append((heading, body))
    return sections


def chunk_document(
    text: str, title: str, max_chars: int = 900, overlap: int = 120
) -> list[tuple[str, str]]:
    """Return (heading, chunk_text) pairs, section-aware and size bounded."""
    chunks: list[tuple[str, str]] = []
    for heading, body in _split_sections(text):
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        current: list[str] = []
        size = 0
        for paragraph in paragraphs:
            if len(paragraph) > max_chars:
                if current:
                    chunks.append((heading, "\n\n".join(current)))
                    current, size = [], 0
                for start in range(0, len(paragraph), max_chars - overlap):
                    chunks.append((heading, paragraph[start : start + max_chars]))
                continue
            if size + len(paragraph) > max_chars and current:
                chunks.append((heading, "\n\n".join(current)))
                tail = current[-1][-overlap:] if overlap else ""
                current = [tail] if tail else []
                size = len(tail)
            current.append(paragraph)
            size += len(paragraph) + 2
        if current:
            chunks.append((heading, "\n\n".join(current)))

    enriched = []
    for heading, body in chunks:
        body = body.strip()
        if not body:
            continue
        prefix = f"{title}\n{heading}".strip()
        enriched.append((heading, f"{prefix}\n\n{body}".strip()))
    return enriched


def _extract_actions(text: str) -> list[str]:
    """Collect bullets from the 'Immediate actions' section of a runbook."""
    actions: list[str] = []
    for heading, body in _split_sections(text):
        if "immediate action" not in heading.lower():
            continue
        for line in body.splitlines():
            line = line.strip()
            if line.startswith(("- ", "* ")):
                actions.append(line[2:].strip())
    return actions


def _token_set(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9][a-z0-9_.-]+", text.lower()))


class RagEngine:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.embedder: Embedder = build_embedder(
            self.settings.embedding_provider,
            dim=self.settings.embedding_dim,
            ollama_url=self.settings.ollama_url,
        )
        self.store: VectorStore = build_store(
            self.settings.vector_store, self.settings.chroma_url, self.settings.chroma_collection
        )
        self.dim = self.embedder.dim
        self._lock = RLock()
        self._doc_ids: set[str] = set()
        self._redis: Any | None = None
        self._redis_checked = False

    # ---------------- ingestion ----------------

    def ingest(self, documents: list[dict], replace: bool = True) -> dict:
        all_chunks: list[Chunk] = []
        for document in documents:
            doc_id = (
                document.get("id")
                or hashlib.sha256(document["text"].encode("utf-8")).hexdigest()[:12]
            )
            title = document["title"]
            metadata = dict(document.get("metadata") or {})
            actions = metadata.get("actions") or _extract_actions(document["text"])
            metadata.setdefault("actions", actions)
            if replace:
                self.store.delete_doc(doc_id)
            for index, (heading, body) in enumerate(chunk_document(document["text"], title=title)):
                chunk_meta = {**metadata, "heading": heading}
                all_chunks.append(
                    Chunk(
                        chunk_id=f"{doc_id}:{index}",
                        doc_id=doc_id,
                        title=title,
                        text=body,
                        metadata=chunk_meta,
                    )
                )
            self._doc_ids.add(doc_id)

        if not all_chunks:
            return {"documents": len(documents), "chunks": 0}

        vectors = self.embedder.embed([chunk.text for chunk in all_chunks])
        with self._lock:
            written = self.store.upsert(all_chunks, vectors)
        self._invalidate_cache()
        logger.info("ingested documents", extra={"service": "rag"})
        return {"documents": len(documents), "chunks": written}

    def seed_default_corpus(self) -> dict:
        corpus_dir = self._resolve_corpus_dir()
        if not corpus_dir.exists():
            logger.warning("RAG corpus directory not found: %s", corpus_dir)
            return {"documents": 0, "chunks": 0}
        documents = []
        for path in sorted(corpus_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            first_line = next((line for line in text.splitlines() if line.startswith("# ")), "")
            title = first_line.removeprefix("# ").strip() or path.stem.replace("-", " ").title()
            documents.append(
                {
                    "id": path.stem,
                    "title": title,
                    "text": text,
                    "metadata": {"source": "bundled-corpus", "file": path.name},
                }
            )
        if not documents:
            return {"documents": 0, "chunks": 0}
        return self.ingest(documents)

    def _resolve_corpus_dir(self) -> Path:
        configured = Path(self.settings.corpus_dir)
        if configured.exists():
            return configured
        return Path(__file__).resolve().parent / "corpus"

    # ---------------- retrieval ─----------------

    def search(self, question: str, top_k: int | None = None) -> list[RagMatch]:
        k = top_k or self.settings.rag_top_k
        vector = self.embedder.embed([question])[0]
        hits: list[ScoredChunk] = self.store.search(vector, k)
        return [
            RagMatch(
                chunk_id=hit.chunk.chunk_id,
                doc_id=hit.chunk.doc_id,
                title=hit.chunk.title,
                text=hit.chunk.text,
                score=hit.score,
                metadata=hit.chunk.metadata,
            )
            for hit in hits
            if hit.score >= self.settings.rag_min_score
        ]

    def query(self, question: str, top_k: int | None = None) -> RagAnswer:
        started = time.perf_counter()
        cache_key = self._cache_key(question, top_k)
        cached = self._cache_get(cache_key)
        if cached is not None:
            cached.cached = True
            cached.latency_ms = round((time.perf_counter() - started) * 1000, 2)
            return cached

        matches = self.search(question, top_k)
        answer, provider = self._generate(question, matches)
        result = RagAnswer(
            answer=answer,
            provider=provider,
            matches=matches,
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        self._cache_set(cache_key, result)
        return result

    # ---------------- generation ----------------

    def _generate(self, question: str, matches: list[RagMatch]) -> tuple[str, str]:
        provider = (self.settings.llm_provider or "extractive").lower()
        if not matches:
            return NO_RESULT, provider
        if provider == "ollama":
            try:
                return self._ollama_answer(question, matches), "ollama"
            except Exception as exc:  # noqa: BLE001
                logger.warning("ollama generation failed (%s); using extractive fallback", exc)
        elif provider == "openai":
            try:
                return self._openai_answer(question, matches), "openai"
            except Exception as exc:  # noqa: BLE001
                logger.warning("openai generation failed (%s); using extractive fallback", exc)
        return self._extractive_answer(question, matches), "extractive"

    @staticmethod
    def _extractive_answer(question: str, matches: list[RagMatch]) -> str:
        terms = _token_set(question)
        sentences: list[str] = []
        for match in matches[:2]:
            body = match.text.split("\n\n", 1)[-1]
            scored = []
            for sentence in _SENTENCE_RE.split(body):
                overlap = len(terms & _token_set(sentence))
                scored.append((overlap, len(sentence), sentence.strip()))
            scored.sort(key=lambda item: (-item[0], item[1]))
            chosen = [item[2] for item in scored[:2] if item[2]]
            if chosen:
                sentences.append(" ".join(chosen))
        if not sentences:
            return NO_RESULT
        top = matches[0]
        return (
            f"According to the '{top.title}' runbook: "
            + " ".join(sentences)
            + " Treat this as guidance and verify against live telemetry before acting."
        )

    def _prompt(self, question: str, matches: list[RagMatch]) -> str:
        context = "\n\n".join(
            f"[{index + 1}] {match.title}\n{match.text}" for index, match in enumerate(matches)
        )
        return (
            "You are an SRE assistant. Answer only from the runbook context below. "
            "If the context is insufficient, say so. Cite passages as [n].\n\n"
            f"Context:\n{context}\n\nQuestion: {question}\nAnswer:"
        )

    def _ollama_answer(self, question: str, matches: list[RagMatch]) -> str:
        import httpx

        response = httpx.post(
            f"{self.settings.ollama_url.rstrip('/')}/api/generate",
            json={
                "model": self.settings.ollama_model,
                "prompt": self._prompt(question, matches),
                "stream": False,
                "options": {"temperature": 0.1},
            },
            timeout=self.settings.llm_timeout_seconds,
        )
        response.raise_for_status()
        return str(response.json()["response"]).strip()

    def _openai_answer(self, question: str, matches: list[RagMatch]) -> str:
        import httpx

        if not self.settings.openai_api_key:
            raise RuntimeError("NEXUS_OPENAI_API_KEY is not configured")
        response = httpx.post(
            f"{self.settings.openai_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {self.settings.openai_api_key}"},
            json={
                "model": self.settings.openai_model,
                "temperature": 0.1,
                "messages": [
                    {"role": "system", "content": "Answer only from the supplied runbook context."},
                    {"role": "user", "content": self._prompt(question, matches)},
                ],
            },
            timeout=self.settings.llm_timeout_seconds,
        )
        response.raise_for_status()
        return str(response.json()["choices"][0]["message"]["content"]).strip()

    # ---------------- caching ----------------

    def _cache_key(self, question: str, top_k: int | None) -> str:
        digest = hashlib.sha256(
            f"{question}|{top_k}|{self.settings.chroma_collection}".encode()
        ).hexdigest()[:24]
        return f"nexus:rag:{digest}"

    def _redis_client(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        if not self.settings.redis_url:
            return None
        try:
            import redis

            client = redis.Redis.from_url(
                self.settings.redis_url,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
                decode_responses=True,
            )
            client.ping()
            self._redis = client
            logger.info("RAG cache attached to Redis")
        except Exception as exc:  # noqa: BLE001
            logger.info("Redis cache unavailable (%s); continuing without cache", exc)
            self._redis = None
        return self._redis

    def _cache_get(self, key: str) -> RagAnswer | None:
        client = self._redis_client()
        if client is None:
            return None
        try:
            raw = client.get(key)
            if not raw:
                return None
            payload = json.loads(raw)
            return RagAnswer(
                answer=payload["answer"],
                provider=payload["provider"],
                matches=[RagMatch(**match) for match in payload["matches"]],
                latency_ms=0.0,
            )
        except Exception:  # noqa: BLE001
            return None

    def _cache_set(self, key: str, result: RagAnswer) -> None:
        client = self._redis_client()
        if client is None:
            return
        try:
            payload = {
                "answer": result.answer,
                "provider": result.provider,
                "matches": [match.__dict__ for match in result.matches],
            }
            client.setex(key, self.settings.redis_ttl_seconds, json.dumps(payload))
        except Exception as exc:  # noqa: BLE001 - cache is best-effort
            logger.debug("RAG cache write failed: %s", exc)

    def _invalidate_cache(self) -> None:
        client = self._redis_client()
        if client is None:
            return
        try:
            for key in client.scan_iter(match="nexus:rag:*", count=100):
                client.delete(key)
        except Exception as exc:  # noqa: BLE001 - cache is best-effort
            logger.debug("RAG cache invalidation failed: %s", exc)

    # ---------------- stats ----------------

    def stats(self) -> dict:
        return {
            "chunks": self.store.count(),
            "documents": len(self._doc_ids) or self.store.count(),
            "embedder": self.embedder.name,
            "store": self.store.name,
            "dimension": self.dim,
        }


@lru_cache
def get_rag_engine() -> RagEngine:
    return RagEngine()
