"""Deepgram Nova-3 speech to text.

Audio is sent straight to Deepgram and never written to disk. The parser is a
pure function so the contract can be tested without a network call.
"""

from __future__ import annotations

import httpx

from .config import Settings
from .lang import stt_request_language

SUPPORTED_LANGUAGES = {"hi", "mr", "te", "ta", "en", "multi"}
SCRIPT_LANGUAGES = (("hi", "\u0900", "\u097f"), ("te", "\u0c00", "\u0c7f"), ("ta", "\u0b80", "\u0bff"))


def pick_language(language: str | None) -> str:
    """The Deepgram language for a farmer's language; see lang.py for why."""

    return stt_request_language(language)


def _script_language(text: str) -> str | None:
    for code, start, end in SCRIPT_LANGUAGES:
        if any(start <= char <= end for char in text):
            return code
    return None


def _has_latin(text: str) -> bool:
    return any("a" <= char.lower() <= "z" for char in text)


def parse_response(payload: dict, requested: str, min_confidence: float) -> dict:
    channels = (payload.get("results") or {}).get("channels") or []
    alternative = ((channels[0] if channels else {}).get("alternatives") or [{}])[0]
    text = str(alternative.get("transcript") or "").strip()
    confidence = float(alternative.get("confidence") or 0.0)

    detected = (
        payload.get("results", {}).get("channels", [{}])[0].get("detected_language")
        if payload.get("results", {}).get("channels")
        else None
    )
    language = str(detected or requested or "multi").split("-")[0].lower()
    if language not in {"hi", "mr", "te", "ta", "en"}:
        language = _script_language(text) or ("hi" if requested == "multi" and not _has_latin(text) else "en")

    code_mixed = requested == "multi" or (_has_latin(text) and _script_language(text) is not None)
    status = "ok" if text and confidence >= min_confidence else "needs_confirmation"
    return {
        "status": status,
        "text": text,
        "language": language,
        "confidence": round(confidence, 4),
        "code_mixed": bool(code_mixed),
        # Billed audio length and model mode (multilingual is priced higher), for P47.
        "duration_seconds": round(float((payload.get("metadata") or {}).get("duration") or 0.0), 2),
        "stt_mode": requested,
    }


async def transcribe(
    audio: bytes,
    content_type: str,
    language: str | None,
    settings: Settings,
    client: httpx.AsyncClient,
) -> dict:
    if not settings.deepgram_api_key:
        raise RuntimeError("deepgram_not_configured")

    requested = pick_language(language)
    params = {
        "model": settings.deepgram_model,
        "smart_format": "true",
        "punctuate": "true",
        "language": requested,
    }
    headers = {
        "Authorization": f"Token {settings.deepgram_api_key}",
        "Content-Type": content_type or "application/octet-stream",
    }
    response = await client.post(
        settings.deepgram_url,
        params=params,
        headers=headers,
        content=audio,
        timeout=settings.request_timeout_seconds,
    )
    if response.status_code >= 400:
        raise RuntimeError(f"deepgram_error:{response.status_code}")

    return parse_response(response.json(), requested, settings.stt_min_confidence)
