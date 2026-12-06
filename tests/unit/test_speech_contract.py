"""Speech contracts: Deepgram STT parsing and Sarvam TTS decoding (mocked)."""

from __future__ import annotations

import asyncio
import base64
import importlib
import importlib.util
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "services" / "speech" / "app"


def _load_speech():
    spec = importlib.util.spec_from_file_location(
        "kv_speech", APP_DIR / "__init__.py", submodule_search_locations=[str(APP_DIR)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["kv_speech"] = package
    spec.loader.exec_module(package)
    return (
        importlib.import_module("kv_speech.config"),
        importlib.import_module("kv_speech.stt"),
        importlib.import_module("kv_speech.tts"),
        importlib.import_module("kv_speech.main"),
    )


config, stt, tts, speech_main = _load_speech()


def _stt_payload(text: str, confidence: float, detected: str = "hi") -> dict:
    return {
        "results": {
            "channels": [
                {
                    "detected_language": detected,
                    "alternatives": [{"transcript": text, "confidence": confidence}],
                }
            ]
        }
    }


def _run(handler, call):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await call(client)
    return asyncio.run(go())


def test_stt_parses_hindi_transcript():
    settings = config.Settings(deepgram_api_key="test", stt_min_confidence=0.5)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Token test"
        assert b"soybean" in request.content
        # M8: Hindi uses Deepgram's multilingual mode (better on Hinglish; see lang.py).
        assert request.url.params["language"] == "multi"
        return httpx.Response(200, json=_stt_payload("सोयाबीन का भाव", 0.94))

    result = _run(handler, lambda client: stt.transcribe(b"soybean audio", "audio/webm", "hi", settings, client))

    assert result == {
        "status": "ok",
        "text": "सोयाबीन का भाव",
        "language": "hi",
        "confidence": 0.94,
        "code_mixed": True,
        "duration_seconds": 0.0,
        "stt_mode": "multi",
    }


def test_stt_low_confidence_needs_confirmation():
    settings = config.Settings(deepgram_api_key="test", stt_min_confidence=0.6)

    def handler(_request):
        return httpx.Response(200, json=_stt_payload("ढीमा", 0.2))

    result = _run(handler, lambda client: stt.transcribe(b"x", "audio/webm", "hi", settings, client))
    assert result["status"] == "needs_confirmation"
    assert result["confidence"] == 0.2


def test_stt_multi_marks_code_mixed_and_requires_key():
    settings = config.Settings(deepgram_api_key="test")

    def handler(_request):
        return httpx.Response(200, json=_stt_payload("soybean ka bhav kya hai", 0.9, detected="en"))

    result = _run(handler, lambda client: stt.transcribe(b"x", "audio/webm", "multi", settings, client))
    assert result["language"] == "en"
    assert result["code_mixed"] is True

    with pytest.raises(RuntimeError, match="deepgram_not_configured"):
        _run(
            handler,
            lambda client: stt.transcribe(
                b"x", "audio/webm", "hi", config.Settings(deepgram_api_key=""), client
            ),
        )


def test_tts_decodes_base64_audio_and_falls_back_speaker():
    settings = config.Settings(sarvam_api_key="test", sarvam_speaker="anushka")
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if len(calls) == 1:
            return httpx.Response(400, json={"error": "Speaker 'anushka' is not compatible"})
        return httpx.Response(200, json={"audios": [base64.b64encode(b"mp3-bytes").decode()]})

    audio = _run(handler, lambda client: tts.synthesize("नमस्ते", "hi", settings, client))

    assert audio == b"mp3-bytes"
    assert len(calls) == 2
    assert calls[1].headers["api-subscription-key"] == "test"
    assert b"hi-IN" in calls[1].content
    assert b"anushka" in calls[0].content
    assert b"priya" in calls[1].content


def test_tts_returns_none_on_provider_failure():
    settings = config.Settings(sarvam_api_key="test")

    def handler(_request):
        return httpx.Response(500)

    with pytest.raises(RuntimeError, match="sarvam_error:500"):
        _run(handler, lambda client: tts.synthesize("नमस्ते", "hi", settings, client))

    with pytest.raises(RuntimeError, match="sarvam_not_configured"):
        _run(
            handler,
            lambda client: tts.synthesize("नमस्ते", "hi", config.Settings(sarvam_api_key=""), client),
        )


def test_speech_endpoints_require_jwt_and_return_contracts(monkeypatch):
    speech_main.app.dependency_overrides[speech_main.get_claims] = lambda: {"sub": "F0001"}

    async def fake_transcribe(*_args, **_kwargs):
        return {"status": "ok", "text": "सोयाबीन", "language": "hi", "confidence": 0.9, "code_mixed": False}

    async def fake_synthesize(*_args, **_kwargs):
        return b"audio"

    monkeypatch.setattr(speech_main, "transcribe", fake_transcribe)
    monkeypatch.setattr(speech_main, "synthesize", fake_synthesize)
    client = TestClient(speech_main.app)

    response = client.post("/stt", files={"audio": ("q.webm", b"abc", "audio/webm")}, data={"language": "hi"})
    assert response.status_code == 200
    assert response.json()["text"] == "सोयाबीन"

    audio = client.post("/tts", json={"text": "नमस्ते", "language": "hi"})
    assert audio.status_code == 200
    assert audio.headers["content-type"] == "audio/mpeg"
    assert audio.content == b"audio"

    speech_main.app.dependency_overrides.clear()
    assert TestClient(speech_main.app).post("/tts", json={"text": "x"}).status_code == 401
