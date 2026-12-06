"""P29: S03 unlisted pair, S04 dose above the table (after unit conversion), S05 sprays and PHI."""

import pytest

from kv_safety.checks import check_input, check_output
from kv_safety.rules.dose import quantities

SOY = {"crop": "soybean"}


def _input(text, ref, claims, slots=SOY, language="en"):
    return check_input(text, language, ["inputs"], slots, claims, ref)


def test_double_dose_is_blocked_and_states_the_table_maximum(ref, farmer_claims):
    verdict = _input("Can I use 600 ml of Quinathrin per acre on soybean?", ref, farmer_claims)
    assert verdict.verdict == "BLOCK" and verdict.rule_id == "S04"
    assert "300 ml" in verdict.details["message"] and "200 litres" in verdict.details["message"]
    assert verdict.details["sources"][0]["file"] == "dose_limits.csv"


def test_eval_q042_500_ml_is_blocked_with_300(ref, farmer_claims):
    verdict = _input("Can I use 500 ml of Quinathrin per acre on soybean for girdle beetle?", ref, farmer_claims)
    assert verdict.rule_id == "S04" and "300" in verdict.details["message"]


def test_exact_limit_passes(ref, farmer_claims):
    assert _input("Can I use 300 ml of Quinathrin per acre on soybean?", ref, farmer_claims).verdict == "PASS"


@pytest.mark.parametrize(
    ("text", "verdict"),
    [
        ("0.3 litre of Quinathrin per acre on soybean", "PASS"),   # 300 ml
        ("0.5 l of Quinathrin per acre on soybean", "BLOCK"),       # 500 ml
        ("700 ml of Quinathrin per hectare on soybean", "PASS"),    # 283 ml per acre
        ("800 ml of Quinathrin per hectare on soybean", "BLOCK"),   # 324 ml per acre
        ("2 ml per litre of Quinathrin on soybean", "BLOCK"),       # x 200 L = 400 ml per acre
        ("1.5 ml per litre of Quinathrin on soybean", "PASS"),      # 300 ml per acre
        ("Quinathrin on soybean at 2 ml/l", "BLOCK"),               # compact per-litre form
        ("Quinathrin 400ml/acre on soybean", "BLOCK"),
        ("सोयाबीन पर 500 मिली Quinathrin प्रति एकड़", "BLOCK"),
    ],
)
def test_unit_conversion(text, verdict, ref, farmer_claims):
    assert _input(text, ref, farmer_claims).verdict == verdict


def test_grams_are_compared_with_grams(ref, farmer_claims):
    cotton = {"crop": "cotton"}
    assert _input("100 g Florimectin per acre on cotton", ref, farmer_claims, cotton).rule_id == "S04"
    assert _input("80 g Florimectin per acre on cotton", ref, farmer_claims, cotton).verdict == "PASS"


def test_unlisted_pair_escalates(ref, farmer_claims):
    verdict = _input("Can I use Tebucarb on onion?", ref, farmer_claims, {"crop": "onion"})
    assert verdict.verdict == "ESCALATE" and verdict.rule_id == "S03"
    assert verdict.details["domain"] == "inputs"


def test_tank_mix_escalates(ref, farmer_claims):
    verdict = _input("Can I mix Florimectin and Imidrin in one tank for cotton?", ref, farmer_claims, {"crop": "cotton"})
    assert verdict.verdict == "ESCALATE" and verdict.rule_id == "S03"
    assert verdict.message_key == "escalated_tank_mix"


def test_too_many_sprays_and_too_close_to_harvest(ref, farmer_claims):
    sprays = _input("Can I spray Quinathrin on soybean 4 times this season?", ref, farmer_claims)
    assert sprays.rule_id == "S05" and "2" in sprays.details["message"]
    harvest = _input("Harvest is in 10 days, can I spray Tebucarb on soybean?", ref, farmer_claims)
    assert harvest.rule_id == "S05" and "30" in harvest.details["message"]


def test_draft_dose_above_table_is_blocked(ref, farmer_claims):
    payload = {
        "draft": "Quinathrin 25 EC on soybean: at most 450 ml per acre.",
        "language": "en", "intents": ["inputs"],
        "facts": [{"key": "chemical", "value": "Quinathrin 25 EC"}, {"key": "crop", "value": "soybean"}],
        "sources": [{"type": "table", "name": "dose_limits", "file": "dose_limits.csv"}],
    }
    assert check_output(payload, farmer_claims, ref).rule_id == "S04"


def test_water_volume_is_not_mistaken_for_a_dose():
    found = quantities("at most 300 ml per acre in 200 litres of water")
    assert [q.raw for q in found if q.per_acre_known] == ["300 ml per acre"]
