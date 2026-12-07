"""Quoted document text in answers: the dataset disclaimer is not part of the answer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from _pack_tools import PackTools, ask, farmer, load_orchestrator

load_orchestrator()

from kv_orchestrator.composer import strip_boilerplate  # noqa: E402

DOCS = json.loads((Path(__file__).resolve().parents[2] / "eval" / "doc_texts.json").read_text(encoding="utf-8"))
DISCLAIMER_WORDS = ("synthetic", "not official", "fictional", "काल्पनिक", "सल्ला नाहीत", "सलाह नहीं")


@pytest.mark.parametrize("name", sorted(DOCS))
def test_no_document_keeps_its_disclaimer(name):
    text = strip_boilerplate(DOCS[name]).lower()
    assert not [word for word in DISCLAIMER_WORDS if word in text]


def test_stripping_keeps_the_content():
    text = strip_boilerplate(DOCS["kcc_loan_guide.md"]).strip()
    assert text.startswith("A short-term crop loan") and "7%" in text


def test_scheme_and_loan_answers_start_with_the_content():
    for question in ("What subsidy is available for drip irrigation?", "मेरा लोन कितना बाकी है और अगली किस्त कब है?"):
        answer = ask(question, farmer("F0001", "Indore", "en"), PackTools("F0001"))["answer_text"]
        assert "synthetic" not in answer.lower()
