"""Market agent: latest price with source. Numbers come only from the tool."""

from __future__ import annotations

from ..state import AgentResult


def run_market(tool_client, identity: dict, slots: dict) -> AgentResult:
    commodity = slots.get("commodity")
    district = slots.get("district")
    missing = [name for name, value in (("commodity", commodity), ("district", district)) if not value]
    if missing:
        return AgentResult(agent="market", status="needs_info", missing=missing, confidence=0.5)

    result = tool_client.call("get_latest_price", {"commodity": commodity, "district": district})
    if result.status != "ok":
        return AgentResult(
            agent="market",
            status="cannot_answer",
            facts=result.facts,
            sources=result.sources,
            caveats=result.caveats,
            confidence=0.3,
        )
    confidence = 0.8 if result.caveats else 1.0
    return AgentResult(
        agent="market",
        status="ok",
        facts=result.facts,
        sources=result.sources,
        caveats=result.caveats,
        confidence=confidence,
    )
