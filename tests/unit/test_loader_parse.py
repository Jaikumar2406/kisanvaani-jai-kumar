"""Tests for the seed loader CSV converters (pure functions, no database)."""

from __future__ import annotations

import importlib.util
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

PARSE_PATH = (
    Path(__file__).resolve().parents[2]
    / "services" / "data-service" / "app" / "seed" / "parse.py"
)


def _load_parse():
    spec = importlib.util.spec_from_file_location("kv_seed_parse", PARSE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


parse = _load_parse()


def test_clean_strips_and_nulls_blanks():
    assert parse.clean("  urea ") == "urea"
    assert parse.clean("") is None
    assert parse.clean("   ") is None
    assert parse.clean(None) is None


def test_to_date_accepts_date_and_datetime_strings():
    assert parse.to_date("2026-12-01") == date(2026, 12, 1)
    assert parse.to_date("2026-12-01T18:00:00+05:30") == date(2026, 12, 1)
    assert parse.to_date("") is None


def test_to_timestamp_keeps_offset():
    value = parse.to_timestamp("2026-12-01T18:00:00+05:30")
    assert isinstance(value, datetime)
    assert value.tzinfo is not None
    assert value.utcoffset().total_seconds() == 5.5 * 3600


def test_to_num_parses_decimals_and_negatives():
    assert parse.to_num("2670") == Decimal("2670")
    assert parse.to_num("-1500.50") == Decimal("-1500.50")
    assert parse.to_num("") is None


def test_to_int_parses_float_like_whole_numbers():
    assert parse.to_int("6") == 6
    assert parse.to_int("14.0") == 14
    assert parse.to_int("") is None


@pytest.mark.parametrize(
    "kind,raw,expected",
    [
        ("text", " SPEAK ", "SPEAK"),
        ("date", "2026-11-02", date(2026, 11, 2)),
        ("ts", "2026-12-01T18:00:00+05:30", datetime.fromisoformat("2026-12-01T18:00:00+05:30")),
        ("num", "4720", Decimal("4720")),
        ("int", "3", 3),
    ],
)
def test_convert_dispatches(kind, raw, expected):
    assert parse.convert(raw, kind) == expected
