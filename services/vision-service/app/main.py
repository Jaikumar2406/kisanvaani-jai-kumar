"""KisanVaani vision-service (internal). POST /quality checks a crop photo.

The photo is checked in memory and never stored. Gemini analysis (P40,
POST /analyze) is optional in the plan and not built yet.
"""

from __future__ import annotations

import jwt
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from pydantic_settings import BaseSettings, SettingsConfigDict

from .quality import assess


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    jwt_secret: str = "change_me_jwt_secret"
    max_image_bytes: int = 8 * 1024 * 1024


settings = Settings()
app = FastAPI(title="KisanVaani Vision Service", version="0.1.0")


def get_claims(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="unauthenticated")
    try:
        return jwt.decode(authorization.split(" ", 1)[1].strip(), settings.jwt_secret, algorithms=["HS256"])
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=401, detail="unauthenticated") from exc


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/quality")
async def quality(image: UploadFile = File(...), claims: dict = Depends(get_claims)) -> dict:
    data = await image.read()
    if len(data) > settings.max_image_bytes:
        raise HTTPException(status_code=413, detail="payload_too_large")
    return assess(data)
