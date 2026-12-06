"""Internal JWT check. The orchestrator forwards the caller's token."""

from __future__ import annotations

import jwt
from fastapi import Header, HTTPException

from .config import get_settings


def get_claims(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="unauthenticated")
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="unauthenticated") from exc
    if not claims.get("sub"):
        raise HTTPException(status_code=401, detail="unauthenticated")
    return {**claims, "token": token}
