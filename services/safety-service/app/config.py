"""Safety-service configuration, read only from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    jwt_secret: str = "change_me_jwt_secret"
    data_service_url: str = "http://localhost:8082"
    reference_ttl_seconds: int = 600

    # pesticide_safety_policy.md section 3: no spraying at 50% rain or wind above 15 km/h.
    rain_probability_limit: int = 50
    wind_kmph_limit: int = 15
    confidence_min: float = 0.60


@lru_cache
def get_settings() -> Settings:
    return Settings()
