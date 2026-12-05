"""Tests for reference tools: MSP, chemicals, dose limits, glossary, schemes."""

from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "services" / "data-service" / "app" / "tools" / "reference.py"


def _load():
    spec = importlib.util.spec_from_file_location("kv_tool_reference", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


reference = _load()


class _Cursor:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None


class _Conn:
    def __init__(self, *results):
        self.results = list(results)
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        rows = self.results.pop(0) if self.results else []
        return _Cursor(rows)


def _facts(result):
    return {f.key: f.value for f in result.facts}


def test_msp_flags_synthetic_values():
    conn = _Conn([
        ("soybean", "kharif 2026-27", Decimal("5400"), Decimal("5400"), "yes",
         "SYNTHETIC values for training only, not official MSP"),
    ])
    result = reference.get_msp(conn, commodity="soybean")
    facts = _facts(result)

    assert result.status == "ok"
    assert float(facts["msp_rs_per_quintal"]) == 5400.0
    assert facts["season"] == "kharif 2026-27"
    assert result.sources[0].file == "msp_procurement.csv"
    assert any("synthetic" in caveat.lower() for caveat in result.caveats)
    assert conn.calls[0][1] == ("soybean",)


def test_msp_not_listed():
    result = reference.get_msp(_Conn([]), commodity="saffron")
    assert result.status == "not_listed"


def test_chemical_resolves_alias_and_flags_banned():
    conn = _Conn(
        [("Endovane 35 EC",)],
        [("Endovane 35 EC", "insecticide", "banned", "endovane|lal dawa|लाल दवा", "")],
    )
    result = reference.get_chemical(conn, name="लाल दवा")
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["chemical"] == "Endovane 35 EC"
    assert facts["status"] == "banned"
    assert result.sources[0].file == "chemicals.csv"
    assert any("banned" in caveat for caveat in result.caveats)


def test_chemical_falls_back_to_glossary():
    conn = _Conn([], [], [("सुंडी", "hi", "sundi", "caterpillar / bollworm", "pest")])
    result = reference.get_chemical(conn, name="सुंडी")
    facts = _facts(result)

    assert result.status == "not_listed"
    assert facts["english"] == "caterpillar / bollworm"
    assert result.sources[0].file == "glossary.csv"


def test_dose_limit_resolves_alias_and_target():
    conn = _Conn(
        [("Quinathrin 25 EC",)],
        [("Quinathrin 25 EC", "soybean", "girdle beetle", Decimal("300"), "ml",
          Decimal("200"), 30, 2, 6)],
    )
    result = reference.get_dose_limit(conn, chemical="kwinathrin", crop="soybean", target="girdle beetle")
    facts = _facts(result)

    assert result.status == "ok"
    assert float(facts["max_dose_per_acre"]) == 300.0
    assert facts["pre_harvest_interval_days"] == 30
    assert result.sources[0].file == "dose_limits.csv"


def test_dose_limit_unknown_target_lists_options():
    conn = _Conn(
        [("Quinathrin 25 EC",)],
        [
            ("Quinathrin 25 EC", "soybean", "girdle beetle", Decimal("300"), "ml", Decimal("200"), 30, 2, 6),
            ("Quinathrin 25 EC", "soybean", "stem fly", Decimal("300"), "ml", Decimal("200"), 30, 2, 6),
        ],
    )
    result = reference.get_dose_limit(conn, chemical="Quinathrin 25 EC", crop="soybean", target="aphids")

    assert result.status == "not_listed"
    assert any("girdle beetle" in caveat for caveat in result.caveats)


def test_glossary_lookup_with_language_filter():
    conn = _Conn([("सुंडी", "hi", "sundi", "caterpillar / bollworm", "pest")])
    result = reference.glossary_lookup(conn, term="sundi", language="hi")
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["english"] == "caterpillar / bollworm"
    assert conn.calls[0][1] == ("sundi", "sundi", "hi")


def test_schemes_returns_current_documents():
    conn = _Conn([
        ("SCH-DRIP", "Drip Subsidy", "schemes", "knowledge/schemes/drip_2026.pdf", "old.pdf", "ALL"),
        ("SCH-KCC", "KCC", "finance", "knowledge/schemes/kcc.md", "", "ALL"),
    ])
    result = reference.get_schemes(conn)
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["scheme_count"] == 2
    assert facts["scheme:SCH-DRIP:current_document"] == "knowledge/schemes/drip_2026.pdf"
    assert facts["scheme:SCH-DRIP:superseded_documents"] == "old.pdf"
    assert result.sources[0].file == "schemes.csv"
