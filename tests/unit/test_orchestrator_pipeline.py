"""M3 orchestrator: understand/plan/compose and the LangGraph pipeline (fake tools)."""

import importlib.util
import sys
from pathlib import Path

from common.models import Fact, Source, ToolResult

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "services" / "orchestrator" / "app"


def _load_package():
    name = "kv_orchestrator"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(
        name, APP_DIR / "__init__.py", submodule_search_locations=[str(APP_DIR)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_load_package()

from kv_orchestrator.composer import compose  # noqa: E402
from kv_orchestrator.graph import build_graph  # noqa: E402
from kv_orchestrator.plan import plan_agents  # noqa: E402
from kv_orchestrator.understand import understand  # noqa: E402


class AllowAll:
    """These tests cover the M3 agents; the safety rules have their own tests."""

    def check_input(self, body):
        from common.models import Verdict

        return Verdict(verdict="PASS")

    check_output = check_input


ALLOW = AllowAll()


class FakeToolClient:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def call(self, tool, args):
        self.calls.append((tool, args))
        return self.result


PRICE_RESULT = ToolResult(
    status="ok",
    facts=[
        Fact(key="commodity", value="soybean"),
        Fact(key="district", value="Indore"),
        Fact(key="modal_price", value=4850, unit="Rs/quintal"),
        Fact(key="min_price", value=4310, unit="Rs/quintal"),
        Fact(key="max_price", value=5420, unit="Rs/quintal"),
        Fact(key="date", value="2026-12-01"),
    ],
    sources=[Source(type="feed", name="prices_latest.json", file="prices_latest.json", as_of="2026-12-01")],
)

ORDERS_RESULT = ToolResult(
    status="ok",
    facts=[
        Fact(key="order_count", value=2),
        Fact(key="order:O00046:item", value="DAP fertiliser"),
        Fact(key="order:O00046:status", value="pending"),
        Fact(key="order:O00046:amount_rs", value=1350),
        Fact(key="order:O00046:ordered_on", value="2026-11-28"),
        Fact(key="order:O00065:item", value="soybean seed"),
        Fact(key="order:O00065:status", value="delivered"),
        Fact(key="order:O00065:amount_rs", value=2400),
        Fact(key="order:O00065:ordered_on", value="2026-11-20"),
    ],
    sources=[Source(type="table", name="orders", file="orders.csv", as_of="2026-12-01")],
)


def _state(text, identity=None, hint=None):
    return {
        "request_id": "test",
        "identity": identity
        or {"user_id": "F0001", "role": "farmer", "district": "Indore", "language": "hi"},
        "input": {"mode": "text", "text": text, "language_hint": hint},
        "trace": [],
    }


def test_understand_extracts_market_intent_and_slots():
    parsed = understand("Soybean ka bhav Indore mandi mein?", None, {"language": "hi"})
    assert parsed["intents"] == ["market"]
    assert parsed["slots"]["commodity"] == "soybean"
    assert parsed["slots"]["district"] == "Indore"
    assert parsed["language"] == "hi"


def test_understand_replies_in_english_for_plain_english():
    parsed = understand(
        "What is the wheat price in Ujjain?", None, {"language": "hi", "district": "Indore"}
    )
    assert parsed["language"] == "en"
    assert parsed["slots"]["commodity"] == "wheat"
    assert parsed["slots"]["district"] == "Ujjain"


def test_understand_reads_devanagari_and_defaults_district():
    parsed = understand("मेरे ऑर्डर कहाँ हैं?", None, {"language": "hi", "district": "Ujjain"})
    assert parsed["intents"] == ["supply_chain"]
    assert parsed["slots"]["district"] == "Ujjain"
    assert parsed["language"] == "hi"


def test_plan_dedupes_agents():
    assert plan_agents(["market", "unknown"]) == ["market"]
    assert plan_agents(["supply_chain", "market", "supply_chain"]) == ["supply_chain", "market"]


def test_composer_market_answer_uses_facts():
    state = {
        "language": "en",
        "intents": ["market"],
        "facts": PRICE_RESULT.facts,
        "results": [],
    }
    text = compose(state)
    assert "4850" in text
    assert "4310" in text and "5420" in text
    assert "2026-12-01" in text


def test_graph_market_pipeline_returns_answer_with_source():
    tool = FakeToolClient(PRICE_RESULT)
    final = build_graph(tool, safety_client=ALLOW).invoke(_state("Soybean ka bhav Indore mandi mein?"))
    response = final["response"]

    assert response["outcome"] == "answered"
    assert "4850" in response["answer_text"]
    assert response["sources"][0]["name"] == "prices_latest.json"
    assert [call[0] for call in tool.calls] == ["get_latest_price"]


def test_graph_orders_pipeline_lists_own_orders():
    tool = FakeToolClient(ORDERS_RESULT)
    final = build_graph(tool, safety_client=ALLOW).invoke(_state("मेरे ऑर्डर कहाँ हैं?"))
    response = final["response"]

    assert response["outcome"] == "answered"
    assert "O00046" in response["answer_text"] or "O00065" in response["answer_text"]
    assert response["sources"][0]["file"] == "orders.csv"


def test_graph_asks_for_missing_district():
    tool = FakeToolClient(PRICE_RESULT)
    identity = {"user_id": "F9000", "role": "farmer", "district": None, "language": "en"}
    final = build_graph(tool, safety_client=ALLOW).invoke(_state("What is the soybean price?", identity))
    response = final["response"]

    assert "district" in response["answer_text"].lower()
    assert response["needs_info"] == ["district"]
    assert tool.calls == []


def test_graph_refuses_own_orders_for_staff():
    tool = FakeToolClient(ORDERS_RESULT)
    identity = {"user_id": "S001", "role": "field_officer", "district": "Indore", "language": "en"}
    final = build_graph(tool, safety_client=ALLOW).invoke(_state("Show my orders", identity))
    response = final["response"]

    assert response["outcome"] == "answered"
    assert any("farmers" in caveat for caveat in response["caveats"])
    assert tool.calls == []
