"""Own escalation tickets (P33): GET /me/tickets.

The gateway forwards the caller's JWT to data-service, where row-level security
returns only the caller's own tickets (or, for staff, what their role may see).
"""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from .config import get_settings
from .deps import get_claims, get_token
from .voice import _post_speech

router = APIRouter()


@router.get("/me/tickets")
async def my_tickets(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    headers = {"Authorization": f"Bearer {get_token(request)}"}
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            upstream = await client.get(f"{get_settings().data_service_url}/me/tickets", headers=headers)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="upstream_error") from exc
    if upstream.status_code >= 400:
        raise HTTPException(status_code=502, detail="upstream_error")
    return JSONResponse(upstream.json())


@router.get("/me/tickets/{ref}/audio")
async def my_ticket_reply_audio(ref: str, request: Request, claims: dict = Depends(get_claims)) -> Response:
    """The expert's latest reply, spoken in the ticket's language (P41 play button)."""

    token = get_token(request)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            upstream = await client.get(
                f"{get_settings().data_service_url}/me/tickets", headers={"Authorization": f"Bearer {token}"}
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="upstream_error") from exc
    if upstream.status_code >= 400:
        raise HTTPException(status_code=502, detail="upstream_error")

    # Only the caller's own tickets come back (RLS), so another farmer's ref is a 404.
    ticket = next((t for t in upstream.json().get("tickets", []) if t["ticket_id"] == ref), None)
    replies = [m for m in (ticket or {}).get("messages", []) if m.get("author_role") == "expert"]
    if not replies:
        raise HTTPException(status_code=404, detail="not_found")
    reply = replies[-1]
    try:
        spoken = await _post_speech(
            "/tts", token, request.state.request_id,
            json={"text": reply["text"], "language": reply.get("language") or ticket.get("language") or "hi"},
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="speech_unavailable") from exc
    if spoken.status_code != 200 or not spoken.content:
        raise HTTPException(status_code=503, detail="speech_unavailable")
    return Response(content=spoken.content, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=600"})
