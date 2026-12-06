"""Configuration for the document retrieval service."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    jwt_secret: str = "change_me_jwt_secret"
    fixed_now: str = "2026-12-01T21:30:00+05:30"

    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "kb_chunks"

    knowledge_dir: str = "/knowledge"
    rag_min_score: float = 0.35
    rag_top_k: int = 3
    ingest_skip_if_indexed: bool = True

    gemini_api_key: str = ""
    rag_embed_provider: str = "auto"
    rag_embed_model: str = "gemini-embedding-001"
    rag_embed_dim: int = 768
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    request_timeout_seconds: float = 60.0

    ocr_languages: str = "eng"
    chunk_max_tokens: int = 450
    chunk_min_tokens: int = 150
    chunk_overlap_tokens: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
