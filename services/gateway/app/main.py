"""KisanVaani gateway: the single public front door.

M3 scope: demo login -> JWT, identity lookup, and a thin /ask proxy to the
orchestrator. Rate limiting and richer RBAC guards arrive later.
"""

from __future__ import annotations

import uuid
from datetime import datetime

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from .auth import issue_token, lookup_identity
from .config import get_settings
from .deps import COOKIE_NAME, get_claims, get_token
from .events import record_safety
from .health import check_postgres, check_redis
from .photo import router as photo_router
from .screens import router as screens_router
from .tickets import router as tickets_router
from .voice import router as voice_router

app = FastAPI(title="KisanVaani Gateway", version="0.2.0")
app.include_router(voice_router)
app.include_router(tickets_router)
app.include_router(screens_router)
app.include_router(photo_router)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-Id"] = request_id
    return response


# --------------------------------------------------------------------------- #
# System
# --------------------------------------------------------------------------- #
@app.get("/health")
async def health() -> JSONResponse:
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
    fixed = datetime.fromisoformat(get_settings().fixed_now)
    return {"now": fixed.isoformat()}


# --------------------------------------------------------------------------- #
# Auth
# --------------------------------------------------------------------------- #
class LoginRequest(BaseModel):
    id: str = Field(min_length=1)
    code: str = Field(min_length=1)


@app.post("/auth/login")
async def login(body: LoginRequest) -> JSONResponse:
    settings = get_settings()
    if body.code != settings.demo_otp:
        raise HTTPException(status_code=401, detail="unauthenticated")

    info = lookup_identity(settings, body.id)
    if info is None:
        raise HTTPException(status_code=404, detail="not_found")

    identity = {"user_id": body.id, **info}
    token = issue_token(settings, identity)
    payload = {
        "role": info["role"],
        "language": info["language"],
        "display_name_masked": info["display_name_masked"],
    }
    response = JSONResponse(payload)
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=settings.jwt_ttl_minutes * 60,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return response


@app.get("/auth/me")
async def me(claims: dict = Depends(get_claims)) -> dict:
    return {
        "user_id": claims["sub"],
        "role": claims["role"],
        "district": claims.get("district"),
        "language": claims.get("language"),
    }


@app.post("/auth/logout")
async def logout() -> Response:
    response = Response(status_code=204)
    response.delete_cookie(COOKIE_NAME, path="/")
    return response


# --------------------------------------------------------------------------- #
# Ask (thin proxy)
# --------------------------------------------------------------------------- #
class AskRequest(BaseModel):
    text: str = Field(min_length=1)
    language: str | None = None
    session_id: str | None = None


@app.post("/ask")
async def ask(
    body: AskRequest,
    request: Request,
    claims: dict = Depends(get_claims),
) -> JSONResponse:
    settings = get_settings()
    token = get_token(request)
    payload = {
        "identity": {
            "user_id": claims["sub"],
            "role": claims["role"],
            "district": claims.get("district"),
            "language": claims.get("language"),
        },
        "input": {"mode": "text", "text": body.text, "language_hint": body.language},
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Request-Id": request.state.request_id,
    }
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
    await record_safety(answer, token)
    return JSONResponse(answer)
