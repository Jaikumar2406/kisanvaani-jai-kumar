"""Speech-service configuration."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    jwt_secret: str = "change_me_jwt_secret"

    deepgram_api_key: str = ""
    deepgram_url: str = "https://api.deepgram.com/v1/listen"
    deepgram_model: str = "nova-3"
    stt_min_confidence: float = 0.55

    sarvam_api_key: str = ""
    sarvam_tts_url: str = "https://api.sarvam.ai/text-to-speech"
    sarvam_model: str = "bulbul:v3"
    sarvam_speaker: str = "priya"
    tts_max_chars: int = 2000

    request_timeout_seconds: float = 45.0
    max_audio_bytes: int = 10 * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
