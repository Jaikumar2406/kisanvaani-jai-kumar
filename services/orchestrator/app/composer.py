"""Template composer. Every number here comes from a Fact; the LLM is optional."""

from __future__ import annotations


def _fmt(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return str(int(number)) if number.is_integer() else f"{number:.2f}"


def _market_answer(facts: dict, language: str) -> str:
    commodity = facts.get("commodity", "")
    district = facts.get("district", "")
    modal = facts.get("modal_price")
    low = facts.get("min_price")
    high = facts.get("max_price")
    day = facts.get("date", "")

    if language == "hi":
        head = f"{commodity} ({district}) का मॉडल भाव" if commodity and district else "मॉडल भाव"
        line = f"{head} ₹{_fmt(modal)}/क्विंटल है"
        if low is not None and high is not None:
            line += f" (न्यूनतम {_fmt(low)}, अधिकतम {_fmt(high)})"
        if day:
            line += f", {day} को।"
        else:
            line += "।"
        return line

    head = f"{str(commodity).title()} in {district}" if commodity and district else str(commodity).title() or "Price"
    line = f"{head}: modal Rs {_fmt(modal)}/quintal"
    if low is not None and high is not None:
        line += f" (min {_fmt(low)}, max {_fmt(high)})"
    if day:
        line += f" on {day}."
    else:
        line += "."
    return line


def _orders_answer(facts: dict, language: str) -> str:
    count = int(facts.get("order_count", 0))
    rows: dict[str, dict] = {}
    for key, value in facts.items():
        if key.startswith("order:") and key.count(":") == 2:
            _, order_id, field = key.split(":", 2)
            rows.setdefault(order_id, {})[field] = value

    ordered = sorted(
        rows.items(),
        key=lambda item: str(item[1].get("ordered_on", "")),
        reverse=True,
    )[:3]

    if language == "hi":
        if count == 0:
            return "आपका कोई ऑर्डर नहीं मिला।"
        parts = [f"आपके {count} ऑर्डर हैं।"]
        for order_id, data in ordered:
            line = f"ऑर्डर {order_id}: {data.get('item', '')} — {data.get('status', '')}"
            if data.get("amount_rs") not in (None, ""):
                line += f", ₹{_fmt(data.get('amount_rs'))}"
            if data.get("ordered_on"):
                line += f", {data.get('ordered_on')} को ऑर्डर किया।"
            parts.append(line)
        return " ".join(parts)

    if count == 0:
        return "I could not find any orders for you."
    parts = [f"You have {count} order(s)."]
    for order_id, data in ordered:
        line = f"Order {order_id}: {data.get('item', '')} — {data.get('status', '')}"
        if data.get("amount_rs") not in (None, ""):
            line += f", Rs {_fmt(data.get('amount_rs'))}"
        if data.get("ordered_on"):
            line += f", ordered {data.get('ordered_on')}."
        parts.append(line)
    return " ".join(parts)


def _excerpt(text: str, limit: int = 650) -> str:
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[:limit].rsplit(" ", 1)[0] + "…"


def _knowledge_answer(result, language: str) -> str:
    parts: list[str] = []
    for fact in result.facts:
        source = None
        if fact.source_ids and fact.source_ids[0] < len(result.sources):
            source = result.sources[fact.source_ids[0]]
        text = _excerpt(fact.value)
        if not text:
            continue
        if source is not None:
            where = source.name
            if source.section and source.section != source.name:
                where += f", {source.section}"
            if source.page:
                where += f" (page {source.page})"
            text += f" [{'स्रोत' if language == 'hi' else 'Source'}: {where}]"
        parts.append(text)
    if not parts:
        return ""
    head = "ज्ञानकोश के अनुसार:" if language == "hi" else "According to the knowledge base:"
    return head + "\n- " + "\n- ".join(parts)


def compose(state: dict) -> str:
    language = state.get("language", "en")
    facts = {fact.key: fact.value for fact in state.get("facts", [])}
    results = state.get("results", [])
    missing = [slot for result in results for slot in result.missing]

    if missing and not facts:
        slots = ", ".join(dict.fromkeys(missing))
        if language == "hi":
            return f"कृपया बताएं: {slots}?"
        return f"Could you tell me the {slots}?"

    intents = state.get("intents", [])
    if "market" in intents and "modal_price" in facts:
        return _market_answer(facts, language)
    if "supply_chain" in intents and "order_count" in facts:
        return _orders_answer(facts, language)

    knowledge = next((result for result in results if result.agent == "knowledge"), None)
    if knowledge is not None and knowledge.facts:
        answer = _knowledge_answer(knowledge, language)
        if answer:
            return answer

    if "unknown" in intents or not intents:
        if language == "hi":
            return "मैं फसल भाव और आपके ऑर्डर में मदद कर सकता हूँ। कृपया भाव या ऑर्डर के बारे में पूछें।"
        return "I can help with crop prices and your orders. Please ask about a price or an order."

    if language == "hi":
        return "इस सवाल का जवाब मेरे पास भरोसेमंद डेटा से नहीं मिला।"
    return "I could not find a reliable answer to that from my data."
