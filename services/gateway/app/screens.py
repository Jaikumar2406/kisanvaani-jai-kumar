"""Records, expert and officer screens (M9, P41-P42): thin, role-guarded proxies.

The gateway checks the role first (403 otherwise), then forwards the caller's
JWT to data-service, where row-level security decides which rows come back.
"""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import get_settings
from .deps import get_claims, get_token

router = APIRouter()


def _role(claims: dict, role: str) -> None:
    if claims.get("role") != role:
        raise HTTPException(status_code=403, detail="forbidden_role")


async def _forward(request: Request, method: str, path: str, **kwargs) -> JSONResponse:
    headers = {"Authorization": f"Bearer {get_token(request)}", "X-Request-Id": request.state.request_id}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            upstream = await client.request(method, f"{get_settings().data_service_url}{path}", headers=headers, **kwargs)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="upstream_error") from exc
    if upstream.status_code in (400, 403, 404):
        raise HTTPException(status_code=upstream.status_code, detail=upstream.json().get("detail", "error"))
    if upstream.status_code >= 400:
        raise HTTPException(status_code=502, detail="upstream_error")
    return JSONResponse(upstream.json())


class ReplyBody(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: str | None = None


# --- own records (any role sees only their own) ------------------------------

@router.get("/me/profile")
async def my_profile(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    return await _forward(request, "GET", "/me/profile")


class NameBody(BaseModel):
    name: str = Field(min_length=1, max_length=40)


@router.get("/me/name")
async def my_name(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    return await _forward(request, "GET", "/me/name")


@router.put("/me/name")
async def set_my_name(body: NameBody, request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    return await _forward(request, "PUT", "/me/name", json=body.model_dump())


@router.get("/me/records")
async def my_records(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "farmer")
    return await _forward(request, "GET", "/me/records")


# --- expert ------------------------------------------------------------------

@router.get("/expert/tickets")
async def expert_tickets(request: Request, status: str | None = None, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "expert")
    return await _forward(request, "GET", "/expert/tickets", params={"status": status} if status else None)


@router.get("/expert/tickets/{ref}")
async def expert_ticket(ref: str, request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "expert")
    return await _forward(request, "GET", f"/expert/tickets/{ref}")


@router.get("/expert/tickets/{ref}/records")
async def expert_ticket_records(ref: str, request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "expert")
    return await _forward(request, "GET", f"/expert/tickets/{ref}/records")


@router.post("/expert/tickets/{ref}/reply")
async def expert_reply(ref: str, body: ReplyBody, request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "expert")
    return await _forward(request, "POST", f"/expert/tickets/{ref}/reply", json=body.model_dump())


@router.post("/expert/tickets/{ref}/resolve")
async def expert_resolve(ref: str, request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "expert")
    return await _forward(request, "POST", f"/expert/tickets/{ref}/resolve")


@router.get("/expert/activity")
async def expert_activity(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "expert")
    return await _forward(request, "GET", "/expert/activity")


class SearchBody(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    domain: str | None = None


@router.post("/kb/search")
async def kb_search(body: SearchBody, request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    """Knowledge-base search for experts and field officers (current documents only, with sources)."""

    if claims.get("role") not in ("expert", "field_officer"):
        raise HTTPException(status_code=403, detail="forbidden_role")
    headers = {"Authorization": f"Bearer {get_token(request)}", "X-Request-Id": request.state.request_id}
    payload = {"query": body.query, "k": 6, "include_superseded": False}
    if body.domain:
        payload["domain"] = body.domain
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            upstream = await client.post(f"{get_settings().rag_service_url}/search", json=payload, headers=headers)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="upstream_error") from exc
    if upstream.status_code >= 400:
        raise HTTPException(status_code=502, detail="upstream_error")
    return JSONResponse(upstream.json())


# --- field officer -----------------------------------------------------------

@router.get("/officer/farmers")
async def officer_farmers(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "field_officer")
    return await _forward(request, "GET", "/officer/farmers")


@router.get("/officer/farmers/{farmer_id}")
async def officer_farmer(farmer_id: str, request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "field_officer")
    return await _forward(request, "GET", f"/officer/farmers/{farmer_id}")


@router.get("/officer/tickets")
async def officer_tickets(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "field_officer")
    return await _forward(request, "GET", "/officer/tickets")


# --- farmer dashboard: weather and prices (public feeds, behind login) --------

@router.get("/me/weather")
async def my_weather(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    # The caller's own district from the verified token, never from the request.
    district = claims.get("district")
    if not district:
        raise HTTPException(status_code=404, detail="not_found")
    return await _forward(request, "GET", f"/weather/{district}")


@router.get("/me/prices")
async def my_prices(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    return await _forward(request, "GET", "/prices/latest")


@router.get("/schemes")
async def schemes(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    # Public reference data: the scheme list and each scheme's current circular.
    return await _forward(request, "GET", "/reference/schemes")


# --- admin (P43): system tables only, no farmer records -----------------------

@router.get("/admin/overview")
async def admin_overview(request: Request, claims: dict = Depends(get_claims)) -> JSONResponse:
    _role(claims, "admin")
    return await _forward(request, "GET", "/admin/overview")
