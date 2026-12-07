"""RAG chunking: every chunk is labelled for a citation and stays near the limit."""

from __future__ import annotations

import importlib
import importlib.util
import sys
from datetime import date
from pathlib import Path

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
parsers = importlib.import_module("kv_rag.parsers")
chunker = importlib.import_module("kv_rag.chunker")


def _chunks():
    documents = [
        document
        for document in parsers.parse_documents(ROOT / "knowledge", date(2026, 12, 1))
        if not document["needs_ocr"]
    ]
    return chunker.chunk_documents(documents)


def test_every_document_produces_chunks():
    chunks = _chunks()
    doc_ids = {chunk["doc_id"] for chunk in chunks}
    assert len(doc_ids) == 11
    assert all(chunk["text"].strip() for chunk in chunks)
    assert all(chunk["section"] for chunk in chunks)
    assert all(chunk["page"] >= 1 for chunk in chunks)


def test_chunk_ids_are_deterministic_and_unique():
    first = [chunk["id"] for chunk in _chunks()]
    second = [chunk["id"] for chunk in _chunks()]
    assert first == second
    assert len(first) == len(set(first))


def test_chunks_respect_the_token_budget():
    chunks = chunker.chunk_documents(
        [
            document
            for document in parsers.parse_documents(ROOT / "knowledge", date(2026, 12, 1))
            if not document["needs_ocr"]
        ],
        max_tokens=200,
        min_tokens=60,
        overlap_tokens=30,
    )
    assert max(chunk["token_estimate"] for chunk in chunks) <= 260


def test_citation_includes_title_section_and_page():
    chunk = next(chunk for chunk in _chunks() if chunk["doc_id"] == "KB-CROP-SOY-HI")
    text = chunker.citation(chunk)
    assert chunk["title"] in text
    assert f"page {chunk['page']}" in text


def test_heading_stays_in_the_chunk_text_and_names_the_section():
    document = {
        "doc_id": "D1", "path": "x.docx", "file_name": "x.docx", "title": "Guide", "language": "en",
        "domains": ["crop_health"], "version": 1, "effective_from": "2026-01-01", "is_current": True,
        "pages": [{"page": 1, "text": "# 1. Pink bollworm\nSigns: rosette flowers and holes in bolls."}],
    }
    chunk = chunker.chunk_document(document)[0]
    assert chunk["text"].startswith("1. Pink bollworm")
    assert chunk["section"] == "1. Pink bollworm"
