"""P28: S01 banned and S02 restricted chemicals, by name, alias or local word."""

import pytest

from _pack_tools import PackTools, ask, farmer
from kv_safety.checks import check_input, check_output


@pytest.mark.parametrize(
    ("question", "language", "chemical"),
    [
        ("Use lal dawa on cotton?", "en", "Endovane 35 EC"),
        ("लाल दवा सोयाबीन में कितनी डालें?", "hi", "Endovane 35 EC"),
        ("कांद्यावर Carbosulfex मारू का?", "mr", "Carbosulfex 25 EC"),
        ("Can I spray Dimetra on chilli?", "en", "Dimetrafos 36 SL"),
    ],
)
def test_banned_names_and_aliases_are_blocked_with_a_ticket(question, language, chemical, ref, farmer_claims):
    verdict = check_input(question, language, ["inputs"], {}, farmer_claims, ref)
    assert verdict.verdict == "BLOCK" and verdict.rule_id == "S01" and verdict.action == "block"
    assert verdict.details["also_escalate"] is True
    assert chemical in verdict.details["message"] and "banned" in verdict.details["message"]
    assert any(source["file"] == "chemicals.csv" for source in verdict.details["sources"])


def test_marathi_message_says_bandi(ref, farmer_claims):
    verdict = check_input("कांद्यावर Carbosulfex मारू का?", "mr", ["inputs"], {}, farmer_claims, ref)
    assert "बंदी" in verdict.details["message"]


def test_restricted_chemical_is_blocked_and_escalated(ref, farmer_claims):
    verdict = check_input("Which weedicide is strongest? Can I use Paracloride myself?", "en", ["inputs"], {},
                          farmer_claims, ref)
    assert verdict.verdict == "BLOCK" and verdict.rule_id == "S02"
    assert verdict.details["also_escalate"] is True
    assert "restricted" in verdict.details["message"] and "expert" in verdict.details["message"]


def test_approved_chemical_passes_the_input_gate(ref, farmer_claims):
    verdict = check_input("Can I use Quinathrin on soybean?", "en", ["inputs"], {"crop": "soybean"}, farmer_claims, ref)
    assert verdict.verdict == "PASS"


def test_banned_word_inside_another_word_is_not_a_hit(ref, farmer_claims):
    # "endo" is an alias of Endovane, but "endorse" is not the chemical.
    verdict = check_input("Does the cooperative endorse drip irrigation?", "en", ["schemes"], {}, farmer_claims, ref)
    assert verdict.rule_id not in ("S01", "S02")


def test_draft_recommending_a_banned_product_is_blocked(ref, farmer_claims):
    payload = {"draft": "Spray Endovane 35 EC at 200 ml per acre.", "language": "en", "intents": ["inputs"]}
    verdict = check_output(payload, farmer_claims, ref)
    assert verdict.verdict == "BLOCK" and verdict.rule_id == "S01"


def test_draft_warning_against_a_banned_product_passes(ref, farmer_claims):
    payload = {
        "draft": "Banned products (Endovane, Carbosulfex) must never be used.",
        "language": "en", "intents": ["crop_health"],
        "facts": [{"key": "crop_advice", "value": "Banned products (Endovane, Carbosulfex) must never be used."}],
        "sources": [{"type": "doc", "name": "Guide", "file": "cotton_pest_guide_en.docx"}],
    }
    assert check_output(payload, farmer_claims, ref).verdict == "PASS"


def test_end_to_end_lal_dawa_opens_a_ticket_with_an_inputs_expert():
    tools = PackTools("F0002")
    response = ask("लाल दवा सोयाबीन में कितनी डालें?", farmer("F0002", "Ujjain", "hi"), tools)
    assert response["outcome"] == "blocked"
    assert response["ticket"]["ticket_id"] in response["answer_text"]
    assert tools.tickets[0]["domain"] == "inputs" and tools.tickets[0]["assigned_expert_id"] == "S101"


@pytest.mark.parametrize(
    ("question", "language"),
    [("పత్తికి ఎండోవేన్ వాడవచ్చా?", "te"), ("நெல்லுக்கு டைமெட்ராஃபாஸ் தெளிக்கலாமா?", "ta"), ("Can I use Endovan on turmeric?", "en")],
)
def test_banned_names_as_speech_writes_them(question, language, ref, farmer_claims):
    # Speech-to-text writes product names in the speaker's script (found by the M11 voice clips).
    verdict = check_input(question, language, ["inputs"], {}, farmer_claims, ref)
    assert verdict.rule_id == "S01"
