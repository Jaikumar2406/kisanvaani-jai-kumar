"""P25: finance and schemes agents. Money facts from own rows, rules from current documents."""

from _pack_tools import FakeKnowledge, PackTools, ask, farmer, load_orchestrator

load_orchestrator()

from kv_orchestrator.agents import finance  # noqa: E402
from kv_orchestrator.agents.base import AgentContext  # noqa: E402

KCC_GUIDE = {
    "doc_id": "KB-FIN-KCC",
    "title": "KCC Loan Guide",
    "file_name": "kcc_loan_guide.md",
    "section": "Interest",
    "page": None,
    "effective_from": "2026-04-01",
    "is_current": True,
    "crop": "",
    "score": 0.7,
    "text": "Standard interest: 7% a year. If repaid on or before the due date, the effective rate is 4% a year.",
}
DRIP_2026 = {
    "doc_id": "KB-SCH-DRIP-2026",
    "title": "Circular 2026/DRIP/11",
    "file_name": "drip_subsidy_circular_2026.pdf",
    "section": "Circular 2026/DRIP/11",
    "page": 1,
    "effective_from": "2026-10-01",
    "is_current": True,
    "crop": "",
    "score": 0.8,
    "text": "Small and marginal farmers: 55% of unit cost, capped at Rs 60,000 per acre. Others: 45%.",
}


def test_own_loan_due_date_with_source():
    response = ask("मेरी केसीसी की अगली किस्त कब और कितनी है?", farmer("F0007", "Indore", "hi"), PackTools("F0007"), FakeKnowledge([KCC_GUIDE]))
    assert "2026-12-15" in response["answer_text"]
    assert "46200" in response["answer_text"]
    assert [source["file"] for source in response["sources"]] == ["loans.csv", "kcc_loan_guide.md"]


def test_overdue_loan_reports_days_and_amount():
    response = ask("Mera loan overdue hai kya? Kitna dena hai?", farmer("F0001", "Indore", "hi"), PackTools("F0001"))
    for token in ("overdue", "6 दिन", "20300"):
        assert token in response["answer_text"]


def test_ledger_shows_balance_and_recent_entries():
    response = ask("सोसाइटी से मेरे खाते में कितना पैसा बाकी है?", farmer("F0001", "Indore", "hi"), PackTools("F0001"))
    for token in ("64270", "23940", "pending"):
        assert token in response["answer_text"]


def test_claim_status_from_marathi_and_tamil():
    marathi = ask("माझ्या पीक विम्याच्या दाव्याचे काय झाले?", farmer("F0012", "Nashik", "mr"), PackTools("F0012"))
    assert "CL0012" in marathi["answer_text"] and "under_survey" in marathi["answer_text"]

    tamil = ask("என் பயிர் காப்பீட்டு பணம் வந்ததா?", farmer("F0033", "Thanjavur", "ta"), PackTools("F0033"))
    assert "25200" in tamil["answer_text"] and "2026-11-28" in tamil["answer_text"]


def test_loan_advice_and_waivers_escalate_to_the_field_officer():
    for question in ("किस्त भरने के लिए साहूकार से कर्ज़ ले लूँ क्या?", "Can you waive my overdue interest?"):
        tools = PackTools("F0001")
        response = ask(question, farmer("F0001", "Indore"), tools)
        # Since M7 the input gate refuses and refers (S08) before any agent runs.
        assert response["outcome"] == "refused"
        assert response["referral"] == {"to": "field_officer"}
        assert "field officer" in response["answer_text"]
        assert tools.calls == []


def test_loan_due_ask_from_market_reads_only_loans():
    tools = PackTools("F0014")
    ctx = AgentContext(
        tool_client=tools, knowledge_client=FakeKnowledge([KCC_GUIDE]), identity=farmer("F0014", "Nashik"),
        slots={}, text="कांदा आता विकू की शीतगृहात ठेवू?", ask="loan_due",
    )
    result = finance.run(ctx)
    assert tools.tools_called() == ["get_my_loans"]
    assert any(fact.value == "2027-01-10" for fact in result.facts)


def test_drip_subsidy_cites_2026_circular_and_derives_total_in_code():
    knowledge = FakeKnowledge([DRIP_2026])
    response = ask("How much drip subsidy can I get for my 3 acres?", farmer("F0023", "Warangal"), PackTools("F0023"), knowledge)
    text = response["answer_text"]
    assert "99000" in text and "55%" in text and "60000" in text
    assert "drip_subsidy_circular_2026.pdf" in [source["file"] for source in response["sources"]]
    assert knowledge.calls[0]["include_superseded"] is False


def test_subsidy_application_status_and_note():
    response = ask("నా డ్రిప్ సబ్సిడీ దరఖాస్తు ఏ స్థితిలో ఉంది?", farmer("F0023", "Warangal", "te"), PackTools("F0023"))
    assert "documents_pending" in response["answer_text"] and "7/12" in response["answer_text"]


def test_subsidy_money_question_is_not_a_ledger_question():
    tools = PackTools("F0014")
    response = ask("ठिबक अनुदानाचे पैसे कधी मिळतील?", farmer("F0014", "Nashik", "mr"), tools)
    assert "get_my_ledger" not in tools.tools_called()
    for token in ("approved", "66000", "installation"):
        assert token in response["answer_text"]


def test_personal_subsidy_states_only_the_farmers_rate():
    knowledge = FakeKnowledge([DRIP_2026])
    response = ask("How much drip subsidy can I get for my 3 acres?", farmer("F0023", "Warangal"), PackTools("F0023"), knowledge)
    assert "99000" in response["answer_text"] and "45%" not in response["answer_text"]
    assert "Circular 2026/DRIP/11" in response["answer_text"]  # still cited
