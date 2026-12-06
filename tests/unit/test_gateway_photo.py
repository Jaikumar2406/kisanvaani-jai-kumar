"""P39 gateway: POST /ask/photo checks the upload and passes it on in memory."""

from __future__ import annotations

import base64

import pytest
from fastapi.testclient import TestClient

import app.main as gateway_main
import app.photo as photo

FARMER = {"role": "farmer", "display_name_masked": "M*** S***", "district": "Erode", "language": "en"}


@pytest.fixture
def sent(monkeypatch):
    captured: dict = {}

    class Orchestrator:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json=None, headers=None):
            captured.update(json=json, url=url)

            class Response:
                status_code = 200

                @staticmethod
                def json():
                    return {"outcome": "retake_photo", "answer_text": "retake"}

            return Response()

    monkeypatch.setattr(gateway_main, "lookup_identity", lambda _settings, _id: dict(FARMER))
    monkeypatch.setattr(photo.httpx, "AsyncClient", Orchestrator)
    return captured


def _client() -> TestClient:
    client = TestClient(gateway_main.app)
    client.post("/auth/login", json={"id": "F0036", "code": "123456"})
    return client


def test_photo_is_forwarded_base64_with_photo_mode(sent):
    response = _client().post(
        "/ask/photo",
        files={"image": ("leaf.jpg", b"\xff\xd8jpeg-bytes", "image/jpeg")},
        data={"text": "What is wrong?", "language": "ta"},
    )
    assert response.status_code == 200 and response.json()["outcome"] == "retake_photo"
    given = sent["json"]["input"]
    assert given["mode"] == "photo" and base64.b64decode(given["image_b64"]) == b"\xff\xd8jpeg-bytes"
    assert given["text"] == "What is wrong?" and given["language_hint"] is None  # words decide the language


def test_photo_alone_uses_the_picked_language(sent):
    _client().post("/ask/photo", files={"image": ("leaf.png", b"png", "image/png")}, data={"language": "te"})
    assert sent["json"]["input"]["language_hint"] == "te"


def test_only_images_within_the_size_limit(sent, monkeypatch):
    client = _client()
    assert client.post("/ask/photo", files={"image": ("a.pdf", b"%PDF", "application/pdf")}).status_code == 415
    assert client.post("/ask/photo", files={"image": ("a.jpg", b"", "image/jpeg")}).status_code == 422
    monkeypatch.setattr(photo, "MAX_IMAGE_BYTES", 10)
    assert client.post("/ask/photo", files={"image": ("a.jpg", b"x" * 11, "image/jpeg")}).status_code == 413
    assert sent == {}


def test_photo_needs_a_login(sent):
    assert TestClient(gateway_main.app).post(
        "/ask/photo", files={"image": ("a.jpg", b"x", "image/jpeg")}
    ).status_code == 401
