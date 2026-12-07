"""Oracle tests for the weather feed tool and dry-window calculator."""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "services" / "data-service" / "app" / "tools" / "weather.py"
FEEDS = ROOT / "feeds"
FIXED = date(2026, 12, 1)


def _load():
    spec = importlib.util.spec_from_file_location("kv_tool_weather", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


weather = _load()


def _facts(result):
    return {f.key: f.value for f in result.facts}


def test_weather_matches_indore_feed_oracle():
    doc = json.loads((FEEDS / "weather" / "indore.json").read_text(encoding="utf-8"))
    expected = next(item for item in doc["forecast"] if item["date"] == "2026-12-02")

    result = weather.get_weather(feeds_dir=FEEDS, district="Indore", fixed_today=FIXED)
    facts = _facts(result)

    assert result.status == "ok"
    assert facts["date"] == "2026-12-02"
    assert facts["rain_probability_pct"] == expected["rain_probability_pct"]
    assert float(facts["rain_mm"]) == expected["rain_mm"]
    assert float(facts["temp_max_c"]) == expected["temp_max_c"]
    assert result.sources[0].type == "feed"
    assert result.sources[0].file == "indore.json"
    assert result.sources[0].as_of == "2026-12-02"


def test_weather_explicit_date_and_unknown_district():
    result = weather.get_weather(feeds_dir=FEEDS, district="Nashik", day=date(2026, 12, 3), fixed_today=FIXED)
    assert result.status == "ok"
    assert _facts(result)["date"] == "2026-12-03"

    missing = weather.get_weather(feeds_dir=FEEDS, district="Atlantis", fixed_today=FIXED)
    assert missing.status == "not_listed"


def test_dry_window_skips_wet_days():
    doc = {
        "forecast": [
            {"date": "2026-12-02", "rain_probability_pct": 80, "rain_mm": 5},
            {"date": "2026-12-03", "rain_probability_pct": 10, "rain_mm": 0},
            {"date": "2026-12-04", "rain_probability_pct": 10, "rain_mm": 0},
            {"date": "2026-12-05", "rain_probability_pct": 90, "rain_mm": 12},
            {"date": "2026-12-06", "rain_probability_pct": 0, "rain_mm": 0},
        ]
    }
    assert weather.compute_dry_window(doc, date(2026, 12, 2)) == ("2026-12-03", "2026-12-04", 2)
    assert weather.compute_dry_window({"forecast": []}, date(2026, 12, 2)) is None


def test_today_falls_back_to_the_first_forecast_day_and_says_so():
    # The feed starts on 2 Dec; at 21:30 on 1 Dec "can I spray today?" used to get no answer.
    result = weather.get_weather(feeds_dir=FEEDS, district="Indore", day=FIXED, fixed_today=FIXED)
    assert result.status == "ok"
    assert _facts(result)["date"] == "2026-12-02"
    assert result.sources[0].as_of == "2026-12-02"
    assert any("no forecast for today" in caveat for caveat in result.caveats)


def test_a_missing_future_day_is_still_not_listed():
    result = weather.get_weather(feeds_dir=FEEDS, district="Indore", day=date(2026, 12, 20), fixed_today=FIXED)
    assert result.status == "not_listed"
