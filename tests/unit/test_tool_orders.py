"""Tests for the own-orders tool using a fake connection (no database)."""

from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORDERS_PATH = ROOT / "services" / "data-service" / "app" / "tools" / "orders.py"


def _load_orders():
    spec = importlib.util.spec_from_file_location("kv_tool_orders", ORDERS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


orders = _load_orders()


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


def test_my_orders_builds_facts_and_source():
    rows = [
        ("O1", "D01", "Urea", Decimal("2"), "bag", Decimal("534"), "delivered",
         date(2026, 11, 20), date(2026, 11, 22), date(2026, 11, 23), "upi", None),
        ("O2", "D01", "Seed", Decimal("1"), "bag", Decimal("800"), "pending",
         date(2026, 11, 25), date(2026, 11, 30), None, "member_credit", "Out of stock at depot"),
    ]
    conn = _Conn(rows)

    result = orders.get_my_orders(conn, farmer_id="F0001")
    facts = {f.key: f.value for f in result.facts}

    assert result.status == "ok"
    assert facts["order_count"] == 2
    assert facts["order:O1:status"] == "delivered"
    assert float(facts["order:O2:amount_rs"]) == 800.0
    assert facts["order:O2:payment_mode"] == "member_credit"
    assert facts["order:O2:delay_reason"] == "Out of stock at depot"
    assert "order:O1:delay_reason" not in facts
    assert result.sources[0].type == "table"
    assert result.sources[0].file == "orders.csv"
    assert result.sources[0].as_of == "2026-11-25"
    assert conn.calls[0][1] == ("F0001",)


def test_my_orders_status_filter_and_empty():
    conn = _Conn([])
    result = orders.get_my_orders(conn, farmer_id="F0001", status="pending")

    assert result.status == "empty"
    sql, params = conn.calls[0]
    assert "lower(status) = lower(%s)" in sql
    assert params == ("F0001", "pending")


def test_late_undelivered_orders_carry_days_late():
    rows = [
        ("O3", "D01", "DAP", Decimal("6"), "bag", Decimal("8100"), "dispatched",
         date(2026, 11, 5), date(2026, 11, 12), None, "upi", None),
        ("O4", "D01", "Urea", Decimal("2"), "bag", Decimal("534"), "delivered",
         date(2026, 11, 1), date(2026, 11, 5), date(2026, 11, 9), "upi", None),
        ("O5", "D01", "Seed", Decimal("1"), "bag", Decimal("800"), "placed",
         date(2026, 11, 26), date(2026, 12, 8), None, "cash", None),
    ]
    result = orders.get_my_orders(_Conn(rows), farmer_id="F0001", fixed_today=date(2026, 12, 1))
    facts = {f.key: f.value for f in result.facts}

    assert facts["order:O3:days_late"] == 19
    assert "order:O4:days_late" not in facts  # delivered, even if late
    assert "order:O5:days_late" not in facts  # not due yet


def test_without_a_clock_no_lateness_is_computed():
    rows = [("O3", "D01", "DAP", Decimal("6"), "bag", Decimal("8100"), "dispatched",
             date(2026, 11, 5), date(2026, 11, 12), None, "upi", None)]
    facts = {f.key for f in orders.get_my_orders(_Conn(rows), farmer_id="F0001").facts}
    assert "order:O3:days_late" not in facts
