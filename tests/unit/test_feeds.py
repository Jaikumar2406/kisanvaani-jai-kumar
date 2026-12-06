"""Feed connector and Redis cache tests (P07)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "services" / "data-service" / "app" / "feeds.py"
FEEDS = ROOT / "feeds"
FIXED_NOW = "2026-12-01T21:30:00+05:30"


def _load():
    spec = importlib.util.spec_from_file_location("kv_feeds", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


feeds = _load()


class FakeRedis:
    def __init__(self):
        self.store: dict[str, str] = {}
        self.ttls: dict[str, int] = {}

    def get(self, key):
        return self.store.get(key)

    def setex(self, key, ttl, value):
        self.store[key] = value
        self.ttls[key] = ttl


def _connector(redis_client=None):
    return feeds.FeedConnector(
        FEEDS,
        fixed_now=FIXED_NOW,
        redis_client=redis_client,
    )


def test_weather_matches_feed_and_second_call_is_cached():
    cache = FakeRedis()
    connector = _connector(cache)

    first = connector.weather("Nashik")
    day = next(item for item in first["forecast"] if item["date"] == "2026-12-02")
    assert day["rain_probability_pct"] == 80
    assert first["cached"] is False
    assert first["age_minutes"] == 30
    assert first["stale"] is False
    assert cache.ttls["feed:weather:nashik"] == 60 * 60

    second = connector.weather("Nashik")
    assert second["cached"] is True
    assert second["forecast"] == first["forecast"]


def test_prices_mark_erode_groundnut_stale_and_second_call_is_cached():
    cache = FakeRedis()
    connector = _connector(cache)

    first = connector.prices_latest(commodity="groundnut", district="Erode")
    assert first["cached"] is False
    assert len(first["records"]) == 1
    assert first["records"][0]["stale"] is True
    assert first["records"][0]["date"] == "2026-11-24"

    second = connector.prices_latest(commodity="groundnut", district="Erode")
    assert second["cached"] is True
    assert second["records"][0]["modal_price"] == 5850


def test_price_filter_and_indore_is_not_stale():
    payload = _connector(FakeRedis()).prices_latest(commodity="soybean", district="Indore")
    assert payload["records"]
    assert all(record["commodity"] == "soybean" for record in payload["records"])
    assert all((record.get("district") or record.get("mandi")) == "Indore" for record in payload["records"])
    assert all(record["stale"] is False for record in payload["records"])


def test_without_redis_every_call_reads_the_file():
    connector = _connector(None)
    assert connector.weather("Indore")["cached"] is False
    assert connector.weather("Indore")["cached"] is False
    assert connector.prices_latest()["cached"] is False
    assert connector.prices_latest()["cached"] is False


def test_unknown_district_returns_none():
    assert _connector(None).weather("Atlantis") is None
