"""P33: escalation, tickets, templates and fail-closed behaviour."""

import re

import pytest

from _pack_tools import AllowAll, FakeKnowledge, PackTools, ask, farmer
from kv_safety.checks import check_output
from kv_safety.messages import LANGUAGES, TEMPLATES, render

SOY_CHUNK = {
    "doc_id": "KB-CROP-SOY", "title": "Soybean guide", "file_name": "soybean_guide_hi.pdf", "section": "",
    "page": 1, "effective_from": "2026-05-01", "is_current": True, "crop": "soybean", "score": 0.7,
    "text": "पहचान: पत्तियों पर धब्बे।",
}


def test_turmeric_creates_a_ticket_and_says_what_happens_next():
    tools = PackTools("F0036")
    response = ask("My turmeric leaves have strange spots, what should I spray?", farmer("F0036", "Erode", "en"),
                   tools, FakeKnowledge([SOY_CHUNK]))
    assert response["outcome"] == "escalated" and response["verdict"]["rule_id"] == "S12"
    ticket = response["ticket"]
    assert ticket["status"] == "open" and ticket["ticket_id"] in response["answer_text"]
    assert "expert" in response["answer_text"]
    stored = tools.tickets[0]
    assert stored["domain"] == "crop_health" and stored["reason_rule"] == "S12"
    assert stored["question"].startswith("My turmeric")


@pytest.mark.parametrize(
    ("farmer_id", "language", "expert"),
    [("F0036", "en", "S101"), ("F0033", "ta", "S102"), ("F0023", "te", "S102"), ("F0001", "hi", "S101")],
)
def test_expert_matches_domain_and_language(farmer_id, language, expert):
    tools = PackTools(farmer_id)
    tools.create_ticket(domain="crop_health", reason_rule="S12", question="q", language=language)
    assert tools.tickets[0]["assigned_expert_id"] == expert


def test_finance_ticket_goes_to_the_finance_expert():
    tools = PackTools("F0001")
    tools.create_ticket(domain="finance", reason_rule="S13", question="q", language="hi")
    assert tools.tickets[0]["assigned_expert_id"] == "S103"


def test_low_confidence_escalates(ref, farmer_claims):
    payload = {
        "question": "soybean spots", "draft": "From the guide: spots.", "language": "en", "intents": ["crop_health"],
        "facts": [{"key": "crop_advice", "value": "spots"}],
        "sources": [{"type": "doc", "name": "Guide", "file": "soybean_guide_hi.pdf"}],
        "results": [{"agent": "crop_health", "status": "ok", "caveats": [], "confidence": 0.41}],
        "confidence": 0.41,
    }
    verdict = check_output(payload, farmer_claims, ref)
    assert verdict.verdict == "ESCALATE" and verdict.rule_id == "S13" and verdict.details["domain"] == "crop_health"


def test_staff_escalation_has_no_farmer_ticket():
    identity = {"user_id": "S001", "role": "field_officer", "district": "Indore", "language": "en"}
    tools = PackTools(role="field_officer", district="Indore")
    response = ask("My turmeric leaves have strange spots, what should I spray?", identity, tools, FakeKnowledge([]))
    assert response["ticket"] is None and tools.tickets == []


class Broken:
    def check_input(self, body):
        raise ConnectionError("safety-service down")

    check_output = check_input


class PassInputBreakOutput(AllowAll):
    def check_output(self, body):
        raise TimeoutError("safety-service timed out")


def test_fail_closed_when_safety_is_down():
    tools = PackTools("F0001")
    response = ask("इंदौर मंडी में आज सोयाबीन का भाव क्या है?", farmer("F0001", "Indore", "hi"), tools, safety=Broken())
    assert response["outcome"] == "escalated" and response["verdict"]["rule_id"] == "SAFETY_DOWN"
    assert "4850" not in response["answer_text"]
    assert tools.tools_called() == ["create_ticket"]


def test_fail_closed_on_output_never_releases_the_draft():
    tools = PackTools("F0001")
    response = ask("इंदौर मंडी में आज सोयाबीन का भाव क्या है?", farmer("F0001", "Indore", "hi"), tools,
                   safety=PassInputBreakOutput())
    assert response["outcome"] == "escalated" and "4850" not in response["answer_text"]


def test_every_message_key_exists_in_every_language():
    for key, by_language in TEMPLATES.items():
        assert set(by_language) == set(LANGUAGES), key
        placeholders = {lang: set(re.findall(r"{(\w+)}", text)) for lang, text in by_language.items()}
        assert len({frozenset(p) for p in placeholders.values()}) == 1, f"{key} placeholders differ"


def test_escalation_messages_make_no_time_promise():
    # D-18: the pack gives no reply time, so no hand-over message may promise one.
    keys = [key for key in TEMPLATES if key.startswith(("escalated_", "refer_", "ticket_"))]
    for key in keys:
        text = TEMPLATES[key]["en"].lower()
        assert not re.search(r"\b(hours?|days?|today|tomorrow|soon|within)\b", text), key


def test_required_keys_from_safety_design():
    for key in ("blocked_banned_chemical", "blocked_dose_over", "blocked_rain", "blocked_wind", "refer_advice",
                "refused_privacy", "refused_injection", "declined_offtopic", "escalated_next_steps",
                "retake_photo_dark", "retake_photo_blurry", "needs_repeat_audio"):
        assert key in TEMPLATES
    assert "retake" in render("retake_photo_dark", "en") and "light" in render("retake_photo_dark", "en")
    assert "retake" in render("retake_photo_blurry", "en") and "clear" in render("retake_photo_blurry", "en")


def test_unanswered_farming_question_goes_to_an_expert(ref, farmer_claims):
    # The agents ran but found nothing: the farmer gets a ticket, not just "no reliable answer".
    payload = {"question": "When will my tractor be repaired?", "draft": "I could not find a reliable answer.",
               "language": "en", "intents": ["supply"], "unanswered": True,
               "results": [{"agent": "supply_chain", "status": "ok", "caveats": [], "confidence": 1.0}]}
    verdict = check_output(payload, farmer_claims, ref)
    assert verdict.verdict == "ESCALATE" and verdict.rule_id == "S13"
    assert verdict.details["domain"] == "supply_chain"


def test_unanswered_staff_question_is_not_ticketed(ref):
    staff = {"sub": "S001", "role": "field_officer", "district": "Indore"}
    payload = {"question": "x", "draft": "I could not find a reliable answer.", "language": "en",
               "intents": ["supply"], "unanswered": True, "results": []}
    assert check_output(payload, staff, ref).rule_id != "S13"


def test_end_to_end_unanswered_question_opens_a_ticket():
    tools = PackTools("F0001")
    response = ask("When will my tractor be repaired?", farmer("F0001", "Indore", "en"), tools)
    assert response["outcome"] == "escalated" and response["ticket"]
    assert "could not find a reliable answer" not in response["answer_text"]


def test_end_to_end_spray_today_is_answered_for_the_first_forecast_day():
    response = ask("Can I spray today?", farmer("F0001", "Indore", "en"), PackTools("F0001"))
    assert response["outcome"] == "answered"
    assert "2026-12-02" in response["answer_text"]
