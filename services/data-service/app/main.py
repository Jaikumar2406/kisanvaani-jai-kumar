"""KisanVaani data-service.

M2a scope: health plus typed market/order tools over PostgreSQL with RLS.
Every tool request carries a user JWT; identity is never taken from the body.
"""

from __future__ import annotations

import asyncio

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from common.logs import setup as setup_logs
from common.models import Identity, ToolResult

from .config import get_settings
from .db import connect, with_identity
from .deps import get_identity
from .feeds import FeedConnector
from . import views
from .tools import tickets
from .tools.registry import TOOL_NAMES, TOOL_ROLES, run_tool

app = FastAPI(title="KisanVaani Data Service", version="0.2.0")
setup_logs("data-service")

_connector: FeedConnector | None = None


def _feed_connector() -> FeedConnector:
    global _connector
    if _connector is None:
        settings = get_settings()
        _connector = FeedConnector(
            settings.feeds_dir,
            fixed_now=settings.fixed_now,
            redis_url=settings.redis_url,
            price_stale_days=settings.price_stale_days,
        )
    return _connector


class ToolRequest(BaseModel):
    args: dict = Field(default_factory=dict)


def _postgres_ok() -> bool:
    try:
        with psycopg.connect(get_settings().dsn, connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001
        return False


@app.get("/health")
async def health() -> JSONResponse:
    ok = await asyncio.to_thread(_postgres_ok)
    payload = {"status": "ok" if ok else "degraded", "postgres": "ok" if ok else "down"}
    return JSONResponse(payload, status_code=200 if ok else 503)


@app.get("/tools")
async def list_tools() -> dict:
    return {"tools": TOOL_NAMES}


# Reference feeds (P07). The gateway forwards the caller's JWT, so a logged-in
# role always has a token even though the data itself is public.
@app.get("/feeds/weather/{district}")
@app.get("/weather/{district}")
def feed_weather(district: str, identity: Identity = Depends(get_identity)) -> dict:
    payload = _feed_connector().weather(district)
    if payload is None:
        raise HTTPException(status_code=404, detail="not_found")
    return payload


@app.get("/feeds/prices/latest")
@app.get("/prices/latest")
def feed_prices_latest(
    commodity: str | None = None,
    district: str | None = None,
    identity: Identity = Depends(get_identity),
) -> dict:
    payload = _feed_connector().prices_latest(commodity=commodity, district=district)
    if payload is None:
        raise HTTPException(status_code=404, detail="not_found")
    return payload


@app.post("/tools/{tool}", response_model=ToolResult)
def call_tool(
    tool: str,
    body: ToolRequest,
    identity: Identity = Depends(get_identity),
) -> ToolResult:
    if tool not in TOOL_NAMES:
        raise HTTPException(status_code=404, detail="unknown tool")
    if tool.startswith("get_my_") and identity.role != "farmer":
        raise HTTPException(status_code=403, detail="forbidden_role")
    if tool in TOOL_ROLES and identity.role not in TOOL_ROLES[tool]:
        raise HTTPException(status_code=403, detail="forbidden_role")

    settings = get_settings()
    conn = connect(settings)
    try:
        with with_identity(
            conn,
            role=identity.role,
            user_id=identity.user_id,
            district=identity.district,
        ):
            return run_tool(tool, conn, identity, body.args, settings)
    finally:
        conn.close()


def _run_as(identity: Identity, work):
    settings = get_settings()
    conn = connect(settings)
    try:
        # An expert's domains come from app.staff, never from the token or the request.
        domains = views.staff_domains(conn, identity.user_id) if identity.role == "expert" else None
        with with_identity(
            conn, role=identity.role, user_id=identity.user_id, district=identity.district, domains=domains
        ):
            return work(conn)
    finally:
        conn.close()


def _require(identity: Identity, role: str) -> None:
    if identity.role != role:
        raise HTTPException(status_code=403, detail="forbidden_role")


def _found(value):
    # Missing or not yours look the same (API_SPECIFICATION section 9).
    if value is None:
        raise HTTPException(status_code=404, detail="not_found")
    return value


# Safety reference (M7): the cleaned chemical, alias and dose tables for the
# safety-service. Public reference data, but still behind a valid JWT.
@app.get("/reference/safety")
def safety_reference(identity: Identity = Depends(get_identity)) -> dict:
    def work(conn):
        chemicals = conn.execute("SELECT chemical, type, status FROM ref.chemicals ORDER BY chemical").fetchall()
        aliases = conn.execute("SELECT alias_norm, chemical FROM ref.chemical_aliases ORDER BY alias_norm").fetchall()
        doses = conn.execute(
            "SELECT chemical, crop, target, max_dose_per_acre, dose_unit, water_litres_per_acre, "
            "pre_harvest_interval_days, max_sprays_per_season, do_not_spray_if_rain_within_hours "
            "FROM ref.dose_limits ORDER BY chemical, crop, target"
        ).fetchall()
        return {
            "chemicals": [{"chemical": c, "type": t, "status": s} for c, t, s in chemicals],
            "aliases": [{"alias": a, "chemical": c} for a, c in aliases],
            "dose_limits": [
                {
                    "chemical": row[0], "crop": row[1], "target": row[2],
                    "max_dose_per_acre": float(row[3]), "dose_unit": row[4],
                    "water_litres_per_acre": float(row[5]) if row[5] is not None else None,
                    "pre_harvest_interval_days": row[6], "max_sprays_per_season": row[7],
                    "do_not_spray_if_rain_within_hours": row[8],
                }
                for row in doses
            ],
        }

    return _run_as(identity, work)


# Own escalation tickets with expert replies (GET /me/tickets at the gateway).
@app.get("/me/tickets")
def my_tickets(identity: Identity = Depends(get_identity)) -> dict:
    return {"tickets": _run_as(identity, tickets.list_my_tickets)}


# --- M9: own records, expert queue, officer district (P41, P42) -------------

class ReplyBody(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: str | None = Field(default=None, pattern=r"^(en|hi|mr|te|ta)$")


@app.get("/me/profile")
def my_profile(identity: Identity = Depends(get_identity)) -> dict:
    if identity.role != "farmer":
        return {"role": identity.role, "user_id": identity.user_id, "district": identity.district}
    return _found(_run_as(identity, lambda conn: views.profile(conn, identity.user_id)))


@app.get("/me/records")
def my_records(identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "farmer")
    return {"records": _run_as(identity, lambda conn: views.all_records(conn, identity.user_id))}


@app.get("/expert/tickets")
def expert_tickets(status: str | None = None, identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "expert")
    if status and status not in ("open", "answered"):
        raise HTTPException(status_code=400, detail="bad_request")
    return {"tickets": _run_as(identity, lambda conn: views.expert_queue(conn, status))}


@app.get("/expert/tickets/{ref}")
def expert_ticket(ref: str, identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "expert")
    return _found(_run_as(identity, lambda conn: views.audited(
        conn, identity, "expert.view_ticket", ref, views.expert_ticket(conn, ref))))


@app.get("/expert/tickets/{ref}/records")
def expert_ticket_records(ref: str, identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "expert")
    return _found(_run_as(identity, lambda conn: _audit_records(conn, identity, ref)))


@app.post("/expert/tickets/{ref}/reply")
def expert_reply(ref: str, body: ReplyBody, identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "expert")
    return _found(_run_as(identity, lambda conn: views.audited(
        conn, identity, "expert.reply", ref, views.reply(conn, ref, identity.user_id, body.text, body.language))))


@app.post("/expert/tickets/{ref}/resolve")
def expert_resolve(ref: str, identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "expert")
    return _found(_run_as(identity, lambda conn: views.audited(
        conn, identity, "expert.resolve", ref, views.resolve(conn, ref))))


@app.get("/expert/activity")
def expert_activity(identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "expert")
    return {"activity": _run_as(identity, views.my_expert_activity)}


@app.get("/officer/farmers")
def officer_farmers(identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "field_officer")
    return {"farmers": _run_as(identity, views.officer_farmers)}


@app.get("/officer/farmers/{farmer_id}")
def officer_farmer(farmer_id: str, identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "field_officer")
    return _found(_run_as(identity, lambda conn: views.audited(
        conn, identity, "officer.view_farmer_records", farmer_id, views.officer_farmer(conn, farmer_id))))


@app.get("/officer/tickets")
def officer_tickets(identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "field_officer")
    return {"tickets": _run_as(identity, views.officer_tickets)}


# --- P43: admin dashboard and safety events -----------------------------------

class SafetyEventBody(BaseModel):
    # Codes only: the question text never reaches this table.
    stage: str = Field(pattern=r"^(input|output)$")
    rule_id: str | None = Field(default=None, pattern=r"^S\d{2}$")
    verdict: str = Field(pattern="^(" + "|".join(views.EVENT_VERDICTS) + ")$")
    outcome: str | None = Field(default=None, pattern=r"^[a-z_]{1,32}$")
    language: str | None = Field(default=None, pattern=r"^(en|hi|mr|te|ta|hi-en)$")


def _audit_records(conn, identity: Identity, ref: str):
    # The farmer's id is part of the entry: the audit says whose records were opened.
    result = views.ticket_farmer_records(conn, ref)
    farmer = ((result or {}).get("farmer") or {}).get("farmer_id", "")
    return views.audited(conn, identity, "expert.view_farmer_records", f"{ref} {farmer}".strip(), result)


@app.post("/audit/login", status_code=204, response_class=Response)
def audit_login(identity: Identity = Depends(get_identity)) -> Response:
    _run_as(identity, lambda conn: views.audited(conn, identity, "auth.login", identity.user_id, True))
    return Response(status_code=204)


@app.post("/events/safety", status_code=204, response_class=Response)
def safety_event(body: SafetyEventBody, identity: Identity = Depends(get_identity)) -> Response:
    _run_as(identity, lambda conn: views.record_safety_event(
        conn, body.stage, body.rule_id, body.verdict, body.outcome, body.language))
    return Response(status_code=204)


class NameBody(BaseModel):
    name: str = Field(min_length=1, max_length=40)


@app.get("/me/name")
def get_my_name(identity: Identity = Depends(get_identity)) -> dict:
    return {"display_name": _run_as(identity, lambda conn: views.my_name(conn, identity.user_id))}


@app.put("/me/name")
def put_my_name(body: NameBody, identity: Identity = Depends(get_identity)) -> dict:
    name = " ".join(body.name.split())
    if not name:
        raise HTTPException(status_code=400, detail="bad_request")
    return {"display_name": _run_as(identity, lambda conn: views.set_my_name(conn, identity.user_id, name))}


@app.get("/reference/schemes")
def reference_schemes(identity: Identity = Depends(get_identity)) -> dict:
    return {"schemes": _run_as(identity, views.schemes)}


@app.get("/admin/overview")
def admin_overview(identity: Identity = Depends(get_identity)) -> dict:
    _require(identity, "admin")
    return _run_as(identity, views.admin_overview)
