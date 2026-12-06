"""Weather agent: one district and one date, with the feed source and age."""

from __future__ import annotations

from .base import AgentContext, result_from_tool
from .schemas import AgentResult


def run(ctx: AgentContext) -> AgentResult:
    district = ctx.district
    if not district:
        return AgentResult(agent="weather", status="needs_info", missing=["district"], confidence=0.5)

    args: dict = {"district": district}
    day = ctx.slots.get("date")
    if day:
        args["date"] = day

    return result_from_tool("weather", ctx.tool("get_weather", args))
