"""Photo question (P39): POST /ask/photo with an image and optional words.

The image goes to the orchestrator in memory (base64), which has it checked by
the vision-service and then drops it; nothing is stored.
"""

from __future__ import annotations

import base64

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from .config import get_settings
from .deps import get_claims, get_token
from .events import answer_fields, record_safety

router = APIRouter()

MAX_IMAGE_BYTES = 8 * 1024 * 1024
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


@router.post("/ask/photo")
async def ask_photo(
    request: Request,
    image: UploadFile = File(...),
    text: str | None = Form(default=None),
    language: str | None = Form(default=None),
    claims: dict = Depends(get_claims),
) -> JSONResponse:
    if (image.content_type or "").lower() not in IMAGE_TYPES:
        raise HTTPException(status_code=415, detail="unsupported_media")
    data = await image.read()
    if not data:
        raise HTTPException(status_code=422, detail="empty_image")
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="payload_too_large")

    words = (text or "").strip()
    payload = {
        "identity": {
            "user_id": claims["sub"],
            "role": claims["role"],
            "district": claims.get("district"),
            "language": claims.get("language"),
        },
        "input": {
            "mode": "photo",
            "text": words,
            "image_b64": base64.b64encode(data).decode("ascii"),
            # Words carry their own language; a photo alone is answered in the picked language.
            "language_hint": None if words else language,
        },
    }
    headers = {"Authorization": f"Bearer {get_token(request)}", "X-Request-Id": request.state.request_id}
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            upstream = await client.post(f"{get_settings().orchestrator_url}/run", json=payload, headers=headers)
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="upstream_timeout") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="upstream_error") from exc
    if upstream.status_code >= 400:
        raise HTTPException(status_code=502, detail="upstream_error")
    answer = upstream.json()
    await record_safety(answer, get_token(request))
    request.state.log_fields = answer_fields(answer)
    return JSONResponse(answer)
