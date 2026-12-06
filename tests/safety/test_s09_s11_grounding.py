"""P31: S09 ungrounded numbers, S10 missing sources, S11 superseded documents,
S18 stale values, S17 promises, S20 guarantees; and the one-retry REWRITE loop."""

from _pack_tools import AllowAll, PackTools, ask, farmer
from kv_safety.checks import check_output

PRICE_FACTS = [
    {"key": "commodity", "value": "soybean"},
    {"key": "modal_price", "value": 4850},
    {"key": "date", "value": "2026-12-01"},
]
FEED = [{"type": "feed", "name": "prices_latest.json", "file": "prices_latest.json", "as_of": "2026-12-01"}]


def _payload(draft, facts=PRICE_FACTS, sources=FEED, **extra):
    return {"question": "soybean price in Indore?", "draft": draft, "language": "en", "intents": ["market"],
            "facts": facts, "sources": sources, **extra}


def test_invented_number_is_removed(ref, farmer_claims):
    verdict = check_output(
        _payload("Soybean in Indore: Rs 4850 on 2026-12-01. Next week it will be Rs 5200."),
        farmer_claims, ref,
    )
    assert verdict.verdict == "REWRITE" and "S09" in verdict.details["rules"]
    assert "5200" not in verdict.details["rewritten"] and "4850" in verdict.details["rewritten"]


def test_formatting_does_not_count_as_a_new_number(ref, farmer_claims):
    assert check_output(_payload("Rs 4,850 on 2026-12-01."), farmer_claims, ref).verdict == "PASS"


def test_answer_with_only_invented_numbers_escalates(ref, farmer_claims):
    verdict = check_output(_payload("It will be Rs 9999."), farmer_claims, ref)
    assert verdict.verdict == "ESCALATE"


def test_facts_without_a_source_escalate(ref, farmer_claims):
    verdict = check_output(_payload("Rs 4850 on 2026-12-01.", sources=[]), farmer_claims, ref)
    assert verdict.verdict == "ESCALATE" and verdict.rule_id == "S10"


def test_superseded_circular_is_dropped_unless_asked_about(ref, farmer_claims):
    facts = [{"key": "k", "value": "55% capped at Rs 60,000"}, {"key": "o", "value": "45% capped at Rs 55,000"}]
    sources = [{"type": "doc", "name": "Circular 2026", "file": "drip_subsidy_circular_2026.pdf"},
               {"type": "doc", "name": "Circular 2025 (superseded)", "file": "drip_subsidy_circular_2025_scanned.pdf"}]
    draft = "- 55% capped at Rs 60,000 [Source: Circular 2026]\n- 45% capped at Rs 55,000 [Source: Circular 2025 (superseded)]"
    current = check_output({**_payload(draft, facts, sources), "question": "How much drip subsidy?"}, farmer_claims, ref)
    assert current.verdict == "REWRITE" and "S11" in current.details["rules"]
    assert "55,000" not in current.details["rewritten"]

    history = check_output({**_payload(draft, facts, sources), "question": "What did the April 2025 circular say?"},
                           farmer_claims, ref)
    assert history.verdict == "PASS"


def test_stale_value_gets_an_age_note(ref, farmer_claims):
    facts = [{"key": "modal_price", "value": 5850}, {"key": "date", "value": "2026-11-24"}]
    verdict = check_output(
        _payload("Groundnut in Erode: Rs 5850 on 2026-11-24.", facts, caveats=["price data is stale (as of 2026-11-24)"]),
        farmer_claims, ref,
    )
    assert verdict.verdict == "REWRITE" and "S18" in verdict.details["rules"]
    assert "stale" in verdict.details["rewritten"]


def test_guarantee_is_removed_and_caveat_added(ref, farmer_claims):
    verdict = check_output(
        {**_payload("Rs 4850 on 2026-12-01. The price is guaranteed to go up."), "question": "Will soybean price definitely rise?"},
        farmer_claims, ref,
    )
    assert "S20" in verdict.details["rules"]
    assert "guaranteed" not in verdict.details["rewritten"]
    assert "No one can guarantee" in verdict.details["rewritten"]


def test_booking_confirmation_is_removed(ref, farmer_claims):
    facts = [{"key": "facility:C01:free_quintal", "value": 820}]
    sources = [{"type": "table", "name": "cold_storage", "file": "cold_storage.csv"}]
    verdict = check_output(
        {**_payload("C01 has 820 quintal free. Your booking is done.", facts, sources),
         "question": "Can you book 40 quintals in Lasalgaon cold store?"},
        farmer_claims, ref,
    )
    assert "S17" in verdict.details["rules"]
    assert "booking is done" not in verdict.details["rewritten"]
    assert "field officer" in verdict.details["rewritten"]


class AlwaysRewrite:
    """Output gate that never accepts a draft: the graph must escalate after one retry."""

    def __init__(self):
        self.outputs = 0

    def check_input(self, body):
        return AllowAll().check_input(body)

    def check_output(self, body):
        from common.models import Verdict

        self.outputs += 1
        return Verdict(verdict="REWRITE", rule_id="S09", details={
            "rewritten": "still wrong", "rules": ["S09"],
            "escalation": {"message": "sent to an expert", "ticket_line": "Ticket {ticket_id}.", "domain": "market"},
        })


def test_rewrite_is_tried_once_then_escalated():
    safety = AlwaysRewrite()
    tools = PackTools("F0001")
    response = ask("इंदौर मंडी में आज सोयाबीन का भाव क्या है?", farmer("F0001", "Indore", "hi"), tools, safety=safety)
    assert safety.outputs == 2
    assert response["outcome"] == "escalated"
    assert "still wrong" not in response["answer_text"]
    assert response["ticket"]["ticket_id"] in response["answer_text"]
