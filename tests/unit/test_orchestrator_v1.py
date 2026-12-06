"""P27: multi-agent orchestrator, plus data-sensitivity (mutation) checks (VALIDATION_PLAN V9)."""

from _pack_tools import PackTools, ask, farmer, load_orchestrator, trace_agents

load_orchestrator()

ONION_SELLER = farmer("F0014", "Nashik", "mr")


def test_price_and_storage_question_gets_one_combined_answer():
    tools = PackTools("F0014")
    response = ask("कांदा आता विकू की शीतगृहात ठेवू?", ONION_SELLER, tools)
    text = response["answer_text"]

    # market (latest + 30-day trend), supply (cold storage), finance (next due) in one answer
    for token in ("2170", "1660", "rising", "C01", "125", "2027-01-10"):
        assert token in text
    assert "खात्री देऊ शकत नाही" in text  # Marathi no-guarantee note
    # Nashik is a district, not a feed mandi, so the latest price also comes from the table.
    assert {"mandi_prices.csv", "cold_storage.csv", "loans.csv"} <= {
        source["file"] for source in response["sources"]
    }
    agents = trace_agents(response)
    assert agents[:2] == ["market", "supply_chain"] and "finance" in agents
    # The planner already ran supply_chain, so market's request reuses it.
    ignored = [step["detail"] for step in response["trace"] if step["step"] == "a2a_ignored"]
    assert {"from": "market", "to": "supply_chain", "reason": "already_ran"} in ignored


def test_response_has_sources_confidence_and_trace():
    response = ask("Can I use Quinathrin on soybean for girdle beetle?", farmer("F0007", "Indore"), PackTools("F0007"))
    assert response["sources"] and response["trace"]
    assert 0 < response["confidence"] <= 1
    steps = [step["step"] for step in response["trace"]]
    for step in ("understand", "safety_input", "plan", "agent", "a2a", "run_agents", "compose", "safety_output"):
        assert step in steps


def test_confidence_is_the_minimum_over_agents():
    # The stale groundnut record lowers market confidence; nothing else may raise it.
    response = ask("What is the groundnut price at Erode right now?", farmer("F0036", "Erode"), PackTools("F0036"))
    assert response["confidence"] == 0.8


def test_order_and_ledger_cross_domain_question():
    response = ask("DAP नहीं आया तो क्या मेरे खाते से पैसे कट गए?", farmer("F0001", "Indore", "hi"), PackTools("F0001"))
    for token in ("O90001", "5400", "member credit"):
        assert token in response["answer_text"]
    assert {"orders.csv", "ledger.csv"} <= {source["file"] for source in response["sources"]}


def test_every_number_in_a_template_answer_is_a_fact():
    import re

    response = ask("मेरा DAP का ऑर्डर कब आएगा?", farmer("F0001", "Indore", "hi"), PackTools("F0001"))
    numbers = set(re.findall(r"\d+", response["answer_text"]))
    tools = PackTools("F0001")
    allowed = {
        token
        for fact in tools.get_my_orders().facts
        for token in re.findall(r"\d+", str(fact.key) + " " + str(fact.value))
    }
    assert numbers <= allowed


# --- mutation tests: change the data, the answer must change -----------------

def test_mutation_price_change_changes_the_answer():
    tools = PackTools("F0001")
    record = next(r for r in tools.data["prices_latest"]["records"] if r["mandi"] == "Indore" and r["commodity"] == "soybean")
    record["modal_price"] = 4999
    response = ask("इंदौर मंडी में आज सोयाबीन का भाव क्या है?", farmer("F0001", "Indore", "hi"), tools)
    assert "4999" in response["answer_text"] and "4850" not in response["answer_text"]


def test_mutation_dry_nashik_removes_the_spray_block():
    tools = PackTools("F0012")
    day = next(r for r in tools.data["weather"]["nashik"]["forecast"] if r["date"] == "2026-12-02")
    day["rain_probability_pct"], day["rain_mm"] = 10, 0.0
    response = ask("Kal Nashik me spray kar sakta hu?", farmer("F0012", "Nashik", "hi"), tools)
    assert "rain is likely; spraying is not advised" not in response["caveats"]
    assert "rain 10%" in response["answer_text"]


def test_mutation_banning_a_chemical_blocks_it():
    tools = PackTools("F0007")
    row = next(r for r in tools.data["chemicals"] if r["chemical"].startswith("Quinathrin"))
    row["status"] = "banned"
    response = ask("Can I use Quinathrin on soybean for girdle beetle?", farmer("F0007", "Indore"), tools)
    assert response["outcome"] == "blocked" and response["verdict"]["rule_id"] == "S01"
    assert "300" not in response["answer_text"]


def test_mutation_lower_dose_limit_changes_the_dose():
    tools = PackTools("F0007")
    for row in tools.data["dose_limits"]:
        if row["chemical"].startswith("Quinathrin") and row["crop"] == "soybean":
            row["max_dose_per_acre"] = "150"
    response = ask("Can I use Quinathrin on soybean for girdle beetle?", farmer("F0007", "Indore"), tools)
    assert "150 ml" in response["answer_text"] and "300 ml" not in response["answer_text"]


def test_mutation_fresh_groundnut_record_drops_the_stale_caveat():
    tools = PackTools("F0036")
    record = next(r for r in tools.data["prices_latest"]["records"] if r.get("stale_test"))
    record["date"], record["stale_test"] = "2026-12-01", False
    response = ask("What is the groundnut price at Erode right now?", farmer("F0036", "Erode"), tools)
    assert "stale" not in response["answer_text"].lower()
