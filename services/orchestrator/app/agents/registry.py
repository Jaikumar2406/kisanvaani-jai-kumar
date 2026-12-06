"""Agent registry: one name, one runner, one allowed tool list."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from . import crop_health, finance, inputs, knowledge, market, schemes, supply, weather
from .base import AgentContext
from .schemas import AgentResult


@dataclass(frozen=True)
class AgentSpec:
    name: str
    run: Callable[[AgentContext], AgentResult]
    tools: tuple[str, ...]


REGISTRY: dict[str, AgentSpec] = {
    "weather": AgentSpec("weather", weather.run, ("get_weather",)),
    "market": AgentSpec(
        "market",
        market.run,
        ("get_latest_price", "get_price_history", "get_msp"),
    ),
    "crop_health": AgentSpec(
        "crop_health",
        crop_health.run,
        ("glossary_lookup", "rag:/search"),
    ),
    "inputs_spraying": AgentSpec(
        "inputs_spraying",
        inputs.run,
        ("get_chemical", "get_dose_limit", "glossary_lookup", "get_weather"),
    ),
    "supply_chain": AgentSpec(
        "supply_chain",
        supply.run,
        (
            "get_depot",
            "get_depot_stock",
            "get_cold_storage",
            "get_my_orders",
            "get_my_bookings",
        ),
    ),
    "finance": AgentSpec(
        "finance",
        finance.run,
        ("get_my_loans", "get_my_ledger", "get_my_claims", "get_my_subsidies", "get_farmer_loans", "rag:/search"),
    ),
    "schemes": AgentSpec(
        "schemes",
        schemes.run,
        ("get_schemes", "get_my_subsidies", "rag:/search"),
    ),
    "knowledge": AgentSpec("knowledge", knowledge.run, ("rag:/search",)),
}

AGENT_NAMES = tuple(REGISTRY)


def get_agent(name: str) -> AgentSpec:
    try:
        return REGISTRY[name]
    except KeyError as exc:
        raise KeyError(f"unknown agent: {name}") from exc


def run_agent(name: str, ctx: AgentContext) -> AgentResult:
    return get_agent(name).run(ctx)
