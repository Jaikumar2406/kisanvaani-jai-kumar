"""Gateway configuration, read only from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All gateway settings. Defaults let the service run without a .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Fixed clock — every service uses this string, never the real clock.
    fixed_now: str = "2026-12-01T21:30:00+05:30"

    # PostgreSQL
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "kisanvaani"
    postgres_user: str = "kisanvaani"
    postgres_password: str = "change_me_local"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Qdrant (not used by the gateway yet, kept for completeness)
    qdrant_url: str = "http://qdrant:6333"

    gateway_port: int = 8080

    # Auth
    jwt_secret: str = "change_me_jwt_secret"
    demo_otp: str = "123456"
    jwt_ttl_minutes: int = 480

    # Internal services
    orchestrator_url: str = "http://localhost:8081"
    data_service_url: str = "http://localhost:8082"
    rag_service_url: str = "http://localhost:8083"
    speech_service_url: str = "http://localhost:8085"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
