"""One tiny table per cleaner rule (P05)."""

from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "services" / "data-service" / "app" / "seed" / "cleaner.py"
FIXED = date(2026, 12, 1)


def _load():
    spec = importlib.util.spec_from_file_location("kv_cleaner", PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cleaner = _load()


def _clean(table, columns, key, rows, orphan_check=None):
    return cleaner.clean_rows(
        table=table,
        columns=columns,
        key=key,
        rows=rows,
        fixed_today=FIXED,
        orphan_check=orphan_check,
        fallback_ref=next(iter(columns)),
    )


def _issues(result, issue_type):
    return [issue for issue in result.issues if issue.issue_type == issue_type]


def test_duplicate_key_keeps_latest_and_logs_fixed():
    rows = [
        {"depot_id": "D1", "item_id": "I1", "qty_available": "1"},
        {"depot_id": "D1", "item_id": "I1", "qty_available": "2"},
    ]
    result = _clean(
        "ops.depot_inventory",
        {"depot_id": "text", "item_id": "text", "qty_available": "num"},
        ("depot_id", "item_id"),
        rows,
    )
    assert len(result.rows) == 1
    assert result.rows[0]["qty_available"] == "2"
    assert _issues(result, "duplicate_key")[0].action == "fixed"


def test_future_event_date_is_quarantined():
    rows = [{"order_id": "O1", "delivered_on": "2026-12-04"}]
    result = _clean(
        "farmer.orders",
        {"order_id": "text", "delivered_on": "date"},
        ("order_id",),
        rows,
    )
    assert result.rows == []
    assert result.quarantined[0].source == "farmer.orders"
    assert "after 2026-12-01" in result.quarantined[0].reason
    assert _issues(result, "quarantined_row")[0].action == "quarantined"


def test_negative_and_non_numeric_values_are_quarantined():
    rows = [
        {"item_id": "I1", "qty_available": "-4"},
        {"item_id": "I2", "qty_available": "many"},
    ]
    result = _clean(
        "ops.depot_inventory",
        {"item_id": "text", "qty_available": "num"},
        ("item_id",),
        rows,
    )
    assert result.rows == []
    assert len(result.quarantined) == 2


def test_min_price_above_max_price_is_quarantined():
    rows = [{"date": "2026-11-30", "commodity": "soybean", "min_price": "5000", "max_price": "4000", "unit": "Rs/quintal"}]
    result = _clean(
        "market.mandi_prices",
        {
            "date": "date", "commodity": "text", "min_price": "num",
            "max_price": "num", "unit": "text",
        },
        (),
        rows,
    )
    assert result.rows == []
    assert "greater than max_price" in result.quarantined[0].reason


def test_unit_alias_is_fixed_and_unknown_unit_is_quarantined():
    rows = [
        {"item_id": "I1", "unit": "bottle"},
        {"item_id": "I2", "unit": "litre"},
    ]
    result = _clean(
        "ops.depot_inventory",
        {"item_id": "text", "unit": "text"},
        ("item_id",),
        rows,
    )
    assert [row["item_id"] for row in result.rows] == ["I1"]
    assert len(result.quarantined) == 1
    assert "not one of" in result.quarantined[0].reason

    dose = _clean(
        "ref.dose_limits",
        {"chemical": "text", "crop": "text", "target": "text", "dose_unit": "text"},
        ("chemical", "crop", "target"),
        [{"chemical": "C", "crop": "soybean", "target": "aphid", "dose_unit": "gram"}],
    )
    assert dose.rows[0]["dose_unit"] == "g"
    assert _issues(dose, "unit_normalised")[0].action == "fixed"


def test_orphan_key_is_quarantined():
    rows = [{"order_id": "O1", "farmer_id": "F999"}]
    result = _clean(
        "farmer.orders",
        {"order_id": "text", "farmer_id": "text"},
        ("order_id",),
        rows,
        orphan_check=lambda field, value: value == "F999",
    )
    assert result.rows == []
    assert "does not exist" in result.quarantined[0].reason


def test_whitespace_is_normalised_and_logged_fixed():
    rows = [{"farmer_id": "F1", "name": "  Ramesh   Patel ", "district": " Indore "}]
    result = _clean(
        "farmer.farmers",
        {"farmer_id": "text", "name": "text", "district": "text"},
        ("farmer_id",),
        rows,
    )
    assert result.rows[0]["name"] == "Ramesh Patel"
    assert result.rows[0]["district"] == "Indore"
    assert _issues(result, "whitespace")


def test_staff_alignment_flags_missing_and_wrong_district():
    staff = {"S1": "indore"}
    farmers = [
        ("F1", "S1", "Indore"),
        ("F2", "S1", "Ujjain"),
        ("F3", "S9", "Indore"),
    ]
    issues = cleaner.staff_alignment_issues(staff, farmers)
    assert {issue.row_ref for issue in issues} == {"F2", "F3"}
    assert all(issue.action == "flagged" for issue in issues)
