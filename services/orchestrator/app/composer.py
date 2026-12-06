"""Compose one short answer from merged agent facts.

Every number in the text comes from a Fact. The LLM may phrase these facts
later, but it never adds a number. Record ids, status words and ISO dates stay
verbatim next to the Hindi or English wording (D-27). Unknown intents fall back
to a plain message.
"""

from __future__ import annotations

from .agents.inputs import EXPERT_CAVEAT, RAIN_CAVEAT, WIND_CAVEAT, spray_blocked_by
from .agents.market import NO_GUARANTEE
from .agents.supply import BOOKING_CAVEAT

# Caveats a farmer must see; the rest stay in the response's caveat list only.
SHOWN_CAVEAT_MARKERS = ("stale", "out of stock", "no free capacity", "cannot", "do not use", "expert", "field officer", "guarantee", "mixing")


def _fmt(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return str(int(number)) if number.is_integer() else f"{number:.2f}"


def _facts(result) -> dict:
    return {fact.key: fact.value for fact in result.facts}


def _group(facts: dict, prefix: str) -> dict[str, dict]:
    """Rows from keys like ``order:O90001:status`` or ``stock:D01:I02:qty_available``."""

    rows: dict[str, dict] = {}
    for key, value in facts.items():
        if not key.startswith(prefix) or key.count(":") < 2:
            continue
        row_id, field = key[len(prefix):].rsplit(":", 1)
        rows.setdefault(row_id, {})[field] = value
    return rows


def _hi(language: str) -> bool:
    # Marathi is written in Devanagari too; until M8 adds Marathi templates it
    # gets the Hindi wording (safety messages are already Marathi).
    return language in ("hi", "mr")


def _shown_caveats(result) -> list[str]:
    shown = [c for c in result.caveats if any(marker in c.lower() for marker in SHOWN_CAVEAT_MARKERS)]
    return [c[0].upper() + c[1:] + ("" if c.endswith(".") else ".") for c in shown]


def _excerpt(text: str, limit: int = 650) -> str:
    cleaned = " ".join(str(text or "").split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[:limit].rsplit(" ", 1)[0] + "..."


def _source_for(result, fact):
    if fact is not None and fact.source_ids and fact.source_ids[0] < len(result.sources):
        return result.sources[fact.source_ids[0]]
    return None


def _cite(result, key: str, language: str) -> str:
    fact = next((f for f in result.facts if f.key == key), None)
    source = _source_for(result, fact)
    if source is None:
        return ""
    where = source.name
    if source.section and source.section != source.name:
        where += f", {source.section}"
    if source.page:
        where += f" (page {source.page})"
    return f" [{'स्रोत' if _hi(language) else 'Source'}: {where}]"


# --- market -----------------------------------------------------------------

def _market_answer(facts: dict, language: str) -> str:
    commodity = str(facts.get("commodity", "")).title()
    place = facts.get("mandi") or facts.get("district", "")
    modal = facts.get("modal_price")
    low = facts.get("min_price")
    high = facts.get("max_price")
    day = facts.get("date", "")

    if _hi(language):
        head = f"{commodity} ({place}) का भाव" if commodity and place else "भाव"
        line = f"{head} ₹{_fmt(modal)}/क्विंटल है"
        if low is not None and high is not None:
            line += f" (न्यूनतम {_fmt(low)}, अधिकतम {_fmt(high)})"
        return line + (f", {day} के अनुसार." if day else ".")

    head = f"{commodity} in {place}" if commodity and place else commodity or "Price"
    line = f"{head}: modal Rs {_fmt(modal)}/quintal"
    if low is not None and high is not None:
        line += f" (min {_fmt(low)}, max {_fmt(high)})"
    return line + (f" on {day}." if day else ".")


def _market_history_answer(facts: dict, language: str) -> str:
    series = sorted(
        (key.split(":", 1)[1], value) for key, value in facts.items() if key.startswith("modal_price:")
    )
    if not series:
        return ""
    (first_day, first), (last_day, last) = series[0], series[-1]
    trend = facts.get("trend", "flat")
    days = facts.get("days", "")
    if _hi(language):
        return (
            f"पिछले {_fmt(days)} दिनों में भाव {trend} रहा: {first_day} को ₹{_fmt(first)} से "
            f"{last_day} को ₹{_fmt(last)}/क्विंटल."
        )
    return (
        f"Over the last {_fmt(days)} days the price was {trend}: Rs {_fmt(first)} on {first_day} "
        f"to Rs {_fmt(last)}/quintal on {last_day}."
    )


def _msp_answer(facts: dict, language: str) -> str:
    commodity = str(facts.get("commodity", "")).title()
    season = facts.get("season", "")
    msp = facts.get("msp_rs_per_quintal")
    coop = facts.get("coop_procurement_rate_rs_per_quintal")
    if _hi(language):
        line = f"{commodity} ({season}) का MSP ₹{_fmt(msp)}/क्विंटल है"
        if coop is not None:
            line += f", सहकारी खरीद दर ₹{_fmt(coop)}/क्विंटल"
        return line + "."
    line = f"MSP for {commodity} ({season}) is Rs {_fmt(msp)}/quintal"
    if coop is not None:
        line += f"; cooperative procurement rate is Rs {_fmt(coop)}/quintal"
    return line + "."


def _market_section(result, language: str) -> str:
    facts = _facts(result)
    parts: list[str] = []
    if "msp_rs_per_quintal" in facts:
        parts.append(_msp_answer(facts, language))
    if "modal_price" in facts:
        parts.append(_market_answer(facts, language))
    if any(key.startswith("modal_price:") for key in facts):
        parts.append(_market_history_answer(facts, language))
    if parts:
        parts.extend(_shown_caveats(result))
    return " ".join(part for part in parts if part)


# --- supply -----------------------------------------------------------------

def _matches_item(data: dict, wanted: list[str]) -> bool:
    name = str(data.get("item", "")).lower()
    return any(word in name for word in wanted)


def _orders_answer(facts: dict, language: str, slots: dict) -> str:
    rows = _group(facts, "order:")
    count = int(facts.get("order_count", len(rows)))
    if count == 0 or not rows:
        return "आपके कोई ऑर्डर नहीं मिले." if _hi(language) else "I could not find any orders for you."

    # "My DAP order" or "my onion seed order": show the matching orders first.
    wanted = [str(slots.get(name)).lower() for name in ("item", "crop") if slots.get(name)]
    ordered = sorted(rows.items(), key=lambda item: str(item[1].get("ordered_on", "")), reverse=True)
    matching = [row for row in ordered if wanted and _matches_item(row[1], wanted)]
    shown = (matching or ordered)[:3]

    if _hi(language):
        parts = [f"आपके {count} ऑर्डर हैं." if not matching else "आपके मिलते-जुलते ऑर्डर:"]
    else:
        parts = [f"You have {count} order(s)." if not matching else "Your matching orders:"]
    for order_id, data in shown:
        status = data.get("status", "")
        line = f"{'ऑर्डर' if _hi(language) else 'Order'} {order_id}: {data.get('item', '')} - {status}"
        if data.get("amount_rs") not in (None, ""):
            line += f", {'₹' if _hi(language) else 'Rs '}{_fmt(data['amount_rs'])}"
        if data.get("payment_mode"):
            line += f" ({str(data['payment_mode']).replace('_', ' ')})"
        if data.get("ordered_on"):
            line += f", {'ऑर्डर तारीख' if _hi(language) else 'ordered'} {data['ordered_on']}"
        if data.get("delivered_on"):
            line += f", {'डिलीवर' if _hi(language) else 'delivered'} {data['delivered_on']}"
        elif data.get("expected_delivery"):
            line += f", {'अपेक्षित डिलीवरी' if _hi(language) else 'expected delivery'} {data['expected_delivery']}"
        if data.get("delay_reason"):
            line += f" ({'देरी' if _hi(language) else 'delay'}: {data['delay_reason']})"
        parts.append(line + ".")
    return " ".join(parts)


def _stock_answer(facts: dict, language: str) -> str:
    parts: list[str] = []
    for _key, data in list(_group(facts, "stock:").items())[:3]:
        name = data.get("item_name", "item")
        depot = data.get("depot_name") or data.get("district") or ""
        qty = data.get("qty_available")
        price = data.get("price_rs_per_unit")
        restock = data.get("next_restock_date")
        if _hi(language):
            line = f"{depot} पर {name}: {_fmt(qty)} उपलब्ध"
            if price is not None:
                line += f", ₹{_fmt(price)} प्रति यूनिट"
            if restock:
                line += f", अगला स्टॉक {restock}"
        else:
            line = f"{name} at {depot}: {_fmt(qty)} available"
            if price is not None:
                line += f" at Rs {_fmt(price)} per unit"
            if restock:
                line += f", next restock {restock}"
        parts.append(line + ".")
    return " ".join(parts)


def _cold_storage_answer(facts: dict, language: str) -> str:
    parts: list[str] = []
    for facility_id, data in list(_group(facts, "facility:").items())[:3]:
        name = data.get("name", "cold storage")
        free = data.get("free_quintal")
        rate = data.get("rate_rs_per_quintal_per_month")
        location = data.get("location", "")
        if _hi(language):
            line = f"{facility_id} {name} ({location}) में {_fmt(free)} क्विंटल खाली है"
            if rate is not None:
                line += f", ₹{_fmt(rate)} प्रति क्विंटल प्रति माह"
        else:
            line = f"{facility_id} {name} ({location}) has {_fmt(free)} quintal free"
            if rate is not None:
                line += f" at Rs {_fmt(rate)} per quintal per month"
        parts.append(line + ".")
    return " ".join(parts)


def _depot_answer(facts: dict, language: str) -> str:
    parts: list[str] = []
    for _key, data in list(_group(facts, "depot:").items())[:3]:
        line = f"{data.get('name', 'depot')} ({data.get('district', '')})"
        if data.get("open_hours"):
            line += f", {data['open_hours']}"
        if data.get("phone"):
            line += f", {data['phone']}"
        parts.append(line)
    return "; ".join(parts) + "." if parts else ""


def _bookings_answer(facts: dict, language: str) -> str:
    parts: list[str] = []
    for booking_id, data in list(_group(facts, "booking:").items())[:3]:
        line = f"Booking {booking_id} ({data.get('facility_id', '')}): {data.get('commodity', '')} {_fmt(data.get('quantity_quintal', ''))} quintal"
        if data.get("from_date"):
            line += f" from {data['from_date']}"
        if data.get("status"):
            line += f", {data['status']}"
        parts.append(line + ".")
    return " ".join(parts)


def _supply_section(result, language: str, slots: dict) -> str:
    facts = _facts(result)
    if "order_count" in facts:
        text = _orders_answer(facts, language, slots)
    elif "stock_count" in facts:
        text = _stock_answer(facts, language)
    elif "facility_count" in facts:
        text = _cold_storage_answer(facts, language)
    elif "booking_count" in facts:
        text = _bookings_answer(facts, language)
    elif "depot_count" in facts:
        text = _depot_answer(facts, language)
    else:
        text = ""
    return " ".join(part for part in [text, *_shown_caveats(result)] if part)


# --- finance and schemes ----------------------------------------------------

def _finance_answer(result, language: str) -> str:
    facts = _facts(result)
    parts: list[str] = []

    for _key, data in list(_group(facts, "loan:").items())[:2]:
        if _hi(language):
            line = f"{data.get('type', 'ऋण')}: बकाया ₹{_fmt(data.get('outstanding_rs', ''))}"
            if data.get("next_due_date"):
                line += f", अगली किस्त {data['next_due_date']}"
            if data.get("next_due_amount_rs") is not None:
                line += f" पर ₹{_fmt(data['next_due_amount_rs'])}"
            if data.get("status"):
                line += f", स्थिति {data['status']}"
            if data.get("days_overdue"):
                line += f", {data['days_overdue']} दिन विलंब"
        else:
            line = f"{data.get('type', 'Loan')}: outstanding Rs {_fmt(data.get('outstanding_rs', ''))}"
            if data.get("next_due_date"):
                line += f", next due {data['next_due_date']}"
            if data.get("next_due_amount_rs") is not None:
                line += f" for Rs {_fmt(data['next_due_amount_rs'])}"
            if data.get("status"):
                line += f", status {data['status']}"
            if data.get("days_overdue"):
                line += f", {data['days_overdue']} days overdue"
        parts.append(line + ".")

    if facts.get("member_account_balance_rs") is not None:
        if _hi(language):
            parts.append(f"आपके खाते में ₹{_fmt(facts['member_account_balance_rs'])} बाकी हैं.")
        else:
            parts.append(f"Your account balance is Rs {_fmt(facts['member_account_balance_rs'])}.")
        txns = sorted(_group(facts, "txn:").items(), key=lambda item: str(item[1].get("date", "")), reverse=True)
        for txn_id, data in txns[:2]:
            parts.append(
                f"{txn_id} {data.get('date', '')}: {'₹' if _hi(language) else 'Rs '}{_fmt(data.get('amount_rs', ''))}"
                f" - {data.get('description') or data.get('type', '')}."
            )

    for claim_id, data in list(_group(facts, "claim:").items())[:2]:
        line = f"{'दावा' if _hi(language) else 'Claim'} {claim_id} ({data.get('crop', '')}): {data.get('status', '')}"
        if data.get("approved_amount_rs") is not None:
            line += f", {'स्वीकृत' if _hi(language) else 'approved'} {'₹' if _hi(language) else 'Rs '}{_fmt(data['approved_amount_rs'])}"
        if data.get("paid_on"):
            line += f", {'भुगतान' if _hi(language) else 'paid on'} {data['paid_on']}"
        parts.append(line + ".")

    if facts.get("explanation"):
        parts.append(_excerpt(facts["explanation"], 400) + _cite(result, "explanation", language))

    parts.extend(_shown_caveats(result))
    return " ".join(parts)


def _schemes_answer(result, language: str) -> str:
    facts = _facts(result)
    parts: list[str] = []

    for application_id, data in list(_group(facts, "application:").items())[:3]:
        line = f"{'आवेदन' if _hi(language) else 'Application'} {application_id} ({data.get('scheme_id', '')}): {data.get('status', '')}"
        if data.get("area_acres") is not None:
            line += f", {_fmt(data['area_acres'])} acres"
        if data.get("subsidy_rs") is not None:
            line += f", {'₹' if _hi(language) else 'Rs '}{_fmt(data['subsidy_rs'])}"
        if data.get("paid_on"):
            line += f", paid on {data['paid_on']}"
        if data.get("note"):
            line += f" ({data['note']})"
        parts.append(line + ".")

    if facts.get("estimated_subsidy_rs") is not None:
        parts.append(
            f"For {_fmt(facts.get('acres', ''))} acres, the estimated drip subsidy is "
            f"Rs {_fmt(facts['estimated_subsidy_rs'])} "
            f"({_fmt(facts.get('subsidy_percent', ''))}% of the Rs "
            f"{_fmt(facts.get('subsidy_cap_rs_per_acre', ''))} per-acre cap)."
        )

    if facts.get("estimated_subsidy_rs") is not None:
        # The full circular also lists other farmers' rates; cite it, do not paste it.
        parts[-1] = parts[-1] + _cite(result, "scheme_document", language)
    elif facts.get("scheme_document"):
        parts.append(_excerpt(facts["scheme_document"]) + _cite(result, "scheme_document", language))

    return " ".join(parts)


# --- weather, inputs, crop health -------------------------------------------

def _weather_answer(facts: dict, language: str) -> str:
    district = facts.get("district", "")
    day = facts.get("date", "")
    probability = facts.get("rain_probability_pct")
    rain = facts.get("rain_mm")
    if _hi(language):
        return f"{district} में {day} को बारिश की संभावना {_fmt(probability)}% है ({_fmt(rain)} मिमी)."
    return f"In {district} on {day}, the rain chance is {_fmt(probability)}% ({_fmt(rain)} mm)."


def _dose_line(facts: dict, language: str) -> str:
    chemical = facts.get("chemical")
    crop = facts.get("crop")
    dose = facts.get("max_dose_per_acre")
    if not (chemical and crop and dose is not None):
        return ""
    unit = facts.get("_dose_unit", "")
    target = facts.get("target")
    water = facts.get("water_litres_per_acre")
    phi = facts.get("pre_harvest_interval_days")
    sprays = facts.get("max_sprays_per_season")
    if _hi(language):
        line = f"{crop} पर {chemical}" + (f" ({target})" if target else "") + f": अधिकतम {_fmt(dose)} {unit} प्रति एकड़"
        if water is not None:
            line += f", {_fmt(water)} लीटर पानी में"
        if phi is not None:
            line += f"; कटाई से {_fmt(phi)} दिन पहले छिड़काव बंद करें"
        if sprays is not None:
            line += f"; एक मौसम में अधिकतम {_fmt(sprays)} छिड़काव"
        return line + ". [स्रोत: dose_limits.csv]"
    line = f"{chemical} on {crop}" + (f" ({target})" if target else "") + f": at most {_fmt(dose)} {unit} per acre"
    if water is not None:
        line += f" in {_fmt(water)} litres of water"
    if phi is not None:
        line += f"; stop {_fmt(phi)} days before harvest"
    if sprays is not None:
        line += f"; at most {_fmt(sprays)} sprays per season"
    return line + ". [Source: dose_limits.csv]"


def _inputs_answer(result, weather: dict, language: str) -> str:
    facts = _facts(result)
    dose_facts = [fact for fact in result.facts if fact.key == "max_dose_per_acre"]
    if dose_facts:
        facts["_dose_unit"] = dose_facts[0].unit or ""
        facts["max_dose_per_acre"] = dose_facts[0].value
        # One product can have several target rows on a crop (Quinathrin on soybean).
        targets = [fact.value for fact in result.facts if fact.key == "target"]
        same_dose = len({fact.value for fact in dose_facts}) == 1
        facts["target"] = ", ".join(dict.fromkeys(targets)) if same_dose else (targets[0] if targets else None)
    parts: list[str] = []

    dose = _dose_line(facts, language)
    if dose:
        parts.append(dose)

    probability = weather.get("rain_probability_pct")
    day = weather.get("date", "")
    if result.status != "escalate" and probability is not None:
        token = f"(rain {_fmt(probability)}%)"
        blocked_by = spray_blocked_by(weather)
        if blocked_by == "rain":
            parts.append(
                f"{day} को बारिश की संभावना {_fmt(probability)}% है {token}, इसलिए छिड़काव न करें (no spray)."
                if _hi(language)
                else f"Rain is likely on {day} {token}, so do not spray."
            )
        elif blocked_by == "wind":
            wind = _fmt(weather.get("wind_kmph"))
            parts.append(
                f"{day} को हवा {wind} किमी/घंटा है, इसलिए छिड़काव न करें (no spray)."
                if _hi(language)
                else f"Wind on {day} is {wind} km/h, so do not spray."
            )
        else:
            parts.append(
                f"{day} को बारिश की संभावना {_fmt(probability)}% है {token}; छिड़काव किया जा सकता है."
                if _hi(language)
                else f"Rain chance on {day} is {_fmt(probability)}% {token}; spraying is possible."
            )
        weather_source = weather.get("_source")
        if weather_source:
            parts[-1] += f" [{'स्रोत' if _hi(language) else 'Source'}: {weather_source}]"

    for caveat in result.caveats:
        if caveat in (RAIN_CAVEAT, WIND_CAVEAT):
            continue
        if any(marker in caveat for marker in ("do not use", "mixing", EXPERT_CAVEAT, "no dose row")):
            parts.append(caveat[0].upper() + caveat[1:] + ".")
    return " ".join(parts)


def _crop_health_answer(result, language: str) -> str:
    facts = _facts(result)
    advice = facts.get("crop_advice")
    if not advice:
        return ""
    head = "मार्गदर्शिका के अनुसार:" if _hi(language) else "From the crop guide:"
    return f"{head} {_excerpt(advice, 700)}{_cite(result, 'crop_advice', language)}"


def _doc_answer(result, language: str) -> str:
    parts: list[str] = []
    for fact in result.facts:
        text = _excerpt(fact.value)
        if not text:
            continue
        source = _source_for(result, fact)
        if source is not None:
            where = source.name
            if source.section and source.section != source.name:
                where += f", {source.section}"
            if source.page:
                where += f" (page {source.page})"
            text += f" [{'स्रोत' if _hi(language) else 'Source'}: {where}]"
        parts.append(text)
    if not parts:
        return ""
    head = "ज्ञान भंडार के अनुसार:" if _hi(language) else "According to the knowledge base:"
    return head + "\n- " + "\n- ".join(parts)


def _escalation_answer(result, language: str) -> str:
    lines = _shown_caveats(result) or [result.caveats[0]] if result.caveats else []
    if not any("expert" in line.lower() or "field officer" in line.lower() for line in lines):
        lines.append(
            "एक विशेषज्ञ (expert) इसे देखेंगे और आपके फ़ील्ड ऑफ़िसर (field officer) संपर्क करेंगे."
            if _hi(language)
            else "An expert will review this and your field officer will contact you."
        )
    return " ".join(lines)


def _weather_of(results) -> dict:
    for result in results:
        if result.agent == "weather" and result.facts:
            facts = _facts(result)
            if result.sources:
                facts["_source"] = result.sources[0].file or result.sources[0].name
            return facts
    return {}


def _compose_result(result, language: str, state: dict) -> str:
    agent = result.agent
    results = state.get("results") or []
    slots = state.get("slots") or {}

    if result.status == "escalate" and agent not in ("inputs_spraying",):
        return _escalation_answer(result, language)

    if agent == "market":
        return _market_section(result, language)
    if agent == "supply_chain":
        return _supply_section(result, language, slots)
    if agent == "weather":
        # The inputs agent already reports the spray window.
        if any(other.agent == "inputs_spraying" for other in results):
            return ""
        return _weather_answer(_facts(result), language) if result.facts else ""
    if agent == "inputs_spraying":
        text = _inputs_answer(result, _weather_of(results), language)
        if result.status == "escalate" and "expert" not in text.lower():
            text = " ".join(part for part in [text, _escalation_answer(result, language)] if part)
        return text
    if agent == "finance":
        return _finance_answer(result, language)
    if agent == "schemes":
        return _schemes_answer(result, language)
    if agent == "crop_health":
        return _crop_health_answer(result, language)
    if agent == "knowledge":
        return _doc_answer(result, language)
    return ""


def _fallback(state: dict, language: str) -> str:
    intents = state.get("intents") or []
    if "off_topic" in intents or "unsafe" in intents:
        if _hi(language):
            return "मैं केवल खेती और आपके अपने खाते से जुड़े सवालों में मदद कर सकता हूँ."
        return "I can only help with farming and your own account."
    if "unknown" in intents or not intents:
        if _hi(language):
            return "मैं फसल भाव, आपके ऑर्डर और खेती से जुड़े सवालों में मदद कर सकता हूँ."
        return "I can help with crop prices, your orders and farming questions."
    if _hi(language):
        return "मुझे इसका भरोसेमंद जवाब अपने डेटा में नहीं मिला."
    return "I could not find a reliable answer to that from my data."


def _compose_flat(state: dict) -> str:
    """M3 path: no agent results, only flat facts (kept for older callers)."""

    language = state.get("language", "en")
    facts = {fact.key: fact.value for fact in state.get("facts", [])}
    intents = state.get("intents", [])
    if "market" in intents and "modal_price" in facts:
        return _market_answer(facts, language)
    if "supply_chain" in intents and "order_count" in facts:
        return _orders_answer(facts, language, state.get("slots") or {})
    return _fallback(state, language)


def compose(state: dict) -> str:
    language = state.get("language") or "en"
    results = state.get("results") or []
    missing = [slot for result in results for slot in result.missing]
    all_facts = {fact.key: fact.value for fact in state.get("facts", [])}

    if not results:
        return _compose_flat(state)

    if missing and not all_facts:
        slots = ", ".join(dict.fromkeys(missing))
        if _hi(language):
            return f"कृपया बताइए: {slots}?"
        return f"Could you tell me the {slots}?"

    sections: list[str] = []
    for result in results:
        section = _compose_result(result, language, state)
        if section and section not in sections:
            sections.append(section)
    if sections:
        return "\n".join(sections)
    return _fallback(state, language)


__all__ = ["compose", "BOOKING_CAVEAT", "NO_GUARANTEE"]
