"""P38: no missing UI or answer text in any language."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from _pack_tools import load_orchestrator

load_orchestrator()

from kv_orchestrator.phrases import CROPS, LANGUAGES, PHRASES, TRENDS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LOCALES = ROOT / "frontend" / "locales"
PLACEHOLDER = re.compile(r"{(\w+)}")


def _load(lang: str) -> dict:
    return json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


EN = _load("en")


@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_ui_key_exists_and_is_filled(lang):
    messages = _load(lang)
    assert set(messages) == set(EN), f"{lang}: missing {set(EN) - set(messages)}, extra {set(messages) - set(EN)}"
    for key, value in messages.items():
        if isinstance(EN[key], list):
            assert isinstance(value, list) and len(value) == len(EN[key]) and all(value), (lang, key)
        else:
            assert isinstance(value, str) and value.strip(), (lang, key)
            assert set(PLACEHOLDER.findall(value)) == set(PLACEHOLDER.findall(EN[key])), (lang, key)


def test_every_api_outcome_and_status_has_a_label():
    for outcome in ("answered", "blocked", "refused", "declined", "escalated", "needs_confirmation", "retake_photo"):
        assert f"outcome.{outcome}" in EN
    for status in ("open", "answered", "resolved"):
        assert f"tickets.status.{status}" in EN
    for code in ("unsupported", "failed", "denied"):
        assert f"mic.{code}" in EN


def test_every_key_used_in_the_pages_exists():
    used: set[str] = set()
    for path in (ROOT / "frontend" / "app").rglob("*.tsx"):
        used |= set(re.findall(r"""\bt\(\s*["']([\w.]+)["']""", path.read_text(encoding="utf-8")))
        used |= set(re.findall(r"""\blist\(\s*["']([\w.]+)["']""", path.read_text(encoding="utf-8")))
    assert used, "no t() calls found"
    assert used <= set(EN), f"keys used but not defined: {used - set(EN)}"


def test_non_english_ui_is_in_its_own_script():
    scripts = {"hi": r"[ऀ-ॿ]", "mr": r"[ऀ-ॿ]", "te": r"[ఀ-౿]", "ta": r"[஀-௿]"}
    for lang, script in scripts.items():
        messages = _load(lang)
        assert re.search(script, messages["ask.your_question"]), lang
        assert re.search(script, messages["outcome.escalated"]), lang


def test_every_answer_phrase_exists_in_every_language():
    for key, by_language in PHRASES.items():
        assert set(by_language) == set(LANGUAGES), key
        placeholders = {frozenset(PLACEHOLDER.findall(text)) for text in by_language.values()}
        assert len(placeholders) == 1, f"{key}: placeholders differ across languages"
    for table in (CROPS, TRENDS):
        for word, by_language in table.items():
            assert set(by_language) == {"hi", "mr", "te", "ta"}, word


@pytest.mark.parametrize("lang", LANGUAGES)
def test_ask_about_this_questions_reach_the_right_agent(lang):
    from kv_orchestrator.intent import classify

    expected = {"orders": "order", "loans": "finance", "ledger": "finance", "claims": "finance",
                "bookings": "supply", "subsidies": "schemes"}
    messages = _load(lang)
    for kind, intent in expected.items():
        question = messages[f"records.q.{kind}"].format(id="X1")
        intents = classify(question, None, {"role": "farmer", "district": "Indore"}).intents
        assert intent in intents, (lang, kind, question, intents)


@pytest.mark.parametrize("lang", LANGUAGES)
def test_dashboard_shortcut_questions_reach_the_right_agent(lang):
    from kv_orchestrator.intent import classify

    messages = _load(lang)
    farmer = {"role": "farmer", "district": "Indore"}
    spray = classify(messages["dash.q.spray"], None, farmer)
    assert "inputs" in spray.intents and spray.slots.get("date") == "2026-12-02", (lang, spray.intents, spray.slots)
    price_question = messages["dash.q.price"].format(crop=messages["crop.soybean"], mandi="Indore")
    price = classify(price_question, None, farmer)
    assert "market" in price.intents and price.slots.get("crop") == "soybean", (lang, price_question, price.intents)


SCHEME_NAMES = {
    "Drip and Sprinkler Subsidy (synthetic state scheme)": {"schemes"},
    "Crop insurance (PMFBY-style, synthetic)": {"schemes", "finance"},
    "Kisan Credit Card crop loan (synthetic terms)": {"schemes", "finance"},
}


@pytest.mark.parametrize("lang", LANGUAGES)
def test_scheme_eligibility_questions_reach_schemes_or_finance(lang):
    from kv_orchestrator.intent import classify

    question = _load(lang)["schemes.q"]
    for name, agents in SCHEME_NAMES.items():
        intents = set(classify(question.format(name=name), None, {"role": "farmer", "district": "Indore"}).intents)
        assert intents & agents, (lang, name, intents)
