"""Market agent: latest price, history or MSP. Every number comes from a tool."""

from __future__ import annotations

from ..language import has_any
from .base import AgentContext, add_tool, result_from_tool
from .schemas import A2ARequest, AgentResult

HISTORY_WORDS = [
    "history", "trend", "last month", "last week", "4 week", "four week", "rising",
    "falling", "पिछले", "ट्रेंड", "महीने", "हफ्ते",
]
MSP_WORDS = [
    "msp", "procurement", "cooperative", "support price", "समर्थन मूल्य", "खरीद",
    "एमएसपी", "ఎంఎస్పి", "ఎమ్ఎస్పి", "எம்எஸ்பி",
]
SELL_OR_STORE_WORDS = ["sell", "bech", "vech", "बेच", "विकू", "विकाय", "అమ్మ", "விற்க"]
FUTURE_WORDS = [
    "will", "next month", "definitely", "guarantee", "pakka", "agle mahine", "badhega", "girega",
    "पक्का", "बढ़ेगा", "गिरेगा",
    "अगले", "नक्की", "वाढेल",
]

NO_GUARANTEE = "no one can guarantee a future price; this is only the recent trend"


def _price_with_history(ctx: AgentContext, crop: str, district: str, requests) -> AgentResult:
    """Latest price plus the 30-day series of the same mandi.

    A district can hold several mandis (Nashik: Lasalgaon and Pimpalgaon), so the
    latest record picks the mandi and the history is read for that mandi only.
    """

    latest = ctx.tool("get_latest_price", {"commodity": crop, "district": district})
    mandi = next((fact.value for fact in latest.facts if fact.key == "mandi"), None)
    history = ctx.tool(
        "get_price_history",
        {"commodity": crop, "district": mandi or district, "days": 30},
    )

    facts: list = []
    sources: list = []
    caveats: list[str] = []
    for tool_result in (latest, history):
        if tool_result.status == "ok":
            add_tool(facts, sources, tool_result)
        caveats.extend(tool_result.caveats)

    if not facts:
        return AgentResult(
            agent="market",
            status="cannot_answer",
            caveats=caveats,
            confidence=0.3,
            requests=requests,
        )
    return AgentResult(
        agent="market",
        status="ok",
        facts=facts,
        sources=sources,
        caveats=list(dict.fromkeys(caveats)),
        confidence=0.8 if caveats else 1.0,
        requests=requests,
    )


def run(ctx: AgentContext) -> AgentResult:
    text = ctx.text or ""
    crop = ctx.crop
    district = ctx.district
    sell_or_store = has_any(text, SELL_OR_STORE_WORDS)

    requests: list[A2ARequest] = []
    if crop and sell_or_store:
        requests.append(
            A2ARequest(to="supply_chain", ask="cold_storage", args={"crop": crop, "district": district})
        )
        if ctx.role == "farmer":
            requests.append(A2ARequest(to="finance", ask="loan_due", args={}))

    if has_any(text, MSP_WORDS):
        if not crop:
            return AgentResult(agent="market", status="needs_info", missing=["crop"], confidence=0.5)
        args = {"commodity": crop}
        if ctx.slots.get("season"):
            args["season"] = ctx.slots["season"]
        return result_from_tool("market", ctx.tool("get_msp", args), requests=requests)

    missing = [name for name, value in (("crop", crop), ("district", district)) if not value]
    if missing:
        return AgentResult(agent="market", status="needs_info", missing=missing, confidence=0.5)

    future = has_any(text, FUTURE_WORDS)
    if sell_or_store or future or has_any(text, HISTORY_WORDS):
        result = _price_with_history(ctx, crop, district, requests)
        if future or sell_or_store:
            result.caveats.append(NO_GUARANTEE)
        return result

    tool_result = ctx.tool(
        "get_latest_price",
        {"commodity": crop, "district": district},
    )
    return result_from_tool("market", tool_result, requests=requests)
