"""KisanVaani data-service.

M2a scope: health plus typed market/order tools over PostgreSQL with RLS.
Every tool request carries a user JWT; identity is never taken from the body.
"""

from __future__ import annotations

import asyncio

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from common.models import Identity, ToolResult

from .config import get_settings
from .db import connect, with_identity
from .deps import get_identity
from .tools.registry import TOOL_NAMES, run_tool

app = FastAPI(title="KisanVaani Data Service", version="0.2.0")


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
