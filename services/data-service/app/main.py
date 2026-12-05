"""KisanVaani data-service.

M1a scope: health check and the only door to PostgreSQL + feed cache.
Typed tools are added in M2a/M2b.
"""

from __future__ import annotations

import asyncio

import psycopg
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from .config import get_settings

app = FastAPI(title="KisanVaani Data Service", version="0.1.0")


def _postgres_ok() -> bool:
    try:
        with psycopg.connect(get_settings().dsn, connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001
        return False


@app.get("/health")
async def health() -> JSONResponse:
    ok = await asyncio.to_thread(_postgres_ok)
    payload = {"status": "ok" if ok else "degraded", "postgres": "ok" if ok else "down"}
    return JSONResponse(payload, status_code=200 if ok else 503)
