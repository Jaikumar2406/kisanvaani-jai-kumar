"""Data-service configuration, read only from environment variables."""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    fixed_now: str = "2026-12-01T21:30:00+05:30"

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "kisanvaani"
    # Data-service connects as the non-superuser app role so RLS applies.
    postgres_user: str = "kv_app"
    postgres_password: str = "change_me_local"

    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change_me_jwt_secret"
    data_pack_dir: str = "/data"
    price_stale_days: int = 3
    price_history_days: int = 30

    @property
    def dsn(self) -> str:
        return (
            f"host={self.postgres_host} port={self.postgres_port} "
            f"dbname={self.postgres_db} user={self.postgres_user} "
            f"password={self.postgres_password}"
        )

    @property
    def fixed_today(self) -> date:
        return date.fromisoformat(self.fixed_now[:10])

    @property
    def feeds_dir(self) -> Path:
        return Path(self.data_pack_dir) / "feeds"


@lru_cache
def get_settings() -> Settings:
    return Settings()
