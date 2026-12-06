"""RAG parsing: manifest-driven metadata, text extraction and document freshness."""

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


def _documents():
    return parsers.parse_documents(ROOT / "knowledge", date(2026, 12, 1))


def test_reads_every_manifest_document():
    documents = _documents()
    assert len(documents) == 12
    assert {document["doc_id"] for document in documents} >= {
        "KB-CROP-SOY-HI",
        "KB-SCH-DRIP-2025",
        "KB-SCH-DRIP-2026",
    }


def test_flags_only_the_scanned_circular_for_ocr():
    scanned = [document["doc_id"] for document in _documents() if document["needs_ocr"]]
    assert scanned == ["KB-SCH-DRIP-2025"]


def test_superseded_circular_is_not_current():
    by_id = {document["doc_id"]: document for document in _documents()}
    assert by_id["KB-SCH-DRIP-2026"]["is_current"] is True
    assert by_id["KB-SCH-DRIP-2025"]["is_current"] is False


def test_hindi_pdf_text_is_readable():
    by_id = {document["doc_id"]: document for document in _documents()}
    text = by_id["KB-CROP-SOY-HI"]["pages"][0]["text"]
    assert "सोयाबीन" in text


def test_docx_headings_become_section_markers():
    by_id = {document["doc_id"]: document for document in _documents()}
    text = by_id["KB-CROP-COT-EN"]["pages"][0]["text"]
    assert "# " in text


def test_manifest_title_is_used_when_front_matter_is_absent():
    by_id = {document["doc_id"]: document for document in _documents()}
    assert "सोयाबीन" in by_id["KB-CROP-SOY-HI"]["title"]
