"""Oracle tests for the market tools (V2 gate): tool output equals the raw feed."""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MARKET_PATH = ROOT / "services" / "data-service" / "app" / "tools" / "market.py"
FEEDS = ROOT / "feeds"
FIXED = date(2026, 12, 1)


def _load_market():
    spec = importlib.util.spec_from_file_location("kv_tool_market", MARKET_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


market = _load_market()


def test_latest_price_matches_feed_oracle():
    records = json.loads((FEEDS / "prices_latest.json").read_text(encoding="utf-8"))["records"]
    matches = [
        r for r in records
        if r["commodity"] == "soybean" and (r.get("district") or r.get("mandi")) == "Indore"
    ]
    expected = max(matches, key=lambda r: r["date"])

    result = market.get_latest_price(
        None, commodity="soybean", district="Indore", feeds_dir=FEEDS, fixed_today=FIXED
    )
    facts = {f.key: f.value for f in result.facts}

    assert result.status == "ok"
    assert float(facts["modal_price"]) == expected["modal_price"]
    assert float(facts["min_price"]) == expected["min_price"]
    assert float(facts["max_price"]) == expected["max_price"]
    assert result.sources[0].type == "feed"
    assert result.sources[0].file == "prices_latest.json"
    assert result.sources[0].as_of == expected["date"]


def test_latest_price_unknown_is_not_listed():
    result = market.get_latest_price(
        None, commodity="saffron", district="Indore", feeds_dir=FEEDS, fixed_today=FIXED
    )
    assert result.status == "not_listed"


def test_select_latest_picks_newest_date():
    records = [
        {"date": "2026-11-01", "commodity": "x", "mandi": "Y", "modal_price": 1},
        {"date": "2026-11-28", "commodity": "x", "mandi": "Y", "modal_price": 2},
    ]
    assert market.select_latest_feed_record(records, "x", "Y")["modal_price"] == 2


def test_stale_flag_uses_fixed_date():
    assert market.is_stale("2026-11-20", FIXED, 3) is True
    assert market.is_stale("2026-12-01", FIXED, 3) is False
    assert market.is_stale("", FIXED, 3) is True


def test_trend_computed_in_code():
    assert market.compute_trend([100, 101]) == "flat"
    assert market.compute_trend([100, 120]) == "rising"
    assert market.compute_trend([100, 80]) == "falling"
    assert market.compute_trend([100]) == "flat"
