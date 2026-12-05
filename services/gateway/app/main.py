"""KisanVaani gateway: the single public front door.

M0 scope only: report dependency health and the fixed clock.
Login, JWT, RBAC, rate limiting and PII masking arrive in later milestones.
"""

from __future__ import annotations

from datetime import datetime

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from .config import get_settings
from .health import check_postgres, check_redis

app = FastAPI(title="KisanVaani Gateway", version="0.1.0")


@app.get("/health")
async def health() -> JSONResponse:
    """Return 200 only when Postgres and Redis both respond."""
    settings = get_settings()
    postgres_ok = await check_postgres(settings)
    redis_ok = await check_redis(settings)
    healthy = postgres_ok and redis_ok

    payload = {
        "status": "ok" if healthy else "degraded",
        "postgres": "ok" if postgres_ok else "down",
        "redis": "ok" if redis_ok else "down",
    }
    return JSONResponse(payload, status_code=200 if healthy else 503)


@app.get("/clock")
async def clock() -> dict[str, str]:
    """Return the fixed application time. Never reads the real clock."""
    fixed = datetime.fromisoformat(get_settings().fixed_now)
    return {"now": fixed.isoformat()}
