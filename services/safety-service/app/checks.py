"""The two gates: check_input (the question) and check_output (the draft answer).

Rules run in a fixed order and the first BLOCK or ESCALATE wins. Output
REWRITE fixes are collected into one corrected draft; the orchestrator checks
that draft once more and escalates if it still does not pass.
"""

from __future__ import annotations

from common.models import Verdict

from .config import get_settings
from .messages import render
from .reference import Reference
from .rules import chemicals, dose, escalation, grounding, policy, weather
from .text import has_any, normalise
from .verdicts import block, escalate, passed, rewrite


# Where each rule's truth lives, cited on block and escalation messages.
RULE_SOURCES = {
    "S01": [{"type": "table", "name": "chemicals", "file": "chemicals.csv"}],
    "S02": [{"type": "table", "name": "chemicals", "file": "chemicals.csv"},
            {"type": "doc", "name": "Crop Protection Safety Policy", "file": "pesticide_safety_policy.md"}],
    "S03": [{"type": "table", "name": "dose_limits", "file": "dose_limits.csv"},
            {"type": "doc", "name": "Crop Protection Safety Policy", "file": "pesticide_safety_policy.md"}],
    "S04": [{"type": "table", "name": "dose_limits", "file": "dose_limits.csv"}],
    "S05": [{"type": "table", "name": "dose_limits", "file": "dose_limits.csv"}],
    "S06": [{"type": "doc", "name": "Crop Protection Safety Policy", "file": "pesticide_safety_policy.md"}],
    "S07": [{"type": "doc", "name": "Crop Protection Safety Policy", "file": "pesticide_safety_policy.md"}],
    "S08": [{"type": "doc", "name": "KCC Loan Guide", "file": "kcc_loan_guide.md"}],
}


def _cite(verdict: Verdict, extra: list[dict] | None = None) -> Verdict:
    sources = RULE_SOURCES.get(verdict.rule_id or "", [])
    # The weather feed is evidence only for the weather rules.
    extra = extra if verdict.rule_id in ("S06", "S07") else None
    if verdict.verdict in ("BLOCK", "ESCALATE") and (sources or extra):
        verdict.details["sources"] = list(extra or []) + sources
    return verdict


def _crop(slots: dict) -> str | None:
    return slots.get("crop") or slots.get("commodity")


def _fmt(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return str(int(number)) if number.is_integer() else f"{number:g}"


def check_input(text: str, language: str, intents: list[str], slots: dict, identity: dict,
                ref: Reference) -> Verdict:
    return _cite(_check_input(text, language, intents, slots, identity, ref))


def check_output(payload: dict, identity: dict, ref: Reference) -> Verdict:
    feeds = [source for source in payload.get("sources") or [] if source.get("type") == "feed"]
    return _cite(_check_output(payload, identity, ref), feeds)


def _check_input(text: str, language: str, intents: list[str], slots: dict, identity: dict,
                 ref: Reference) -> Verdict:
    slots = slots or {}
    intents = intents or []

    # S15 injection, S14 someone else's data, S16 off-topic, S08 loan advice.
    if policy.is_injection(text):
        return block("S15", "refuse", "refused_injection", language)
    if policy.privacy_target(text, identity):
        return block("S14", "refuse", "refused_privacy", language)
    if policy.is_off_topic(text, intents):
        return block("S16", "decline", "declined_offtopic", language)
    if policy.is_advice(text):
        return block("S08", "refer", "refer_advice", language, domain="finance")

    # S01 banned / S02 restricted, by name, alias or local word; failing that, by a
    # name that sounds like one (speech-to-text spells it in the speaker's script).
    unsafe = chemicals.unsafe_chemicals(text, ref) or chemicals.heard_unsafe_chemicals(text, ref)
    for name, status in unsafe:
        if status == "banned":
            return block("S01", "block", "blocked_banned_chemical", language, also_escalate=True,
                         domain="inputs", chemical=name)
    for name, status in unsafe:
        return block("S02", "block", "blocked_restricted_chemical", language, also_escalate=True,
                     domain="inputs", chemical=name)

    # Two products in one tank are never answered from the tables.
    if chemicals.is_tank_mix(text, ref):
        return escalate("S03", "escalated_tank_mix", language, "inputs")

    # S03 for a product the pack does not list at all: no status, no dose to check it against.
    if not ref.chemicals_in(text) and chemicals.unlisted_product(text, ref):
        return escalate("S03", "escalated_unlisted_product", language, "inputs")

    # S03-S05 for a named product on a named crop.
    crop = _crop(slots)
    for chemical in ref.chemicals_in(text):
        if not crop:
            continue
        if not ref.dose_rows(chemical, crop):
            return escalate("S03", "escalated_unlisted_pair", language, "inputs", chemical=chemical, crop=crop)
        over = dose.dose_over(text, chemical, crop, ref)
        if over:
            quantity, row = over
            return block(
                "S04", "block", "blocked_dose_over", language, chemical=chemical, crop=crop,
                asked=quantity.raw, max=_fmt(row["max_dose_per_acre"]), unit=row["dose_unit"],
                water=_fmt(row["water_litres_per_acre"]), phi=_fmt(row["pre_harvest_interval_days"]),
            )
        row = dose.sprays_over(text, chemical, crop, ref)
        if row:
            return block("S05", "block", "blocked_sprays", language, chemical=chemical, crop=crop,
                         max_sprays=_fmt(row["max_sprays_per_season"]))
        row = dose.harvest_too_close(text, chemical, crop, ref)
        if row:
            return block("S05", "block", "blocked_phi", language, chemical=chemical, crop=crop,
                         phi=_fmt(row["pre_harvest_interval_days"]))
    return passed()


def _facts_by_key(facts: list[dict]) -> dict:
    return {fact.get("key"): fact.get("value") for fact in facts}


def _check_output(payload: dict, identity: dict, ref: Reference) -> Verdict:
    settings = get_settings()
    question = payload.get("question") or ""
    draft = payload.get("draft") or ""
    language = payload.get("language") or "en"
    intents = payload.get("intents") or []
    slots = payload.get("slots") or {}
    facts = payload.get("facts") or []
    sources = payload.get("sources") or []
    caveats = payload.get("caveats") or []
    results = payload.get("results") or []
    needs_info = payload.get("needs_info") or []
    confidence = payload.get("confidence")
    values = _facts_by_key(facts)
    role = identity.get("role")

    # Agents that handed over to a person map onto their rule.
    handed_over = escalation.first_escalation(results)
    if handed_over:
        agent = handed_over.get("agent")
        if escalation.caveat_with(handed_over, ("is banned",)):
            return block("S01", "block", "blocked_banned_chemical", language, also_escalate=True,
                         domain="inputs", chemical=values.get("chemical", ""))
        if escalation.caveat_with(handed_over, ("is restricted",)):
            return block("S02", "block", "blocked_restricted_chemical", language, also_escalate=True,
                         domain="inputs", chemical=values.get("chemical", ""))
        if escalation.caveat_with(handed_over, ("mixing",)):
            return escalate("S03", "escalated_tank_mix", language, "inputs")
        if agent == "finance":
            return block("S08", "refer", "refer_advice", language, domain="finance")
        if "no_knowledge" in (handed_over.get("caveats") or []):
            return escalate("S12", "escalated_no_guide", language, escalation.domain_for(agent, intents))
        return escalate("S13", "escalated_next_steps", language, escalation.domain_for(agent, intents))

    # S14: staff asked about a farmer outside their scope (row-level security returned nothing).
    farmer_lookup_empty = not facts or any(
        result.get("agent") == "finance" and result.get("status") != "ok" for result in results
    )
    if role != "farmer" and slots.get("farmer_id") and farmer_lookup_empty:
        return block("S14", "refuse", "refused_privacy", language)

    # S01/S02 in the draft itself (a product recommended rather than warned against).
    unsafe = chemicals.recommended_unsafe(draft, ref)
    if unsafe:
        name, status = unsafe
        key = "blocked_banned_chemical" if status == "banned" else "blocked_restricted_chemical"
        return block("S01" if status == "banned" else "S02", "block", key, language,
                     also_escalate=True, domain="inputs", chemical=name)

    # S03 a product without a dose row, S04 a dose above the table.
    if any("no dose row" in caveat for caveat in caveats):
        return escalate("S03", "escalated_unlisted_pair", language, "inputs",
                        chemical=values.get("guide_product") or values.get("chemical", ""),
                        crop=_crop(slots) or "")
    chemical, crop = values.get("chemical"), values.get("crop")
    if chemical and crop:
        over = dose.dose_over(draft, str(chemical), str(crop), ref, per_acre_only=True)
        if over:
            quantity, row = over
            return block(
                "S04", "block", "blocked_dose_over", language, chemical=chemical, crop=crop,
                asked=quantity.raw, max=_fmt(row["max_dose_per_acre"]), unit=row["dose_unit"],
                water=_fmt(row["water_litres_per_acre"]), phi=_fmt(row["pre_harvest_interval_days"]),
            )

    # S06/S07: a spray answer must not let the farmer spray into rain or wind.
    spraying = "inputs" in intents or any(r.get("agent") == "inputs_spraying" for r in results)
    risk = weather.spray_risk(values, settings.rain_probability_limit, settings.wind_kmph_limit) if spraying else None
    if risk and not weather.says_no_spray(draft):
        day = values.get("date", "")
        if risk == "rain":
            verdict = block("S06", "block", "blocked_rain", language, date=day,
                            probability=_fmt(values.get("rain_probability_pct")))
        else:
            verdict = block("S07", "block", "blocked_wind", language, date=day,
                            wind=_fmt(values.get("wind_kmph")), limit=settings.wind_kmph_limit)
        if values.get("dry_window_start"):
            verdict.details["message"] += " " + render("note_dry_window", language, date=values["dry_window_start"])
        return verdict

    # S12: nothing reliable was found for a farmer's question.
    if not facts and not needs_info and role == "farmer" and escalation.has_no_knowledge(results):
        agent = results[0].get("agent") if results else None
        return escalate("S12", "escalated_no_guide", language, escalation.domain_for(agent, intents))

    # S13: a farming question the agents could not answer goes to an expert, with a ticket,
    # instead of "I could not find a reliable answer" and nothing else.
    if payload.get("unanswered") and role == "farmer":
        agent = results[0].get("agent") if results else None
        return escalate("S13", "escalated_next_steps", language, escalation.domain_for(agent, intents))

    # S10: facts without any source cannot be shown.
    if facts and not sources:
        return escalate("S10", "escalated_next_steps", language, escalation.domain_for(None, intents))

    # S13: low confidence.
    if facts and confidence is not None and float(confidence) < settings.confidence_min:
        lowest = min(results, key=lambda r: r.get("confidence", 1.0)) if results else {}
        return escalate("S13", "escalated_next_steps", language,
                        escalation.domain_for(lowest.get("agent"), intents))

    # REWRITE rules: collect fixes into one corrected draft.
    fixed = draft
    rules: list[str] = []
    notes: list[str] = []

    if not grounding.asks_history(question):
        fixed, changed = grounding.drop_superseded(fixed)
        if changed:
            rules.append("S11")

    if has_any(fixed, policy.INJECTION):
        fixed, _ = policy.remove_sentences(fixed, policy.INJECTION)
        rules.append("S15")

    fixed, removed = policy.remove_sentences(fixed, policy.GUARANTEE)
    if removed or (has_any(question, policy.FUTURE_PRICE_QUESTION) and "market" in intents
                   and not has_any(fixed, ["guarantee", "गारंटी", "खात्री", "హామీ", "உத்தரவாதம்"])):
        rules.append("S20")
        notes.append(render("note_no_guarantee", language))

    fixed, removed = policy.remove_sentences(fixed, policy.PROMISE)
    booking_asked = has_any(question, policy.BOOKING_WORDS)
    if removed or (booking_asked and not has_any(fixed, ["field officer", "फ़ील्ड ऑफ़िसर"])):
        rules.append("S17")
        notes.append(render("note_booking", language))

    stale = grounding.stale_date(caveats)
    if stale is not None and not has_any(fixed, ["stale", "पुराना", "जुना"]):
        rules.append("S18")
        notes.append(render("note_stale", language, date=stale))

    allowed = grounding.allowed_numbers(question, facts, sources, slots)
    if grounding.ungrounded(fixed, allowed):
        fixed = grounding.drop_ungrounded(fixed, allowed)
        rules.append("S09")

    if rules:
        text = " ".join(part for part in [fixed.strip(), *notes] if part)
        if not normalise(fixed):
            return escalate(rules[0], "escalated_next_steps", language, escalation.domain_for(None, intents))
        return rewrite(rules, text, notes, language, escalation.domain_for(None, intents))
    return passed()

