"""Tests for supply-chain tools with fake connections."""

from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "services" / "data-service" / "app" / "tools" / "supply.py"


def _load():
    spec = importlib.util.spec_from_file_location("kv_tool_supply", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


supply = _load()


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


def test_depot_by_district():
    conn = _Conn([("D01", "KrishiSathi Depot Indore", "Madhya Pradesh", "Indore",
                   "Sanwer|Depalpur", "+91 7100000001", "Mon-Sat 08:00-17:00")])
    result = supply.get_depot(conn, district="Indore")
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["depot_count"] == 1
    assert facts["depot:D01:villages_served"] == "Sanwer|Depalpur"
    assert result.sources[0].file == "depots.csv"
    assert conn.calls[0][1] == ("Indore",)


def test_depot_stock_filters_district_and_flags_out_of_stock():
    conn = _Conn([
        ("D01", "Depot Indore", "Indore", "I02", "DAP 50 kg bag", "bag",
         Decimal("0"), Decimal("1350"), date(2026, 12, 6), "2026-12-01T18:00:00+05:30"),
        ("D01", "Depot Indore", "Indore", "I01", "Urea 45 kg bag", "bag",
         Decimal("340"), Decimal("267"), None, "2026-12-01T18:00:00+05:30"),
    ])
    result = supply.get_depot_stock(conn, item="bag", district="Indore")
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["stock_count"] == 2
    assert float(facts["stock:D01:I02:qty_available"]) == 0.0
    assert facts["stock:D01:I02:next_restock_date"] == "2026-12-06"
    assert result.sources[0].file == "depot_inventory.csv"
    assert conn.calls[0][1] == ("bag", "bag", "Indore")
    assert any("out of stock" in caveat.lower() for caveat in result.caveats)


def test_cold_storage_capacity_and_rate():
    conn = _Conn([("C01", "Lasalgaon Onion Cold Store", "Lasalgaon", Decimal("5000"),
                   Decimal("820"), Decimal("125"), "onion", Decimal("10"),
                   "2026-12-01T18:00:00+05:30")])
    result = supply.get_cold_storage(conn, crop="onion", district="Nashik")
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["facility_count"] == 1
    assert float(facts["facility:C01:free_quintal"]) == 820.0
    assert float(facts["facility:C01:rate_rs_per_quintal_per_month"]) == 125.0
    assert result.sources[0].file == "cold_storage.csv"


def test_cold_storage_full_flagged():
    conn = _Conn([("C02", "Niphad", "Niphad", Decimal("3000"), Decimal("0"), Decimal("115"),
                   "onion", Decimal("10"), "2026-12-01T18:00:00+05:30")])
    result = supply.get_cold_storage(conn, crop="onion", district="Nashik")
    assert any("no free capacity" in caveat.lower() for caveat in result.caveats)


def test_my_bookings_status_and_source():
    conn = _Conn([("B0001", "C01", "onion", Decimal("40"), date(2026, 10, 15),
                   date(2027, 1, 15), "active", Decimal("15000"))])
    result = supply.get_my_bookings(conn, farmer_id="F0014", status="active")
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["booking_count"] == 1
    assert facts["booking:B0001:commodity"] == "onion"
    assert float(facts["booking:B0001:amount_due_rs"]) == 15000.0
    assert result.sources[0].file == "storage_bookings.csv"
    assert conn.calls[0][1] == ("F0014", "active")


def test_my_bookings_empty():
    result = supply.get_my_bookings(_Conn([]), farmer_id="F0001")
    assert result.status == "empty"
