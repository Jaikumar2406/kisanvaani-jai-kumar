"""Intent to ordered agent plan (AGENT_DESIGN section 3)."""

from __future__ import annotations

PLAN_BY_INTENT = {
    "weather": ["weather"],
    "market": ["market"],
    "crop_health": ["crop_health"],
    "inputs": ["inputs_spraying"],
    "supply": ["supply_chain"],
    "order": ["supply_chain"],
    "finance": ["finance"],
    "schemes": ["schemes"],
    "knowledge": ["knowledge"],
    "off_topic": [],
    "unsafe": [],
}

# Old names kept so M3 callers and tests keep working.
ALIASES = {
    "supply_chain": "supply",
    "inputs_spraying": "inputs",
}


def plan_agents(intents: list[str]) -> list[str]:
    plan: list[str] = []
    for intent in intents:
        intent = ALIASES.get(intent, intent)
        for agent in PLAN_BY_INTENT.get(intent, []):
            if agent not in plan:
                plan.append(agent)
    return plan
