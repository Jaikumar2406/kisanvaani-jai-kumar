"""Tests for the own-finance tools with fake connections."""

from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "services" / "data-service" / "app" / "tools" / "finance.py"
FIXED = date(2026, 12, 1)


def _load():
    spec = importlib.util.spec_from_file_location("kv_tool_finance", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


finance = _load()


class _Cursor:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return self._rows


class _Conn:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        return _Cursor(self.rows)


def _facts(result):
    return {f.key: f.value for f in result.facts}


def test_my_loans_due_and_overdue():
    conn = _Conn([("L0001", "KCC crop loan", Decimal("54000"), Decimal("40600"), Decimal("7.0"),
                   Decimal("4.0"), date(2026, 11, 25), Decimal("20300"), "overdue", 6,
                   "KrishiSathi Co-op Bank")])
    result = finance.get_my_loans(conn, farmer_id="F0001")
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["loan_count"] == 1
    assert facts["loan:L0001:status"] == "overdue"
    assert facts["loan:L0001:next_due_date"] == "2026-11-25"
    assert float(facts["loan:L0001:next_due_amount_rs"]) == 20300.0
    assert facts["loan:L0001:days_overdue"] == 6
    assert result.sources[0].file == "loans.csv"
    assert conn.calls[0][1] == ("F0001",)


def test_my_ledger_range_and_balance():
    conn = _Conn([
        ("T00002", date(2026, 11, 5), "input_purchase", Decimal("-2670"), "Urea 10 bags", "",
         Decimal("65730")),
        ("T00001", date(2026, 10, 28), "produce_payment", Decimal("68400"), "Soybean 15 q", "",
         Decimal("68400")),
    ])
    result = finance.get_my_ledger(conn, farmer_id="F0001", days=30, fixed_today=FIXED)
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["txn_count"] == 2
    assert float(facts["member_account_balance_rs"]) == 65730.0
    assert float(facts["txn:T00002:amount_rs"]) == -2670.0
    assert result.sources[0].file == "ledger.csv"
    assert conn.calls[0][1] == ("F0001", date(2026, 11, 1))


def test_my_claims_status_and_amounts():
    conn = _Conn([("CL0003", "Crop insurance", "soybean", "kharif 2026", Decimal("240000"),
                   date(2026, 9, 18), "dry spell", "paid", Decimal("50"), Decimal("120000"),
                   date(2026, 11, 21), "")])
    result = finance.get_my_claims(conn, farmer_id="F0003")
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["claim:CL0003:status"] == "paid"
    assert float(facts["claim:CL0003:approved_amount_rs"]) == 120000.0
    assert facts["claim:CL0003:paid_on"] == "2026-11-21"
    assert result.sources[0].file == "insurance_claims.csv"


def test_my_subsidies_documents_pending():
    conn = _Conn([("A0002", "SCH-DRIP", date(2026, 11, 18), Decimal("3.0"), "documents_pending",
                   None, None, "7/12 land record missing")])
    result = finance.get_my_subsidies(conn, farmer_id="F0023", status="documents_pending")
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["application:A0002:status"] == "documents_pending"
    assert facts["application:A0002:note"] == "7/12 land record missing"
    assert "application:A0002:subsidy_rs" not in facts
    assert conn.calls[0][1] == ("F0023", "documents_pending")


def test_finance_empty_results():
    assert finance.get_my_loans(_Conn([]), farmer_id="F0001").status == "empty"
    assert finance.get_my_ledger(_Conn([]), farmer_id="F0001", fixed_today=FIXED).status == "empty"
    assert finance.get_my_claims(_Conn([]), farmer_id="F0001").status == "empty"
    assert finance.get_my_subsidies(_Conn([]), farmer_id="F0001").status == "empty"
