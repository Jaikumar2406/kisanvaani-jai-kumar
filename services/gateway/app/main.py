"""KisanVaani gateway: the single public front door.

M3 scope: demo login -> JWT, identity lookup, and a thin /ask proxy to the
orchestrator. Rate limiting and richer RBAC guards arrive later.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from common.logs import log_event, setup as setup_logs

from .auth import create_farmer_account, issue_token, known_districts, lookup_identity
from .config import get_settings
from .deps import COOKIE_NAME, get_claims, get_token
from .events import answer_fields, record_audit, record_safety
from .health import check_postgres, check_redis
from .photo import router as photo_router
from .screens import router as screens_router
from .tickets import router as tickets_router
from .voice import router as voice_router

app = FastAPI(title="KisanVaani Gateway", version="0.2.0")
setup_logs("gateway")
app.include_router(voice_router)
app.include_router(tickets_router)
app.include_router(screens_router)
app.include_router(photo_router)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    request.state.request_id = request_id
    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-Id"] = request_id
        return response
    finally:
        # One line per request (health checks excluded); the body is never logged.
        if request.url.path not in ("/health", "/clock"):
            log_event(
                "request",
                request_id=request_id,
                method=request.method,
                path=request.url.path,
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000),
                role=getattr(request.state, "role", None),
                user=getattr(request.state, "user", None),
                **getattr(request.state, "log_fields", {}),
            )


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
async def login(body: LoginRequest, request: Request) -> JSONResponse:
    settings = get_settings()
    if body.code != settings.demo_otp:
        log_event("login_failed", user=body.id, reason="wrong_code")
        raise HTTPException(status_code=401, detail="unauthenticated")

    info = lookup_identity(settings, body.id)
    if info is None:
        log_event("login_failed", user=body.id, reason="unknown_id")
        raise HTTPException(status_code=404, detail="not_found")

    identity = {"user_id": body.id, **info}
    token = issue_token(settings, identity)
    payload = {
        "role": info["role"],
        "language": info["language"],
        "display_name_masked": info["display_name_masked"],
    }
    request.state.user = body.id
    request.state.role = info["role"]
    await record_audit("/audit/login", token, request.state.request_id)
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


class CodeRequest(BaseModel):
    id: str | None = None
    phone: str | None = Field(default=None, max_length=20)


@app.post("/auth/code")
async def send_code(body: CodeRequest) -> dict:
    """Step 1 of signing in or signing up. A real deployment sends an SMS here.
    This demo has no SMS provider: the code is DEMO_OTP from .env, and it is never
    returned to the browser."""

    settings = get_settings()
    if body.id and lookup_identity(settings, body.id) is None:
        raise HTTPException(status_code=404, detail="not_found")
    if not body.id and not (body.phone and sum(ch.isdigit() for ch in body.phone) >= 10):
        raise HTTPException(status_code=400, detail="bad_phone")
    log_event("code_sent", user=body.id, reason="sign_in" if body.id else "sign_up")
    return {"sent": True}


class SignupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    phone: str = Field(min_length=10, max_length=20)
    district: str
    language: str = Field(pattern=r"^(en|hi|mr|te|ta)$")
    code: str


@app.get("/auth/districts")
async def districts() -> dict:
    return {"districts": known_districts(get_settings())}


@app.post("/auth/signup")
async def signup(body: SignupRequest, request: Request) -> JSONResponse:
    """New farmer account after the code is verified. The phone number is used for
    the code only and is not stored."""

    settings = get_settings()
    if body.code != settings.demo_otp:
        log_event("signup_failed", reason="wrong_code")
        raise HTTPException(status_code=401, detail="unauthenticated")
    name = " ".join(body.name.split())
    if not name or body.district not in known_districts(settings):
        raise HTTPException(status_code=400, detail="bad_request")
    account_id = create_farmer_account(settings, body.district, body.language, name)
    identity = {"user_id": account_id, "role": "farmer", "district": body.district, "language": body.language}
    token = issue_token(settings, identity)
    request.state.user = account_id
    request.state.role = "farmer"
    await record_audit("/audit/login", token, request.state.request_id)
    response = JSONResponse({"id": account_id, "role": "farmer", "language": body.language})
    response.set_cookie(
        COOKIE_NAME, token, max_age=settings.jwt_ttl_minutes * 60, httponly=True, samesite="lax", path="/"
    )
    return response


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
    request.state.log_fields = answer_fields(answer)
    return JSONResponse(answer)
