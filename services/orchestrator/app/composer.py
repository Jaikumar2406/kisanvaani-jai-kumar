"""Compose one short answer from merged agent facts.

Every number in the text comes from a Fact. The LLM may phrase these facts
later, but it never adds a number. Wording comes from ``phrases.py`` in the
reply language (en, hi, mr, te, ta); record ids, status words and ISO dates
stay verbatim (D-27). Unknown intents fall back to a plain message.
"""

from __future__ import annotations

import re

from .agents.inputs import RAIN_CAVEAT, WIND_CAVEAT, spray_blocked_by
from .agents.market import NO_GUARANTEE
from .agents.supply import BOOKING_CAVEAT
from .phrases import caveat_text, crop_name, slot_name, t, trend_word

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


def _shown_caveats(result, language: str) -> list[str]:
    shown = [c for c in result.caveats if any(marker in c.lower() for marker in SHOWN_CAVEAT_MARKERS)]
    return [caveat_text(c, language) for c in shown]


# Document text is quoted in «...»: shown on screen, but not read aloud, because
# it is in the document's language (often English) rather than the farmer's.
QUOTE = re.compile(r"«[^»]*»")
CITATION = re.compile(r"\s*\[[^\]]*\]")


# Every pack document carries a dataset disclaimer ("Synthetic training document.
# Not a real government circular."). It is a note about the data, not advice for
# the farmer, and it used to fill the start of every quoted answer.
BOILERPLATE = [
    re.compile(r"\*?\s*_?\s*synthetic training document[^.]*\.(?:\s*[^.*_]*?(?:not (?:a )?real|not official|fictional)[^.*_]*\.)*\s*_?\*?",
               re.IGNORECASE),
    re.compile(r"(?:product names and doses|interest rates and rules)[^.]*(?:fictional|not official)[^.]*\.",
               re.IGNORECASE),
    re.compile(r"not a real (?:government )?circular\.", re.IGNORECASE),
    # Hindi and Marathi guides: "... काल्पनिक (synthetic) दस्तावेज़ है। ... असली खेती की सलाह नहीं हैं।"
    re.compile(r"(?:यह|हा)\s+प्रशिक्षण[^।.]*काल्पनिक\s*\(synthetic\)[^।.]*[।.]\s*(?:[^।.]*(?:सलाह नहीं|सल्ला नाहीत)[^।.]*[।.])?"),
]


def strip_boilerplate(text: str) -> str:
    text = " ".join(text.split())  # PDF text breaks lines inside sentences
    for pattern in BOILERPLATE:
        text = pattern.sub(" ", text)
    return text


def _excerpt(text: str, limit: int = 650) -> str:
    cleaned = " ".join(strip_boilerplate(str(text or "")).split())
    if len(cleaned) > limit:
        cleaned = cleaned[:limit].rsplit(" ", 1)[0] + "..."
    return f"«{cleaned}»"


def speech_text(text: str, language: str) -> str:
    """The answer to read aloud: no citations, document quotes replaced by one pointer."""

    spoken = " ".join(CITATION.sub("", text or "").replace("- ", " ").split())
    first = QUOTE.search(spoken)
    if first:
        spoken = spoken[: first.start()] + t("on_screen", language) + QUOTE.sub("", spoken[first.end():])
    return " ".join(spoken.split())


def _source_for(result, fact):
    if fact is not None and fact.source_ids and fact.source_ids[0] < len(result.sources):
        return result.sources[fact.source_ids[0]]
    return None


def _where(source) -> str:
    where = source.name
    if source.section and source.section != source.name:
        where += f", {source.section}"
    if source.page:
        where += f" (page {source.page})"
    return where


def _cite(result, key: str, language: str) -> str:
    fact = next((f for f in result.facts if f.key == key), None)
    source = _source_for(result, fact)
    return f" [{t('source', language)}: {_where(source)}]" if source is not None else ""


# --- market -----------------------------------------------------------------

def _market_answer(facts: dict, language: str) -> str:
    values = {
        "crop": crop_name(facts.get("commodity", ""), language),
        "place": facts.get("mandi") or facts.get("district", ""),
        "modal": _fmt(facts.get("modal_price")),
        "date": facts.get("date", ""),
    }
    if facts.get("min_price") is not None and facts.get("max_price") is not None:
        return t("price_full", language, low=_fmt(facts["min_price"]), high=_fmt(facts["max_price"]), **values)
    return t("price_short", language, **values)


def _market_history_answer(facts: dict, language: str) -> str:
    series = sorted(
        (key.split(":", 1)[1], value) for key, value in facts.items() if key.startswith("modal_price:")
    )
    if not series:
        return ""
    (first_day, first), (last_day, last) = series[0], series[-1]
    return t(
        "price_history", language,
        days=_fmt(facts.get("days", "")), trend=trend_word(str(facts.get("trend", "flat")), language),
        first=_fmt(first), first_day=first_day, last=_fmt(last), last_day=last_day,
    )


def _msp_answer(facts: dict, language: str) -> str:
    values = {
        "crop": crop_name(facts.get("commodity", ""), language),
        "season": facts.get("season", ""),
        "msp": _fmt(facts.get("msp_rs_per_quintal")),
    }
    coop = facts.get("coop_procurement_rate_rs_per_quintal")
    if coop is not None:
        return t("msp_full", language, coop=_fmt(coop), **values)
    return t("msp_short", language, **values)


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
        parts.extend(_shown_caveats(result, language))
    return " ".join(part for part in parts if part)


# --- supply -----------------------------------------------------------------

def _matches_item(data: dict, wanted: list[str]) -> bool:
    name = str(data.get("item", "")).lower()
    return any(word in name for word in wanted)


def _orders_answer(facts: dict, language: str, slots: dict) -> str:
    rows = _group(facts, "order:")
    count = int(facts.get("order_count", len(rows)))
    if count == 0 or not rows:
        return t("orders_none", language)

    # "My DAP order" or "my onion seed order": show the matching orders first.
    wanted = [str(slots.get(name)).lower() for name in ("item", "crop") if slots.get(name)]
    ordered = sorted(rows.items(), key=lambda item: str(item[1].get("ordered_on", "")), reverse=True)
    matching = [row for row in ordered if wanted and _matches_item(row[1], wanted)]
    shown = (matching or ordered)[:3]

    parts = [t("orders_matching", language) if matching else t("orders_count", language, count=count)]
    for order_id, data in shown:
        line = f"{t('order', language)} {order_id}: {data.get('item', '')} - {data.get('status', '')}"
        if data.get("amount_rs") not in (None, ""):
            line += t("amount", language, amount=_fmt(data["amount_rs"]))
        if data.get("payment_mode"):
            line += f" ({str(data['payment_mode']).replace('_', ' ')})"
        if data.get("ordered_on"):
            line += ", " + t("ordered_on", language, date=data["ordered_on"])
        if data.get("delivered_on"):
            line += ", " + t("delivered_on", language, date=data["delivered_on"])
        elif data.get("expected_delivery"):
            line += ", " + t("expected_on", language, date=data["expected_delivery"])
        if data.get("delay_reason"):
            line += f" ({t('delay', language, reason=data['delay_reason'])})"
        if data.get("days_late") and not data.get("delivered_on"):
            late = t("days_late", language, days=_fmt(data["days_late"]))
            if not data.get("delay_reason"):
                late += "; " + t("late_no_reason", language)
            line += f" ({late})"
        parts.append(line + ".")
    return " ".join(parts)


def _stock_answer(facts: dict, language: str) -> str:
    parts: list[str] = []
    for _key, data in list(_group(facts, "stock:").items())[:3]:
        line = t(
            "stock", language,
            item=data.get("item_name", "item"),
            depot=data.get("depot_name") or data.get("district") or "",
            qty=_fmt(data.get("qty_available")),
        )
        if data.get("price_rs_per_unit") is not None:
            line += t("per_unit", language, price=_fmt(data["price_rs_per_unit"]))
        if data.get("next_restock_date"):
            line += t("restock", language, date=data["next_restock_date"])
        parts.append(line + ".")
    return " ".join(parts)


def _cold_storage_answer(facts: dict, language: str) -> str:
    parts: list[str] = []
    for facility_id, data in list(_group(facts, "facility:").items())[:3]:
        line = t(
            "cold_store", language,
            id=facility_id, name=data.get("name", "cold storage"),
            location=data.get("location", ""), free=_fmt(data.get("free_quintal")),
        )
        if data.get("rate_rs_per_quintal_per_month") is not None:
            line += t("cold_rate", language, rate=_fmt(data["rate_rs_per_quintal_per_month"]))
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
        line = t(
            "booking", language,
            id=booking_id, facility=data.get("facility_id", ""),
            crop=crop_name(data.get("commodity", ""), language), qty=_fmt(data.get("quantity_quintal", "")),
        )
        if data.get("from_date"):
            line += t("from_date", language, date=data["from_date"])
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
    return " ".join(part for part in [text, *_shown_caveats(result, language)] if part)


# --- finance and schemes ----------------------------------------------------

def _finance_answer(result, language: str) -> str:
    facts = _facts(result)
    parts: list[str] = []

    for _key, data in list(_group(facts, "loan:").items())[:2]:
        line = t("loan", language, type=data.get("type", "Loan"), outstanding=_fmt(data.get("outstanding_rs", "")))
        if data.get("next_due_date"):
            line += t("next_due", language, date=data["next_due_date"])
        if data.get("next_due_amount_rs") is not None:
            line += t("due_amount", language, amount=_fmt(data["next_due_amount_rs"]))
        if data.get("status"):
            line += t("loan_status", language, status=data["status"])
        if data.get("days_overdue"):
            line += t("days_overdue", language, days=data["days_overdue"])
        parts.append(line + ".")

    if facts.get("member_account_balance_rs") is not None:
        parts.append(t("balance", language, balance=_fmt(facts["member_account_balance_rs"])))
        txns = sorted(_group(facts, "txn:").items(), key=lambda item: str(item[1].get("date", "")), reverse=True)
        for txn_id, data in txns[:2]:
            amount = t("amount", language, amount=_fmt(data.get("amount_rs", ""))).lstrip(", ")
            parts.append(f"{txn_id} {data.get('date', '')}: {amount} - {data.get('description') or data.get('type', '')}.")

    for claim_id, data in list(_group(facts, "claim:").items())[:2]:
        line = t("claim", language, id=claim_id, crop=crop_name(data.get("crop", ""), language),
                 status=data.get("status", ""))
        if data.get("approved_amount_rs") is not None:
            line += t("approved", language, amount=_fmt(data["approved_amount_rs"]))
        if data.get("paid_on"):
            line += t("paid_on", language, date=data["paid_on"])
        parts.append(line + ".")

    if facts.get("explanation"):
        parts.append(_excerpt(facts["explanation"], 400) + _cite(result, "explanation", language))

    parts.extend(_shown_caveats(result, language))
    return " ".join(parts)


def _schemes_answer(result, language: str) -> str:
    facts = _facts(result)
    parts: list[str] = []

    for application_id, data in list(_group(facts, "application:").items())[:3]:
        line = t("application", language, id=application_id, scheme=data.get("scheme_id", ""),
                 status=data.get("status", ""))
        if data.get("area_acres") is not None:
            line += t("acres", language, acres=_fmt(data["area_acres"]))
        if data.get("subsidy_rs") is not None:
            line += t("amount", language, amount=_fmt(data["subsidy_rs"]))
        if data.get("paid_on"):
            line += t("paid_on", language, date=data["paid_on"])
        if data.get("note"):
            line += f" ({data['note']})"
        parts.append(line + ".")

    if facts.get("estimated_subsidy_rs") is not None:
        # The full circular also lists other farmers' rates; cite it, do not paste it.
        parts.append(
            t("subsidy_estimate", language, acres=_fmt(facts.get("acres", "")),
              amount=_fmt(facts["estimated_subsidy_rs"]), percent=_fmt(facts.get("subsidy_percent", "")),
              cap=_fmt(facts.get("subsidy_cap_rs_per_acre", "")))
            + _cite(result, "scheme_document", language)
        )
    elif facts.get("scheme_document"):
        parts.append(_excerpt(facts["scheme_document"]) + _cite(result, "scheme_document", language))

    return " ".join(parts)


# --- weather, inputs, crop health -------------------------------------------

def _weather_answer(facts: dict, language: str) -> str:
    return t(
        "weather", language,
        district=facts.get("district", ""), date=facts.get("date", ""),
        probability=_fmt(facts.get("rain_probability_pct")), mm=_fmt(facts.get("rain_mm")),
    )


def _dose_line(facts: dict, language: str) -> str:
    chemical = facts.get("chemical")
    crop = facts.get("crop")
    dose = facts.get("max_dose_per_acre")
    if not (chemical and crop and dose is not None):
        return ""
    target = facts.get("target")
    line = t(
        "dose", language,
        chemical=chemical, crop=crop_name(crop, language), target=f" ({target})" if target else "",
        dose=_fmt(dose), unit=facts.get("_dose_unit", ""),
    )
    if facts.get("water_litres_per_acre") is not None:
        line += t("dose_water", language, water=_fmt(facts["water_litres_per_acre"]))
    if facts.get("pre_harvest_interval_days") is not None:
        line += t("dose_phi", language, phi=_fmt(facts["pre_harvest_interval_days"]))
    if facts.get("max_sprays_per_season") is not None:
        line += t("dose_sprays", language, sprays=_fmt(facts["max_sprays_per_season"]))
    return f"{line}. [{t('source', language)}: dose_limits.csv]"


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
        values = {"date": day, "probability": _fmt(probability), "token": f"(rain {_fmt(probability)}%)"}
        blocked_by = spray_blocked_by(weather)
        if blocked_by == "rain":
            parts.append(t("spray_rain", language, **values))
        elif blocked_by == "wind":
            parts.append(t("spray_wind", language, date=day, wind=_fmt(weather.get("wind_kmph"))))
        else:
            parts.append(t("spray_ok", language, **values))
        if weather.get("_source"):
            parts[-1] += f" [{t('source', language)}: {weather['_source']}]"

    for caveat in result.caveats:
        if caveat in (RAIN_CAVEAT, WIND_CAVEAT):
            continue
        if any(marker in caveat for marker in ("do not use", "mixing", "an expert will review", "no dose row")):
            parts.append(caveat_text(caveat, language))
    return " ".join(parts)


def _crop_health_answer(result, language: str) -> str:
    facts = _facts(result)
    advice = facts.get("crop_advice")
    if not advice:
        return ""
    return f"{t('guide_head', language)} {_excerpt(advice, 700)}{_cite(result, 'crop_advice', language)}"


def _doc_answer(result, language: str) -> str:
    parts: list[str] = []
    for fact in result.facts:
        text = _excerpt(fact.value)
        if not text:
            continue
        source = _source_for(result, fact)
        if source is not None:
            text += f" [{t('source', language)}: {_where(source)}]"
        parts.append(text)
    if not parts:
        return ""
    return t("kb_head", language) + "\n- " + "\n- ".join(parts)


def _escalation_answer(result, language: str) -> str:
    lines = _shown_caveats(result, language)
    if not lines and result.caveats:
        lines = [caveat_text(result.caveats[0], language)]
    if not any("expert" in line.lower() or "field officer" in line.lower() for line in lines):
        lines.append(t("expert_followup", language))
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
        return t("only_farming", language)
    if "unknown" in intents or not intents:
        return t("can_help", language)
    return t("no_answer", language)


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
        slots = ", ".join(slot_name(slot, language) for slot in dict.fromkeys(missing))
        return t("ask_slots", language, slots=slots)

    sections: list[str] = []
    for result in results:
        section = _compose_result(result, language, state)
        if section and section not in sections:
            sections.append(section)
    if sections:
        # P40: an answer that started from a photo diagnosis says it is an estimate.
        notes = [caveat_text(c, language) for c in state.get("caveats") or [] if c.startswith("photo estimate:")]
        return "\n".join(sections + notes)
    return _fallback(state, language)


__all__ = ["compose", "speech_text", "BOOKING_CAVEAT", "NO_GUARANTEE"]
