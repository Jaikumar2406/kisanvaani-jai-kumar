"""KisanVaani speech-service: Deepgram STT and Sarvam TTS (internal only)."""

from __future__ import annotations

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .config import get_settings
from .deps import get_claims
from .stt import transcribe
from .tts import synthesize

app = FastAPI(title="KisanVaani Speech Service", version="0.1.0")


@app.get("/health")
async def health() -> dict:
    settings = get_settings()
    return {
        "status": "ok",
        "stt": "configured" if settings.deepgram_api_key else "missing_key",
        "tts": "configured" if settings.sarvam_api_key else "missing_key",
    }


@app.post("/stt")
async def speech_to_text(
    audio: UploadFile = File(...),
    language: str | None = Form(default=None),
    claims: dict = Depends(get_claims),
) -> dict:
    settings = get_settings()
    data = await audio.read()
    if not data:
        raise HTTPException(status_code=422, detail="empty_audio")
    if len(data) > settings.max_audio_bytes:
        raise HTTPException(status_code=413, detail="payload_too_large")

    content_type = audio.content_type or "audio/webm"
    if not (content_type.startswith("audio/") or content_type in {"video/webm", "application/octet-stream"}):
        raise HTTPException(status_code=415, detail="unsupported_media")

    try:
        async with httpx.AsyncClient() as client:
            return await transcribe(data, content_type, language, settings, client)
    except RuntimeError as exc:
        detail = str(exc)
        if detail.endswith("not_configured"):
            raise HTTPException(status_code=503, detail=detail) from exc
        raise HTTPException(status_code=502, detail=detail) from exc


class TTSRequest(BaseModel):
    text: str = Field(min_length=1)
    language: str = "hi"


@app.post("/tts")
async def text_to_speech(body: TTSRequest, claims: dict = Depends(get_claims)) -> Response:
    settings = get_settings()
    try:
        async with httpx.AsyncClient() as client:
            audio = await synthesize(body.text, body.language, settings, client)
    except RuntimeError as exc:
        if str(exc).endswith("not_configured"):
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return Response(status_code=204)
    if not audio:
        return Response(status_code=204)
    return Response(content=audio, media_type="audio/mpeg")
