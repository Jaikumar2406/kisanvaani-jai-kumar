"""Orchestrator configuration, read only from environment variables."""

from __future__ import annotations

from datetime import date
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    fixed_now: str = "2026-12-01T21:30:00+05:30"
    data_service_url: str = "http://localhost:8082"
    rag_service_url: str = "http://localhost:8083"
    safety_service_url: str = "http://localhost:8084"
    vision_service_url: str = "http://localhost:8086"
    confidence_min: float = 0.60
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"

    @property
    def fixed_today(self) -> date:
        return date.fromisoformat(self.fixed_now[:10])


@lru_cache
def get_settings() -> Settings:
    return Settings()
