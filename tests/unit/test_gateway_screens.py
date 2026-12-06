"""P41-P42 gateway routes: role guards first, then the caller's token goes upstream."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import app.main as gateway_main
import app.screens as screens

ACCOUNTS = {
    "F0036": {"role": "farmer", "display_name_masked": "M*** S***", "district": "Erode", "language": "en"},
    "S101": {"role": "expert", "display_name_masked": "D*** A***", "district": None, "language": "en"},
    "S008": {"role": "field_officer", "display_name_masked": "F*** O***", "district": "Erode", "language": "ta"},
}


class _Upstream:
    def __init__(self, status_code=200, payload=None):
        self.status_code, self._payload = status_code, payload or {"ok": True}

    def json(self):
        return self._payload


@pytest.fixture
def calls(monkeypatch):
    seen: list[tuple] = []

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def request(self, method, url, headers=None, **kwargs):
            seen.append((method, url, headers, kwargs))
            return _Upstream(404, {"detail": "not_found"}) if url.endswith("/TKT-99999") else _Upstream()

    monkeypatch.setattr(gateway_main, "lookup_identity", lambda _settings, login_id: dict(ACCOUNTS[login_id]))
    monkeypatch.setattr(screens.httpx, "AsyncClient", Client)
    return seen


def _client(user: str) -> TestClient:
    client = TestClient(gateway_main.app)
    assert client.post("/auth/login", json={"id": user, "code": "123456"}).status_code == 200
    return client


@pytest.mark.parametrize(
    ("user", "method", "path"),
    [
        ("F0036", "get", "/expert/tickets"),
        ("F0036", "post", "/expert/tickets/TKT-00001/resolve"),
        ("F0036", "get", "/officer/farmers"),
        ("S008", "get", "/expert/tickets"),
        ("S101", "get", "/officer/farmers/F0036"),
        ("S101", "get", "/me/records"),
    ],
)
def test_wrong_role_is_refused_before_any_upstream_call(user, method, path, calls):
    response = getattr(_client(user), method)(path)
    assert response.status_code == 403
    assert calls == []


def test_routes_forward_the_callers_token(calls):
    expert = _client("S101")
    assert expert.get("/expert/tickets", params={"status": "open"}).status_code == 200
    assert expert.post("/expert/tickets/TKT-00001/reply", json={"text": "Send a photo"}).status_code == 200
    method, url, headers, kwargs = calls[-1]
    assert method == "POST" and url.endswith("/expert/tickets/TKT-00001/reply")
    assert headers["Authorization"].startswith("Bearer ")
    assert kwargs["json"]["text"] == "Send a photo"
    assert calls[0][3]["params"] == {"status": "open"}


def test_not_found_upstream_stays_not_found(calls):
    assert _client("S101").get("/expert/tickets/TKT-99999").status_code == 404


def test_requests_need_a_login(calls):
    assert TestClient(gateway_main.app).get("/me/records").status_code == 401


# --- P43 admin and the farmer dashboard feeds ---------------------------------

ACCOUNTS["S900"] = {"role": "admin", "display_name_masked": "A*** U***", "district": None, "language": "en"}


@pytest.mark.parametrize("user", ["F0036", "S101", "S008"])
def test_only_the_admin_reaches_the_admin_overview(calls, user):
    assert _client(user).get("/admin/overview").status_code == 403
    assert calls == []


def test_admin_overview_is_forwarded_with_the_admins_token(calls):
    assert _client("S900").get("/admin/overview").status_code == 200
    method, url, headers, _ = calls[0]
    assert (method, url.rsplit("/", 2)[-2:]) == ("GET", ["admin", "overview"])
    assert headers["Authorization"].startswith("Bearer ")


def test_weather_uses_the_district_in_the_token_not_the_request(calls):
    assert _client("F0036").get("/me/weather", params={"district": "Indore"}).status_code == 200
    assert calls[0][1].endswith("/weather/Erode")


def test_no_district_means_no_weather(calls):
    assert _client("S101").get("/me/weather").status_code == 404
    assert calls == []


def test_sign_in_writes_an_audit_entry_and_a_log_line(calls, no_login_audit, capsys):
    _client("S101")
    assert no_login_audit == ["/audit/login"]
    lines = [line for line in capsys.readouterr().out.splitlines() if '"event": "request"' in line]
    assert any('"path": "/auth/login"' in line and '"user": "S101"' in line and '"role": "expert"' in line
               for line in lines)


def test_schemes_list_is_forwarded_for_any_signed_in_role(calls):
    assert _client("F0036").get("/schemes").status_code == 200
    assert calls[0][1].endswith("/reference/schemes")


def test_expert_tools_are_for_experts_only(calls):
    assert _client("F0036").get("/expert/activity").status_code == 403
    assert _client("F0036").post("/kb/search", json={"query": "soybean rust"}).status_code == 403
    assert calls == []
    assert _client("S101").get("/expert/activity").status_code == 200
    assert calls[0][1].endswith("/expert/activity")


def test_officers_may_search_the_knowledge_base_but_farmers_may_not(calls, monkeypatch):
    class Search:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json=None, headers=None):
            calls.append(("POST", url, headers, json))
            return _Upstream(200, {"results": []})

    monkeypatch.setattr(screens.httpx, "AsyncClient", Search)
    assert _client("F0036").post("/kb/search", json={"query": "soybean rust"}).status_code == 403
    assert _client("S008").post("/kb/search", json={"query": "soybean rust"}).status_code == 200
    assert calls[-1][3]["include_superseded"] is False


def test_send_code_needs_a_known_id_or_a_phone(calls, monkeypatch):
    client = TestClient(gateway_main.app)
    monkeypatch.setattr(gateway_main, "lookup_identity", lambda _settings, login_id: ACCOUNTS.get(login_id))
    assert client.post("/auth/code", json={"id": "F0036"}).json()["sent"] is True
    assert client.post("/auth/code", json={"id": "F9999"}).status_code == 404
    assert client.post("/auth/code", json={"phone": "12"}).status_code == 400
    assert client.post("/auth/code", json={"phone": "+91 98765 43210"}).status_code == 200


def test_signup_needs_the_code_and_a_known_district(calls, monkeypatch):
    created = []
    monkeypatch.setattr(gateway_main, "known_districts", lambda _settings: ["Erode", "Indore"])
    monkeypatch.setattr(gateway_main, "create_farmer_account",
                        lambda _settings, district, language, name: created.append((district, language, name)) or "F1001")
    client = TestClient(gateway_main.app)
    body = {"name": "  Meena   Devi ", "phone": "9876543210", "district": "Erode", "language": "ta", "code": "000000"}
    assert client.post("/auth/signup", json=body).status_code == 401
    assert client.post("/auth/signup", json={**body, "code": "123456", "district": "Atlantis"}).status_code == 400
    response = client.post("/auth/signup", json={**body, "code": "123456"})
    assert response.status_code == 200 and response.json()["id"] == "F1001"
    assert created == [("Erode", "ta", "Meena Devi")]
    me = client.get("/auth/me").json()
    assert (me["user_id"], me["role"], me["district"]) == ("F1001", "farmer", "Erode")


def test_signup_cannot_create_staff(calls, monkeypatch):
    monkeypatch.setattr(gateway_main, "known_districts", lambda _settings: ["Erode"])
    client = TestClient(gateway_main.app)
    body = {"name": "x", "phone": "9876543210", "district": "Erode", "language": "en", "code": "123456", "role": "admin"}
    monkeypatch.setattr(gateway_main, "create_farmer_account", lambda *args: "F1002")
    assert client.post("/auth/signup", json=body).json()["role"] == "farmer"
