"""Auth dependencies: pull the token from the bearer header or httpOnly cookie."""

from __future__ import annotations

import jwt
from fastapi import HTTPException, Request

from .auth import decode_token
from .config import get_settings

COOKIE_NAME = "kv_token"


def get_token(request: Request) -> str:
    header = request.headers.get("authorization")
    if header and header.lower().startswith("bearer "):
        return header.split(" ", 1)[1].strip()
    cookie = request.cookies.get(COOKIE_NAME)
    if cookie:
        return cookie
    raise HTTPException(status_code=401, detail="unauthenticated")


def get_claims(request: Request) -> dict:
    token = get_token(request)
    try:
        claims = decode_token(get_settings(), token)
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="unauthenticated") from exc
    # For the request log line: who called, never what they sent.
    request.state.user = claims.get("sub")
    request.state.role = claims.get("role")
    return claims
