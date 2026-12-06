"""RAG search: filters current documents and refuses low-confidence hits."""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "services" / "rag-service" / "app"


def _load_rag():
    name = "kv_rag"
    if name in sys.modules:
        return
    spec = importlib.util.spec_from_file_location(
        name, APP_DIR / "__init__.py", submodule_search_locations=[str(APP_DIR)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)


_load_rag()
config = importlib.import_module("kv_rag.config")
search = importlib.import_module("kv_rag.search")

PAYLOAD = {
    "doc_id": "KB-SCH-DRIP-2026",
    "title": "Circular 2026/DRIP/11",
    "section": "Subsidy rates",
    "page": 2,
    "file_name": "drip_subsidy_circular_2026.pdf",
    "language": "en",
    "version": 2,
    "effective_from": "2026-10-01",
    "is_current": True,
    "text": "Drip subsidy is 60 percent for small farmers.",
}


class FakeEmbedder:
    def embed_query(self, text):
        return [0.1, 0.2, 0.3]


class FakeQdrant:
    def __init__(self, points):
        self.points = points
        self.kwargs = None

    def query_points(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(points=self.points)


def _point(score):
    return SimpleNamespace(score=score, payload=PAYLOAD)


def test_search_keeps_current_filter_and_returns_citation():
    client = FakeQdrant([_point(0.81)])
    result = search.search_chunks(
        client,
        config.Settings(rag_min_score=0.35),
        FakeEmbedder(),
        "drip subsidy",
    )
    assert result["status"] == "ok"
    assert result["results"][0]["citation"].startswith("Circular 2026/DRIP/11")
    assert "page 2" in result["results"][0]["citation"]
    keys = [condition.key for condition in client.kwargs["query_filter"].must]
    assert "is_current" in keys


def test_admin_history_search_can_include_superseded():
    client = FakeQdrant([_point(0.81)])
    search.search_chunks(
        client,
        config.Settings(rag_min_score=0.35),
        FakeEmbedder(),
        "drip subsidy 2025",
        include_superseded=True,
    )
    keys = [condition.key for condition in client.kwargs["query_filter"].must]
    assert "is_current" not in keys


def test_low_score_is_no_knowledge():
    client = FakeQdrant([_point(0.12)])
    result = search.search_chunks(
        client,
        config.Settings(rag_min_score=0.35),
        FakeEmbedder(),
        "turmeric price",
    )
    assert result["status"] == "no_knowledge"
    assert result["results"] == []
    assert result["best_score"] == 0.12
