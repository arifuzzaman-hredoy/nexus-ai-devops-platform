"""RAG ingestion, retrieval and statistics endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.security import require_api_key
from app.observability.metrics import RAG_QUERIES
from app.rag.engine import get_rag_engine
from app.schemas.rag import (
    ChunkMatch,
    Citation,
    IngestRequest,
    IngestResponse,
    QueryRequest,
    QueryResponse,
    RagStats,
)

router = APIRouter(prefix="/rag", tags=["rag"])


@router.post(
    "/documents",
    response_model=IngestResponse,
    dependencies=[Depends(require_api_key)],
    summary="Ingest documents into the vector store",
)
def ingest_documents(payload: IngestRequest) -> IngestResponse:
    settings = get_settings()
    result = get_rag_engine().ingest([document.model_dump() for document in payload.documents])
    return IngestResponse(
        documents=result["documents"],
        chunks=result["chunks"],
        collection=settings.chroma_collection,
    )


@router.post("/query", response_model=QueryResponse, summary="Ask a runbook question")
def query(payload: QueryRequest) -> QueryResponse:
    answer = get_rag_engine().query(payload.question, top_k=payload.top_k)
    RAG_QUERIES.labels(provider=answer.provider, cached=str(answer.cached).lower()).inc()
    return QueryResponse(
        answer=answer.answer,
        provider=answer.provider,
        citations=[
            Citation(chunk_id=m.chunk_id, title=m.title, score=round(m.score, 4))
            for m in answer.matches
        ],
        matches=[
            ChunkMatch(
                chunk_id=m.chunk_id,
                doc_id=m.doc_id,
                title=m.title,
                text=m.text,
                score=round(m.score, 4),
                metadata={"heading": m.metadata.get("heading", "")},
            )
            for m in answer.matches
        ],
        latency_ms=answer.latency_ms,
        cached=answer.cached,
    )


@router.get("/stats", response_model=RagStats, summary="Vector store statistics")
def stats() -> RagStats:
    return RagStats(**get_rag_engine().stats())
