"""Supply agent: the caller's own orders (RLS enforced by data-service)."""

from __future__ import annotations

from ..state import AgentResult


def run_supply(tool_client, identity: dict, slots: dict) -> AgentResult:
    if identity.get("role") != "farmer":
        return AgentResult(
            agent="supply_chain",
            status="cannot_answer",
            caveats=["own-order view is available to farmers in this build"],
            confidence=0.3,
        )

    args: dict = {}
    if slots.get("status"):
        args["status"] = slots["status"]

    result = tool_client.call("get_my_orders", args)
    if result.status != "ok":
        return AgentResult(
            agent="supply_chain",
            status="cannot_answer",
            facts=result.facts,
            sources=result.sources,
            caveats=result.caveats,
            confidence=0.3,
        )
    return AgentResult(
        agent="supply_chain",
        status="ok",
        facts=result.facts,
        sources=result.sources,
        caveats=result.caveats,
        confidence=1.0,
    )
