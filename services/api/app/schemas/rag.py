"""RAG request/response contracts."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Document(BaseModel):
    id: str | None = Field(default=None, max_length=120)
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=100_000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestRequest(BaseModel):
    documents: list[Document] = Field(min_length=1, max_length=50)


class IngestResponse(BaseModel):
    documents: int
    chunks: int
    collection: str


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    top_k: int | None = Field(default=None, ge=1, le=10)


class Citation(BaseModel):
    chunk_id: str
    title: str
    score: float


class ChunkMatch(BaseModel):
    chunk_id: str
    doc_id: str
    title: str
    text: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class QueryResponse(BaseModel):
    answer: str
    provider: str
    citations: list[Citation]
    matches: list[ChunkMatch]
    latency_ms: float
    cached: bool = False


class RagStats(BaseModel):
    chunks: int
    documents: int
    embedder: str
    store: str
    dimension: int
