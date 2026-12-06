"""Application settings.

All runtime configuration is environment driven with the ``NEXUS_`` prefix so
that the same image can run locally, in CI, and in Kubernetes. Defaults are
safe for offline local development: SQLite, in-process vector store, hash
embeddings and an extractive answer generator that needs no external LLM.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NEXUS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- Identity ---
    app_name: str = "NEXUS AI Platform"
    version: str = "0.1.0"
    environment: str = "local"
    api_v1_prefix: str = "/api/v1"

    # --- Logging / security ---
    log_level: str = "INFO"
    api_key: str = "dev-local-key"
    cors_origins: str = "*"
    max_request_bytes: int = 2_000_000

    # --- Persistence ---
    database_url: str = "sqlite:///./data/nexus.db"
    redis_url: str | None = None
    redis_ttl_seconds: int = 300

    # --- ML ---
    model_dir: Path = Field(default=Path("artifacts/models"))
    model_name: str = "incident_severity"
    mlflow_tracking_uri: str | None = None

    # --- RAG ---
    embedding_provider: str = "hash"  # hash | ollama | sentence-transformers
    embedding_dim: int = 384
    vector_store: str = "memory"  # memory | chroma
    chroma_url: str = "http://localhost:8000"
    chroma_collection: str = "nexus_runbooks"
    rag_top_k: int = 4
    rag_min_score: float = 0.05
    corpus_dir: Path = Field(default=Path("app/rag/corpus"))

    # --- LLM ---
    llm_provider: str = "extractive"  # extractive | ollama | openai
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 60.0

    # --- Observability ---
    otel_service_name: str = "nexus-api"
    otel_exporter_otlp_endpoint: str | None = None
    metrics_enabled: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
