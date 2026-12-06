"""KisanVaani vision-service (internal).

POST /quality checks whether a crop photo can be judged (P39). POST /diagnose
asks Gemini which crop and which known pest or disease the photo shows, from a
closed list (P40). Photos are handled in memory and never stored.
"""

from __future__ import annotations

import httpx
import jwt
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from pydantic_settings import BaseSettings, SettingsConfigDict

from .diagnose import diagnose as gemini_diagnose
from .quality import assess


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    jwt_secret: str = "change_me_jwt_secret"
    max_image_bytes: int = 8 * 1024 * 1024
    gemini_api_key: str = ""
    # 2.5 Flash named the right disease on the public rust and blast photos; Flash-Lite did not.
    vision_model: str = "gemini-2.5-flash"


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


@app.post("/diagnose")
async def diagnose(
    image: UploadFile = File(...),
    crop_hint: str | None = Form(default=None),
    claims: dict = Depends(get_claims),
) -> dict:
    data = await image.read()
    if len(data) > settings.max_image_bytes:
        raise HTTPException(status_code=413, detail="payload_too_large")
    try:
        return gemini_diagnose(data, settings.gemini_api_key, settings.vision_model, crop_hint)
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        # The orchestrator treats this like no diagnosis: the farmer's words decide.
        return {"status": "error", "reason": type(exc).__name__}
