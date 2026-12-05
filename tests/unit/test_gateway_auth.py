"""M3 gateway: masking, JWT round-trip, login/me/logout, /ask proxy."""

from fastapi.testclient import TestClient

import app.main as gateway_main
from app.auth import decode_token, issue_token
from app.config import Settings
from app.masking import mask_name, mask_phone

client = TestClient(gateway_main.app)

FARMER = {
    "role": "farmer",
    "display_name_masked": "R*** P***",
    "district": "Indore",
    "language": "hi",
}


def test_masking_never_leaks_full_pii():
    assert mask_name("Ramesh Patel") == "R*** P***"
    assert mask_name("") == ""
    assert mask_phone("9876543210") == "98XXXXXX10"
    assert mask_phone("") == ""


def test_token_round_trip():
    settings = Settings(jwt_secret="test_secret")
    token = issue_token(
        settings,
        {"user_id": "F0001", "role": "farmer", "district": "Indore", "language": "hi"},
    )
    claims = decode_token(settings, token)
    assert claims["sub"] == "F0001"
    assert claims["role"] == "farmer"
    assert claims["district"] == "Indore"


def _fake_lookup(_settings, login_id):
    return dict(FARMER) if login_id == "F0001" else None


def test_login_me_logout_flow(monkeypatch):
    monkeypatch.setattr(gateway_main, "lookup_identity", _fake_lookup)

    login = client.post("/auth/login", json={"id": "F0001", "code": "123456"})
    assert login.status_code == 200
    assert login.json() == {
        "role": "farmer",
        "language": "hi",
        "display_name_masked": "R*** P***",
    }
    assert "kv_token" in login.cookies

    me = client.get("/auth/me")
    assert me.status_code == 200
    assert me.json()["user_id"] == "F0001"
    assert me.json()["district"] == "Indore"

    logout = client.post("/auth/logout")
    assert logout.status_code == 204
    assert client.get("/auth/me").status_code == 401


def test_login_rejects_bad_code_and_unknown_id(monkeypatch):
    monkeypatch.setattr(gateway_main, "lookup_identity", _fake_lookup)

    assert client.post("/auth/login", json={"id": "F0001", "code": "000000"}).status_code == 401
    assert client.post("/auth/login", json={"id": "F9999", "code": "123456"}).status_code == 404


def test_ask_requires_login():
    fresh = TestClient(gateway_main.app)
    assert fresh.post("/ask", json={"text": "soybean price"}).status_code == 401


def test_ask_forwards_to_orchestrator(monkeypatch):
    monkeypatch.setattr(gateway_main, "lookup_identity", _fake_lookup)

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"outcome": "answered", "answer_text": "modal Rs 4850/quintal", "sources": []}

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(gateway_main.httpx, "AsyncClient", FakeAsyncClient)

    local = TestClient(gateway_main.app)
    assert local.post("/auth/login", json={"id": "F0001", "code": "123456"}).status_code == 200
    response = local.post("/ask", json={"text": "soybean price Indore"})
    assert response.status_code == 200
    assert response.json()["answer_text"].startswith("modal")
