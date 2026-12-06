"""S12 no knowledge, S13 low confidence, and agents that hand over to a person.

Ticket domains follow staff.csv expert domains: crop_health, inputs, finance,
schemes, supply_chain, market.
"""

from __future__ import annotations

AGENT_DOMAIN = {
    "crop_health": "crop_health",
    "inputs_spraying": "inputs",
    "weather": "inputs",
    "market": "market",
    "supply_chain": "supply_chain",
    "finance": "finance",
    "schemes": "schemes",
}
INTENT_DOMAIN = {
    "crop_health": "crop_health", "inputs": "inputs", "weather": "inputs", "market": "market",
    "supply": "supply_chain", "order": "supply_chain", "finance": "finance", "schemes": "schemes",
}


def domain_for(agent: str | None, intents: list[str]) -> str:
    if agent in AGENT_DOMAIN:
        return AGENT_DOMAIN[agent]
    for intent in intents:
        if intent in INTENT_DOMAIN:
            return INTENT_DOMAIN[intent]
    return "crop_health"


def first_escalation(results: list[dict]) -> dict | None:
    return next((result for result in results if result.get("status") == "escalate"), None)


def has_no_knowledge(results: list[dict]) -> bool:
    return any("no_knowledge" in (result.get("caveats") or []) for result in results)


def caveat_with(result: dict, words: tuple[str, ...]) -> str | None:
    for caveat in result.get("caveats") or []:
        if any(word in caveat.lower() for word in words):
            return caveat
    return None
