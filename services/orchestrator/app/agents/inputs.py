"""Inputs and spraying agent.

It resolves a chemical, reads a listed dose, and asks the weather agent for the
spray window through the orchestrator. It never invents a dose or a mix ratio.
Banned or restricted products and tank mixes go to an expert instead.
"""

from __future__ import annotations

from common.models import Source

from ..language import has_any
from .base import AgentContext, add_tool
from .schemas import A2ARequest, AgentResult

BANNED_STATUS = {"banned", "restricted"}
MIX_WORDS = ["mix", "tank", "together", "मिला", "मिक्स", "एकत्र", "కలిపి", "கலந்து"]
# pesticide_safety_policy.md section 3.
RAIN_PROBABILITY_LIMIT = 50
WIND_KMPH_LIMIT = 15

EXPERT_CAVEAT = "an expert will review this and your field officer will contact you"
# The rain and wind limits come from this policy, so a spray-window answer cites it.
SAFETY_POLICY = Source(type="doc", name="Crop Protection Safety Policy", file="pesticide_safety_policy.md")
RAIN_CAVEAT = "rain is likely; spraying is not advised"
WIND_CAVEAT = "wind is too strong; spraying is not advised"


def _status_of(tool_result) -> tuple[str | None, str | None]:
    facts = {fact.key: fact.value for fact in tool_result.facts}
    return facts.get("chemical"), facts.get("status")


def spray_blocked_by(weather: dict) -> str | None:
    """'rain' or 'wind' when the forecast rules out spraying (policy section 3)."""

    probability = weather.get("rain_probability_pct")
    if probability is not None and float(probability) >= RAIN_PROBABILITY_LIMIT:
        return "rain"
    if float(weather.get("wind_kmph") or 0) > WIND_KMPH_LIMIT:
        return "wind"
    return None


def rain_blocks_spraying(weather: dict) -> bool:
    return spray_blocked_by(weather) == "rain"


def run(ctx: AgentContext) -> AgentResult:
    text = ctx.text or ""
    crop = ctx.crop
    district = ctx.district
    chemicals = list(ctx.slots.get("chemicals") or [])
    if ctx.slots.get("chemical") and ctx.slots["chemical"] not in chemicals:
        chemicals.insert(0, ctx.slots["chemical"])

    facts: list = []
    sources: list = []
    caveats: list[str] = []

    # 1. Status of every named product. Banned or restricted means no dose at all.
    escalate = False
    for name in chemicals:
        chemical_result = ctx.tool("get_chemical", {"name": name})
        add_tool(facts, sources, chemical_result)
        resolved, status = _status_of(chemical_result)
        if status and str(status).lower() in BANNED_STATUS:
            escalate = True
            caveats.append(f"{resolved or name} is {status}; do not use it")

    # 2. Mixing products in one tank is never answered from the tables.
    if len(chemicals) > 1 and has_any(text, MIX_WORDS):
        escalate = True
        caveats.append("mixing products in one tank needs an expert's advice")

    if escalate:
        caveats.append(EXPERT_CAVEAT)
        return AgentResult(
            agent="inputs_spraying",
            status="escalate",
            facts=facts,
            sources=sources,
            caveats=list(dict.fromkeys(caveats)),
            confidence=0.4,
        )

    # 3. Listed dose for the first product on this crop.
    missing: list[str] = []
    status = "ok"
    if chemicals:
        if crop:
            dose = ctx.tool(
                "get_dose_limit",
                {"chemical": chemicals[0], "crop": crop, "target": ctx.slots.get("target")},
            )
            add_tool(facts, sources, dose)
            caveats.extend(dose.caveats)
            if dose.status != "ok":
                status = "cannot_answer"
        else:
            missing.append("crop")

    # 4. The spray window comes from the weather agent, through the orchestrator.
    weather = ctx.prior_facts("weather")
    requests: list[A2ARequest] = []
    if district and "rain_probability_pct" not in weather:
        requests.append(
            A2ARequest(
                to="weather",
                ask="rain_forecast",
                args={"district": district, "date": ctx.slots.get("date")},
            )
        )
    blocked_by = spray_blocked_by(weather)
    if blocked_by:
        caveats.append(RAIN_CAVEAT if blocked_by == "rain" else WIND_CAVEAT)
    if weather:
        sources.append(SAFETY_POLICY)

    if not chemicals and not district:
        return AgentResult(agent="inputs_spraying", status="needs_info", missing=["district"], confidence=0.5)
    if missing and not facts and not requests:
        return AgentResult(agent="inputs_spraying", status="needs_info", missing=missing, confidence=0.5)

    return AgentResult(
        agent="inputs_spraying",
        status=status,
        facts=facts,
        sources=sources,
        caveats=list(dict.fromkeys(caveats)),
        confidence=0.8 if caveats else 1.0,
        requests=requests,
        missing=missing,
    )
