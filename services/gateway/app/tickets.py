"""Own escalation tickets (P33): GET /me/tickets.

The gateway forwards the caller's JWT to data-service, where row-level security
returns only the caller's own tickets (or, for staff, what their role may see).
"""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from .config import get_settings
from .deps import get_claims, get_token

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
