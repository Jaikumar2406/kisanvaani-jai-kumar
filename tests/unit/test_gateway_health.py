"""P00 gateway checks: fixed clock and dependency health reporting."""

from fastapi.testclient import TestClient

import app.main as gateway_main

client = TestClient(gateway_main.app)


def test_clock_returns_fixed_time():
    response = client.get("/clock")
    assert response.status_code == 200
    assert response.json()["now"] == "2026-12-01T21:30:00+05:30"


def test_health_ok_when_dependencies_up(monkeypatch):
    async def up(_settings):
        return True

    monkeypatch.setattr(gateway_main, "check_postgres", up)
    monkeypatch.setattr(gateway_main, "check_redis", up)

    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body == {"status": "ok", "postgres": "ok", "redis": "ok"}


def test_health_degraded_when_redis_down(monkeypatch):
    async def up(_settings):
        return True

    async def down(_settings):
        return False

    monkeypatch.setattr(gateway_main, "check_postgres", up)
    monkeypatch.setattr(gateway_main, "check_redis", down)

    response = client.get("/health")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["redis"] == "down"
