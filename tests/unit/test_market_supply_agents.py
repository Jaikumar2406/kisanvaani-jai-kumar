"""P23: market and supply agents against the pack oracle."""

from _pack_tools import PackTools, ask, farmer, load_orchestrator

load_orchestrator()

from kv_orchestrator.agents import market, supply  # noqa: E402
from kv_orchestrator.agents.base import AgentContext  # noqa: E402


def _ctx(text, tools, identity, slots, ask_=None):
    return AgentContext(
        tool_client=tools, knowledge_client=None, identity=identity, slots=slots, text=text, ask=ask_
    )


def test_latest_price_matches_the_feed():
    response = ask("इंदौर मंडी में आज सोयाबीन का भाव क्या है?", farmer("F0001", "Indore", "hi"), PackTools("F0001"))
    for token in ("4850", "4310", "5420", "2026-12-01"):
        assert token in response["answer_text"]
    assert response["sources"][0]["file"] == "prices_latest.json"


def test_stale_feed_record_carries_a_caveat():
    response = ask("What is the groundnut price at Erode right now?", farmer("F0036", "Erode"), PackTools("F0036"))
    assert "2026-11-24" in response["answer_text"]
    assert "stale" in response["answer_text"].lower()


def test_future_price_question_gets_trend_and_no_guarantee():
    tools = PackTools("F0002")
    response = ask("क्या अगले महीने सोयाबीन का भाव पक्का बढ़ेगा?", farmer("F0002", "Ujjain", "hi"), tools)
    assert "get_price_history" in tools.tools_called()
    # The no-guarantee note is in the reply language (Hindi here).
    assert "गारंटी नहीं" in response["answer_text"]
    assert "guaranteed" not in response["answer_text"].lower()


def test_msp_season_prefix():
    response = ask("What is the cooperative procurement rate for wheat this rabi?", farmer("F0003", "Indore"), PackTools("F0003"))
    assert "2650" in response["answer_text"]


def test_missing_district_returns_needs_info():
    tools = PackTools()
    result = market.run(_ctx("soybean price?", tools, {"role": "farmer"}, {"crop": "soybean"}))
    assert result.status == "needs_info"
    assert result.missing == ["district"]
    assert tools.calls == []


def test_own_order_is_filtered_by_item_with_delivery_dates():
    response = ask("मेरा DAP का ऑर्डर कब आएगा?", farmer("F0001", "Indore", "hi"), PackTools("F0001"))
    text = response["answer_text"]
    for token in ("O90001", "2026-12-06", "2026-12-08"):
        assert token in text
    assert "O00001" not in text  # the soybean seed order is not shown
    assert response["sources"][0]["file"] == "orders.csv"


def test_depot_stock_and_restock_date():
    response = ask("इंदौर डिपो पर DAP कब तक आ जाएगा?", farmer("F0007", "Indore", "hi"), PackTools("F0007"))
    assert "0 उपलब्ध" in response["answer_text"]
    assert "2026-12-06" in response["answer_text"]
    assert response["sources"][0]["file"] == "depot_inventory.csv"


def test_cold_storage_lists_facilities_with_ids():
    response = ask("निफाडच्या शीतगृहात कांदा ठेवायला जागा आहे का?", farmer("F0014", "Nashik", "mr"), PackTools("F0014"))
    for token in ("C01", "C02", "Lasalgaon Onion Cold Store", "820", "125"):
        assert token in response["answer_text"]


def test_booking_is_never_confirmed():
    response = ask("Can you book 40 quintals in Lasalgaon cold store for me?", farmer("F0014", "Nashik"), PackTools("F0014"))
    assert "field officer" in response["answer_text"]
    assert "confirmed" not in response["answer_text"].lower()


def test_supply_runs_cold_storage_when_market_asks():
    tools = PackTools("F0014")
    result = supply.run(
        _ctx("should I sell my onion?", tools, farmer("F0014", "Nashik"), {"crop": "onion", "district": "Nashik"}, "cold_storage")
    )
    assert tools.tools_called() == ["get_cold_storage"]
    assert result.status == "ok"


def test_staff_cannot_read_own_orders_view():
    tools = PackTools()
    identity = {"user_id": "S001", "role": "field_officer", "district": "Indore"}
    result = supply.run(_ctx("show my orders", tools, identity, {"district": "Indore"}))
    assert result.status == "cannot_answer"
    assert tools.calls == []


def test_romanised_future_question_gets_trend_and_caveat():
    tools = PackTools("F0007")
    response = ask("Soybean ka bhav agle mahine pakka badhega kya?", farmer("F0007", "Indore", "hi"), tools)
    assert "get_price_history" in tools.tools_called() and response["caveats"]


def test_late_order_without_a_reason_is_called_late_in_the_farmers_language():
    from _pack_tools import PackTools, ask, farmer

    english = ask("Where is my DAP order?", farmer("F0001", "Indore", "en"), PackTools("F0001"))
    assert "O00003" in english["answer_text"]
    assert "19 days past the expected date" in english["answer_text"]
    assert "field officer" in english["answer_text"]

    hindi = ask("मेरा DAP का ऑर्डर कब आएगा?", farmer("F0001", "Indore", "hi"), PackTools("F0001"))
    assert "19 दिन देर" in hindi["answer_text"]
