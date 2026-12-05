"""Identity comes only from a verified JWT, never from a request body or LLM."""

from __future__ import annotations

import jwt
from fastapi import Header, HTTPException

from common.models import Identity

from .config import get_settings


def get_identity(authorization: str | None = Header(default=None)) -> Identity:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="unauthenticated")
    token = authorization.split(" ", 1)[1].strip()
    try:
        claims = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
        return Identity(
            user_id=str(claims["sub"]),
            role=claims["role"],
            district=claims.get("district"),
            language=claims.get("language"),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="unauthenticated") from exc
