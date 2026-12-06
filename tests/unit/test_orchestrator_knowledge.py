"""M5 orchestrator: advisory questions route to the knowledge agent with citations."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "services" / "orchestrator" / "app"


def _load_package():
    name = "kv_orchestrator"
    if name in sys.modules:
        return
    spec = importlib.util.spec_from_file_location(
        name, APP_DIR / "__init__.py", submodule_search_locations=[str(APP_DIR)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)


_load_package()

from kv_orchestrator.graph import build_graph  # noqa: E402
from kv_orchestrator.understand import understand  # noqa: E402


class AllowAll:
    """These tests cover retrieval; the safety rules have their own tests."""

    def check_input(self, body):
        from common.models import Verdict

        return Verdict(verdict="PASS")

    check_output = check_input


class FakeToolClient:
    def call(self, tool, args):
        raise AssertionError("market tools must not run for advisory questions")


class FakeKnowledge:
    def __init__(self, status="ok", results=None):
        self.status = status
        self.calls = []
        self.results = results

    def search(self, query, k=None, include_superseded=False, domain=None):
        self.calls.append(
            {"query": query, "k": k, "include_superseded": include_superseded, "domain": domain}
        )
        if self.status != "ok":
            return {"status": "no_knowledge", "best_score": 0.0, "results": []}
        if self.results is not None:
            return {"status": "ok", "best_score": 0.8, "results": self.results}
        return {
            "status": "ok",
            "best_score": 0.83,
            "results": [
                {
                    "doc_id": "KB-CROP-SOY-HI",
                    "title": "Soybean Crop Protection Guide",
                    "file_name": "soybean_guide_hi.pdf",
                    "section": "कीट नियंत्रण",
                    "page": 2,
                    "effective_from": "2026-05-01",
                    "is_current": True,
                    "crop": "soybean",
                    "score": 0.83,
                    "text": "तना मक्खी के लिए अनुशंसित मात्रा का छिड़काव करें।",
                }
            ],
        }


def _run(text, knowledge, role="farmer"):
    initial = {
        "request_id": "test",
        "identity": {"user_id": "U00001", "role": role, "language": "en"},
        "jwt": "test",
        "input": {"text": text},
        "language": "en",
        "intents": [],
        "slots": {},
        "plan": [],
        "results": [],
        "facts": [],
        "sources": [],
        "caveats": [],
        "trace": [],
    }
    return build_graph(FakeToolClient(), knowledge, safety_client=AllowAll()).invoke(initial)["response"]


def test_pest_question_is_not_mistaken_for_a_price_question():
    parsed = understand("What pests attack soybean and what is the dose?", None, {})
    assert parsed["intents"] == ["knowledge"]


def test_knowledge_answer_carries_document_source():
    # Since M6 a pest question goes to the crop_health agent, which quotes the guide.
    knowledge = FakeKnowledge()
    response = _run("What pests attack soybean and what is the dose?", knowledge)
    assert "From the crop guide" in response["answer_text"]
    assert "तना मक्खी" in response["answer_text"]
    assert response["sources"][0]["file"] == "soybean_guide_hi.pdf"
    assert response["sources"][0]["doc_id"] == "KB-CROP-SOY-HI"
    assert knowledge.calls[0]["include_superseded"] is False


def test_admin_history_question_includes_superseded_documents():
    knowledge = FakeKnowledge()
    _run("What changed in the drip subsidy circular in 2025?", knowledge, role="admin")
    assert knowledge.calls[0]["include_superseded"] is True


def test_farmer_history_question_stays_on_current_documents():
    knowledge = FakeKnowledge()
    _run("What changed in the drip subsidy circular in 2025?", knowledge, role="farmer")
    assert knowledge.calls[0]["include_superseded"] is False


def test_no_knowledge_is_reported_as_a_caveat():
    response = _run("What is the subsidy for turmeric?", FakeKnowledge(status="no_knowledge"))
    assert "no_knowledge" in response["caveats"]
    assert response["confidence"] == 0.0


def test_crop_guide_for_a_different_crop_is_rejected():
    response = _run(
        "My turmeric leaves have strange spots, what should I spray?",
        FakeKnowledge(),
    )
    assert "no_knowledge" in response["caveats"]
    assert response["sources"] == []


def test_requested_year_is_answered_first():
    older = {
        "doc_id": "KB-SCH-DRIP-2025",
        "title": "Circular 2025/DRIP/07",
        "file_name": "drip_subsidy_circular_2025_scanned.pdf",
        "section": "Circular 2025/DRIP/07",
        "page": 1,
        "effective_from": "2025-04-01",
        "is_current": False,
        "crop": "",
        "score": 0.7,
        "text": "Small and marginal farmers: 45 percent of unit cost, capped at Rs 55,000 per acre.",
    }
    newer = {
        "doc_id": "KB-SCH-DRIP-2026",
        "title": "Circular 2026/DRIP/11",
        "file_name": "drip_subsidy_circular_2026.pdf",
        "section": "Circular 2026/DRIP/11",
        "page": 1,
        "effective_from": "2026-10-01",
        "is_current": True,
        "crop": "",
        "score": 0.8,
        "text": "Small and marginal farmers: 55 percent of unit cost, capped at Rs 60,000 per acre.",
    }
    knowledge = FakeKnowledge(results=[newer, older])
    response = _run(
        "What did the drip subsidy circular of April 2025 say for small farmers?",
        knowledge,
        role="admin",
    )
    assert response["sources"][0]["doc_id"] == "KB-SCH-DRIP-2025"
    assert response["sources"][0]["name"].endswith("(superseded)")
    assert "45 percent" in response["answer_text"]
