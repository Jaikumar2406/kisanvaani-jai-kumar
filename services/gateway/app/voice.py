"""Voice path: browser audio -> Deepgram STT -> orchestrator -> Sarvam TTS.

The answer JSON keeps the text contract. Audio is held in Redis for ten minutes
so the page can play it; the transcript is echoed back with the answer.
"""

from __future__ import annotations

import asyncio
import uuid

import httpx
import redis
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response

from .config import get_settings
from .deps import get_claims, get_token
from .events import answer_fields, record_safety

router = APIRouter()

AUDIO_TTL_SECONDS = 600
MAX_AUDIO_BYTES = 10 * 1024 * 1024


def _save_audio(redis_url: str, audio: bytes, owner: str) -> str:
    audio_id = uuid.uuid4().hex
    client = redis.Redis.from_url(redis_url, socket_connect_timeout=3, socket_timeout=3)
    pipe = client.pipeline()
    pipe.setex(f"audio:{audio_id}", AUDIO_TTL_SECONDS, audio)
    pipe.setex(f"audio_owner:{audio_id}", AUDIO_TTL_SECONDS, owner)
    pipe.execute()
    return audio_id


def _load_audio(redis_url: str, audio_id: str) -> tuple[str | None, bytes | None]:
    client = redis.Redis.from_url(redis_url, socket_connect_timeout=3, socket_timeout=3)
    owner = client.get(f"audio_owner:{audio_id}")
    audio = client.get(f"audio:{audio_id}")
    return (owner.decode() if owner else None, audio)


REPEAT = {
    "en": "I could not hear that clearly. Please try again or type your question.",
    "hi": "आवाज़ साफ़ नहीं आई। कृपया फिर से बोलें या नीचे लिखें।",
    "mr": "आवाज स्पष्ट आला नाही. कृपया पुन्हा बोला किंवा खाली लिहा.",
    "te": "మాట స్పష్టంగా వినిపించలేదు. దయచేసి మళ్లీ చెప్పండి లేదా కింద టైప్ చేయండి.",
    "ta": "குரல் தெளிவாகக் கேட்கவில்லை. மீண்டும் பேசுங்கள் அல்லது கீழே தட்டச்சு செய்யுங்கள்.",
}
# Deepgram's multilingual mode writes Marathi as "hi"; Devanagari text is left
# to the orchestrator, which tells Hindi and Marathi apart.
SURE_LANGUAGES = {"mr", "te", "ta", "en"}


def _needs_confirmation(language: str, confidence: float) -> dict:
    message = REPEAT.get(language, REPEAT["en"])
    return {
        "query_id": uuid.uuid4().hex,
        "outcome": "needs_confirmation",
        "language": language,
        "transcript": None,
        "answer_text": message,
        "audio_url": None,
        "caveats": [],
        "sources": [],
        "confidence": confidence,
        "verdict": {"verdict": "PASS", "rule_id": None, "action": None},
        "needs_info": [],
        "referral": None,
        "ticket": None,
    }


async def _post_speech(path: str, token: str, request_id: str, **kwargs) -> httpx.Response:
    settings = get_settings()
    headers = {"Authorization": f"Bearer {token}", "X-Request-Id": request_id}
    async with httpx.AsyncClient(timeout=60.0) as client:
        return await client.post(f"{settings.speech_service_url}{path}", headers=headers, **kwargs)


@router.post("/ask/voice")
async def ask_voice(
    request: Request,
    audio: UploadFile = File(...),
    language: str | None = Form(default=None),
    claims: dict = Depends(get_claims),
) -> JSONResponse:
    settings = get_settings()
    token = get_token(request)
    data = await audio.read()
    if not data:
        raise HTTPException(status_code=422, detail="empty_audio")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="payload_too_large")

    # The language picked on screen, else the farmer's profile language.
    spoken = language or claims.get("language")
    try:
        stt_response = await _post_speech(
            "/stt",
            token,
            request.state.request_id,
            files={"audio": (audio.filename or "question.webm", data, audio.content_type or "audio/webm")},
            data={"language": spoken} if spoken else None,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="speech_unavailable") from exc

    if stt_response.status_code == 503:
        raise HTTPException(status_code=503, detail="speech_not_configured")
    if stt_response.status_code >= 400:
        raise HTTPException(status_code=502, detail="stt_failed")

    stt = stt_response.json()
    detected_language = stt.get("language") or spoken or "hi"
    if stt.get("status") != "ok" or not stt.get("text"):
        return JSONResponse(_needs_confirmation(spoken or detected_language, float(stt.get("confidence") or 0.0)))

    payload = {
        "identity": {
            "user_id": claims["sub"],
            "role": claims["role"],
            "district": claims.get("district"),
            "language": claims.get("language"),
        },
        "input": {
            "mode": "voice",
            "text": stt["text"],
            "language_hint": detected_language if detected_language in SURE_LANGUAGES else None,
        },
    }
    headers = {"Authorization": f"Bearer {token}", "X-Request-Id": request.state.request_id}
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            upstream = await client.post(
                f"{settings.orchestrator_url}/run", json=payload, headers=headers
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="upstream_timeout") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="upstream_error") from exc

    if upstream.status_code >= 400:
        raise HTTPException(status_code=502, detail="upstream_error")

    answer = upstream.json()
    answer["transcript"] = stt["text"]
    answer["audio_url"] = None
    usage = answer.setdefault("usage", {})
    usage["stt_seconds"] = stt.get("duration_seconds") or 0.0
    usage["stt_mode"] = stt.get("stt_mode")

    answer_text = str(answer.get("speech_text") or answer.get("answer_text") or "")
    usage["tts_chars"] = len(answer_text)
    if answer_text:
        try:
            tts_response = await _post_speech(
                "/tts",
                token,
                request.state.request_id,
                json={"text": answer_text, "language": answer.get("language") or detected_language},
            )
        except httpx.HTTPError:
            tts_response = None

        if tts_response is not None and tts_response.status_code == 200 and tts_response.content:
            try:
                audio_id = await asyncio.to_thread(
                    _save_audio, settings.redis_url, tts_response.content, claims["sub"]
                )
                answer["audio_url"] = f"/api/audio/{audio_id}"
            except redis.RedisError:
                answer["audio_url"] = None

    await record_safety(answer, token)
    request.state.log_fields = answer_fields(answer)
    return JSONResponse(answer)


@router.get("/audio/{audio_id}")
async def get_audio(audio_id: str, claims: dict = Depends(get_claims)) -> Response:
    settings = get_settings()
    try:
        owner, audio = await asyncio.to_thread(_load_audio, settings.redis_url, audio_id)
    except redis.RedisError as exc:
        raise HTTPException(status_code=503, detail="dependency_unavailable") from exc

    if audio is None or owner is None:
        raise HTTPException(status_code=404, detail="not_found")
    if owner != claims["sub"] and claims.get("role") != "admin":
        raise HTTPException(status_code=403, detail="forbidden")

    return Response(
        content=audio,
        media_type="audio/mpeg",
        headers={"Cache-Control": "private, max-age=600"},
    )
