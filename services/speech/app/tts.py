"""Sarvam Bulbul text to speech.

Sarvam returns base64 audio. A provider failure yields no audio so the caller
can still show the answer as text.
"""

from __future__ import annotations

import base64

import httpx

from .config import Settings

LANGUAGE_CODES = {
    "hi": "hi-IN",
    "mr": "mr-IN",
    "te": "te-IN",
    "ta": "ta-IN",
    "en": "en-IN",
}


def language_code(language: str | None) -> str:
    return LANGUAGE_CODES.get((language or "hi").strip().lower(), "hi-IN")


def _body(text: str, language: str, settings: Settings, model: str, speaker: str) -> dict:
    return {
        "text": text[: settings.tts_max_chars],
        "target_language_code": language_code(language),
        "speaker": speaker,
        "model": model,
        "pace": 1.0,
        "speech_sample_rate": 22050,
        "enable_preprocessing": True,
    }


def decode_audio(payload: dict) -> bytes | None:
    audios = payload.get("audios") or []
    if not audios:
        audio = payload.get("audio")
        if not audio:
            return None
        audios = [audio]
    try:
        return base64.b64decode(audios[0])
    except (ValueError, TypeError):
        return None


async def synthesize(
    text: str,
    language: str | None,
    settings: Settings,
    client: httpx.AsyncClient,
) -> bytes | None:
    if not settings.sarvam_api_key:
        raise RuntimeError("sarvam_not_configured")
    if not text.strip():
        return None

    headers = {"api-subscription-key": settings.sarvam_api_key}
    speakers = [settings.sarvam_speaker]
    if settings.sarvam_speaker != "priya":
        speakers.append("priya")

    last_error = "sarvam_error"
    for speaker in speakers:
        response = await client.post(
            settings.sarvam_tts_url,
            json=_body(text, language or "hi", settings, settings.sarvam_model, speaker),
            headers=headers,
            timeout=settings.request_timeout_seconds,
        )
        if response.status_code < 400:
            audio = decode_audio(response.json())
            if audio:
                return audio
            last_error = "sarvam_empty_audio"
            continue
        last_error = f"sarvam_error:{response.status_code}"
        if response.status_code == 400 and "speaker" in response.text.lower():
            continue

    raise RuntimeError(last_error)
