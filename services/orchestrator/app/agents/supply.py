"""Supply agent: depots, stock, cold storage and the caller's own orders."""

from __future__ import annotations

from common.models import Source

from ..language import has_any
from .base import AgentContext, result_from_tool
from .schemas import AgentResult

COLD_STORAGE_WORDS = [
    "cold storage", "cold store", "storage", "store", "warehouse", "godown", "शीतगृह",
    "गोदाम", "भंडारण", "ठेव", "கிடங்கு", "சேமிப்பு", "నిల్వ",
]
BOOKING_WORDS = ["book", "booking", "reserve", "बुक", "आरक्षित", "బుకింగ్", "முன்பதிவு"]
ORDER_WORDS = [
    "order", "orders", "delivery", "deliver", "arrive", "dispatched", "ऑर्डर", "आर्डर",
    "कब आएगा", "आया", "आली", "कुठपर्यंत", "ఆర్డర్", "వచ్చ", "வரும்", "ஆர்டர்",
]
DEPOT_WORDS = ["depot", "डिपो", "డిపో", "கிடங்கு"]
STOCK_WORDS = ["stock", "available", "स्टॉक", "उपलब्ध", "ఉన్నాయి", "இருப்பு"]

BOOKING_CAVEAT = "the assistant cannot confirm a booking; your field officer can book it for you"
# Booking rules (minimum, advance, who books) come from this policy.
BOOKING_POLICY = Source(type="doc", name="Cold Storage Booking Policy", file="cold_storage_booking_policy.md")


def _with_booking_caveat(result: AgentResult, text: str) -> AgentResult:
    if has_any(text, BOOKING_WORDS) and BOOKING_CAVEAT not in result.caveats:
        result.caveats.append(BOOKING_CAVEAT)
    return result


def _farmer_only(what: str) -> AgentResult:
    return AgentResult(
        agent="supply_chain",
        status="cannot_answer",
        caveats=[f"own-{what} view is available to farmers in this build"],
        confidence=0.3,
    )


def run(ctx: AgentContext) -> AgentResult:
    text = ctx.text or ""
    district = ctx.district
    crop = ctx.crop
    item = ctx.slots.get("item")

    # Cold storage: asked directly, or by the market agent for sell-or-store.
    if ctx.ask == "cold_storage" or has_any(text, COLD_STORAGE_WORDS):
        if not district:
            return AgentResult(agent="supply_chain", status="needs_info", missing=["district"], confidence=0.5)
        args = {"district": district}
        if crop:
            args["crop"] = crop
        result = result_from_tool("supply_chain", ctx.tool("get_cold_storage", args))
        if result.status == "ok":
            result.sources.append(BOOKING_POLICY)
        return _with_booking_caveat(result, text)

    # "Has my DAP order come?" is an order question; "when will DAP reach the depot?" is stock.
    if (has_any(text, ORDER_WORDS) or ctx.slots.get("status")) and not has_any(text, DEPOT_WORDS):
        if ctx.role != "farmer":
            return _farmer_only("order")
        args: dict = {}
        if ctx.slots.get("status"):
            args["status"] = ctx.slots["status"]
        return result_from_tool("supply_chain", ctx.tool("get_my_orders", args))

    if has_any(text, STOCK_WORDS + DEPOT_WORDS) or item:
        if item:
            args = {"item": item}
            if district:
                args["district"] = district
            return result_from_tool("supply_chain", ctx.tool("get_depot_stock", args))
        if district:
            return result_from_tool("supply_chain", ctx.tool("get_depot", {"district": district}))

    if has_any(text, BOOKING_WORDS):
        if ctx.role != "farmer":
            return _farmer_only("booking")
        return _with_booking_caveat(
            result_from_tool("supply_chain", ctx.tool("get_my_bookings", {})),
            text,
        )

    if district:
        return result_from_tool("supply_chain", ctx.tool("get_depot", {"district": district}))
    return AgentResult(agent="supply_chain", status="needs_info", missing=["district"], confidence=0.5)
