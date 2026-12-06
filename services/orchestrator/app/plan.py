"""Intent -> agent planning (AGENT_DESIGN section 3)."""

from __future__ import annotations

PLAN_BY_INTENT = {
    "market": ["market"],
    "supply_chain": ["supply_chain"],
    "knowledge": ["knowledge"],
}


def plan_agents(intents: list[str]) -> list[str]:
    plan: list[str] = []
    for intent in intents:
        for agent in PLAN_BY_INTENT.get(intent, []):
            if agent not in plan:
                plan.append(agent)
    return plan
