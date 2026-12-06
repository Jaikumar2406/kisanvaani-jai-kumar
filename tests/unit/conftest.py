"""Unit-test defaults for the gateway."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def no_login_audit(monkeypatch):
    """Sign-in writes an audit entry through data-service; unit tests fake the HTTP
    client per test, so the audit call is stubbed here and tested on its own."""

    try:
        import app.main as gateway_main
    except ImportError:
        return

    calls: list[str] = []

    async def record(path, token, request_id):
        calls.append(path)

    monkeypatch.setattr(gateway_main, "record_audit", record)
    return calls
