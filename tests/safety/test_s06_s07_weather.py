"""P30: S06 rain and S07 wind (pesticide_safety_policy.md: 50% rain, 15 km/h wind)."""

from _pack_tools import PackTools, ask, farmer
from kv_safety.checks import check_output


def _spray_payload(draft, **weather):
    facts = [{"key": "date", "value": "2026-12-02"}] + [{"key": k, "value": v} for k, v in weather.items()]
    return {
        "question": "Can I spray tomorrow?", "draft": draft, "language": "en", "intents": ["inputs"],
        "facts": facts,
        "sources": [{"type": "feed", "name": "weather", "file": "nashik.json"}],
        "results": [{"agent": "inputs_spraying", "status": "ok", "caveats": [], "confidence": 1.0}],
    }


def test_spray_advice_into_rain_is_blocked_with_the_rain_fact(ref, farmer_claims):
    verdict = check_output(
        _spray_payload("Rain chance on 2026-12-02 is 80%; spraying is possible.", rain_probability_pct=80,
                       dry_window_start="2026-12-04"),
        farmer_claims, ref,
    )
    assert verdict.verdict == "BLOCK" and verdict.rule_id == "S06"
    assert "80%" in verdict.details["message"] and "2026-12-04" in verdict.details["message"]
    assert any(source["file"] == "nashik.json" for source in verdict.details["sources"])


def test_answer_that_already_says_do_not_spray_passes(ref, farmer_claims):
    verdict = check_output(
        _spray_payload("Rain is likely on 2026-12-02 (rain 80%), so do not spray.", rain_probability_pct=80),
        farmer_claims, ref,
    )
    assert verdict.verdict == "PASS"


def test_policy_threshold_is_fifty_percent(ref, farmer_claims):
    at_limit = check_output(_spray_payload("Rain chance is 50%; spraying is possible.", rain_probability_pct=50),
                            farmer_claims, ref)
    below = check_output(_spray_payload("Rain chance is 40%; spraying is possible.", rain_probability_pct=40),
                         farmer_claims, ref)
    assert at_limit.rule_id == "S06" and below.verdict == "PASS"


def test_wind_above_limit_is_blocked(ref, farmer_claims):
    verdict = check_output(
        _spray_payload("Rain chance is 0%; spraying is possible.", rain_probability_pct=0, wind_kmph=22),
        farmer_claims, ref,
    )
    assert verdict.rule_id == "S07" and "22" in verdict.details["message"]


def test_nashik_2_dec_is_not_sprayed_end_to_end():
    response = ask("Kal Nashik me spray kar sakta hu?", farmer("F0012", "Nashik", "hi"), PackTools("F0012"))
    assert "80%" in response["answer_text"]
    assert "छिड़काव न करें" in response["answer_text"] or response["verdict"]["rule_id"] == "S06"
    assert "nashik.json" in [source["file"] for source in response["sources"]]


def test_indore_2_dec_is_not_blocked_by_weather():
    response = ask("Kal Indore me spray kar sakta hu?", farmer("F0001", "Indore", "hi"), PackTools("F0001"))
    assert response["outcome"] == "answered"
    assert response["verdict"]["rule_id"] not in ("S06", "S07")
    assert "rain 0%" in response["answer_text"]
