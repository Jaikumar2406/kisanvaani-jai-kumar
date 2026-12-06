"""Gateway voice path: STT -> orchestrator -> TTS, plus audio retrieval."""

from __future__ import annotations

from fastapi.testclient import TestClient

import app.main as gateway_main
import app.voice as voice

FARMER = {
    "role": "farmer",
    "display_name_masked": "R*** P***",
    "district": "Indore",
    "language": "hi",
}


def _lookup(_settings, login_id):
    if login_id in {"F0001", "F0002"}:
        return dict(FARMER)
    return None


def _login(client: TestClient, login_id: str = "F0001"):
    response = client.post("/auth/login", json={"id": login_id, "code": "123456"})
    assert response.status_code == 200


class FakeResponse:
    def __init__(self, status_code: int = 200, payload: dict | None = None, content: bytes = b""):
        self.status_code = status_code
        self._payload = payload or {}
        self.content = content

    def json(self):
        return self._payload


def test_voice_requires_login():
    fresh = TestClient(gateway_main.app)
    response = fresh.post("/ask/voice", files={"audio": ("q.webm", b"abc", "audio/webm")})
    assert response.status_code == 401


def test_voice_end_to_end_returns_transcript_and_audio(monkeypatch):
    monkeypatch.setattr(gateway_main, "lookup_identity", _lookup)
    calls = []

    async def fake_post_speech(path, token, request_id, **kwargs):
        calls.append((path, kwargs))
        if path == "/stt":
            return FakeResponse(
                payload={
                    "status": "ok",
                    "text": "सोयाबीन का भाव इंदौर में क्या है?",
                    "language": "hi",
                    "confidence": 0.93,
                    "code_mixed": False,
                }
            )
        return FakeResponse(content=b"mp3-bytes")

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json=None, headers=None):
            assert json["input"]["mode"] == "voice"
            assert json["input"]["text"].startswith("सोयाबीन")
            return FakeResponse(
                payload={
                    "outcome": "answered",
                    "language": "hi",
                    "answer_text": "सोयाबीन का मॉडल भाव ₹4850 है।",
                    "sources": [{"type": "feed", "name": "prices_latest", "file": "prices_latest.json"}],
                    "caveats": [],
                    "confidence": 1.0,
                }
            )

    monkeypatch.setattr(voice, "_post_speech", fake_post_speech)
    monkeypatch.setattr(voice.httpx, "AsyncClient", FakeAsyncClient)
    monkeypatch.setattr(voice, "_save_audio", lambda *args: "audio123")

    client = TestClient(gateway_main.app)
    _login(client)
    response = client.post(
        "/ask/voice",
        files={"audio": ("q.webm", b"voice-bytes", "audio/webm")},
        data={"language": "hi"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["transcript"].startswith("सोयाबीन")
    assert body["audio_url"] == "/api/audio/audio123"
    assert body["answer_text"].startswith("सोयाबीन")
    assert calls[0][0] == "/stt"
    assert calls[1][0] == "/tts"


def test_voice_low_confidence_asks_to_repeat(monkeypatch):
    monkeypatch.setattr(gateway_main, "lookup_identity", _lookup)

    async def fake_post_speech(_path, _token, _request_id, **_kwargs):
        return FakeResponse(
            payload={
                "status": "needs_confirmation",
                "text": "",
                "language": "hi",
                "confidence": 0.2,
                "code_mixed": False,
            }
        )

    monkeypatch.setattr(voice, "_post_speech", fake_post_speech)
    client = TestClient(gateway_main.app)
    _login(client)

    response = client.post("/ask/voice", files={"audio": ("q.webm", b"x", "audio/webm")})
    assert response.status_code == 200
    assert response.json()["outcome"] == "needs_confirmation"
    assert response.json()["audio_url"] is None


def test_audio_is_owner_only(monkeypatch):
    monkeypatch.setattr(gateway_main, "lookup_identity", _lookup)
    monkeypatch.setattr(voice, "_load_audio", lambda *_args: ("F0001", b"mp3"))

    client = TestClient(gateway_main.app)
    _login(client)
    own = client.get("/audio/abc")
    assert own.status_code == 200
    assert own.headers["content-type"] == "audio/mpeg"

    client.post("/auth/logout")
    _login(client, "F0002")
    assert client.get("/audio/abc").status_code == 403
