"""Feed connector with a Redis TTL cache (P07).

The pack ships JSON files that stand in for the weather and price APIs. This
module reads them through one connector so the rest of the service never cares
where the bytes came from. Responses say whether they were cached, how old the
feed is, and whether a price is stale.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

try:  # redis is optional in tiny unit runs
    import redis as redis_lib
except Exception:  # noqa: BLE001
    redis_lib = None


def _slug(value: str) -> str:
    return "_".join(str(value or "").strip().lower().split())


def _age_minutes(fetched_at: Any, now: datetime) -> int | None:
    if not fetched_at:
        return None
    try:
        fetched = datetime.fromisoformat(str(fetched_at).replace("Z", "+00:00"))
        return max(0, int((now - fetched).total_seconds() // 60))
    except ValueError:
        return None


def _is_stale(record_date: Any, fixed_today: date, stale_days: int) -> bool:
    if not record_date:
        return True
    try:
        day = date.fromisoformat(str(record_date)[:10])
    except ValueError:
        return True
    return (fixed_today - day).days > stale_days


class FeedConnector:
    def __init__(
        self,
        feeds_dir: str | Path,
        *,
        fixed_now: str,
        redis_url: str = "",
        redis_client: Any = None,
        price_stale_days: int = 3,
        price_cache_ttl_minutes: int = 5,
        weather_cache_ttl_minutes: int = 60,
    ) -> None:
        self.feeds_dir = Path(feeds_dir)
        self.now = datetime.fromisoformat(fixed_now)
        self.fixed_today = self.now.date()
        self.price_stale_days = price_stale_days
        self.price_cache_ttl_minutes = price_cache_ttl_minutes
        self.weather_cache_ttl_minutes = weather_cache_ttl_minutes
        self._redis = redis_client
        if self._redis is None and redis_url and redis_lib is not None:
            try:
                self._redis = redis_lib.Redis.from_url(
                    redis_url, decode_responses=True,
                    socket_connect_timeout=1, socket_timeout=1,
                )
            except Exception:  # noqa: BLE001 - no cache is better than no answer
                self._redis = None

    # ------------------------------------------------------------------ cache
    def _cache_get(self, key: str) -> dict | None:
        if self._redis is None:
            return None
        try:
            raw = self._redis.get(key)
        except Exception:  # noqa: BLE001
            return None
        if not raw:
            return None
        try:
            return json.loads(raw)
        except (TypeError, ValueError):
            return None

    def _cache_set(self, key: str, value: dict, ttl_minutes: int) -> None:
        if self._redis is None:
            return
        try:
            self._redis.setex(key, max(1, int(ttl_minutes * 60)), json.dumps(value))
        except Exception:  # noqa: BLE001
            return

    # ------------------------------------------------------------------ weather
    def _read_weather(self, district: str) -> dict | None:
        path = self.feeds_dir / "weather" / f"{_slug(district)}.json"
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def weather(self, district: str) -> dict | None:
        key = f"feed:weather:{_slug(district)}"
        doc = self._cache_get(key)
        cached = doc is not None
        if doc is None:
            doc = self._read_weather(district)
            if doc is None:
                return None
            self._cache_set(
                key, doc,
                int(doc.get("cache_ttl_minutes") or self.weather_cache_ttl_minutes),
            )
        age = _age_minutes(doc.get("fetched_at"), self.now)
        return {
            **doc,
            "cached": cached,
            "age_minutes": age,
            "stale": age is None or age > 24 * 60,
        }

    # ------------------------------------------------------------------ prices
    def _read_prices(self) -> dict | None:
        path = self.feeds_dir / "prices_latest.json"
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def prices_latest(
        self,
        *,
        commodity: str | None = None,
        district: str | None = None,
    ) -> dict | None:
        key = "feed:prices:latest"
        doc = self._cache_get(key)
        cached = doc is not None
        if doc is None:
            doc = self._read_prices()
            if doc is None:
                return None
            self._cache_set(key, doc, self.price_cache_ttl_minutes)

        records = []
        for record in doc.get("records") or []:
            place = str(record.get("district") or record.get("mandi") or "")
            if commodity and str(record.get("commodity") or "").strip().lower() != commodity.strip().lower():
                continue
            if district and place.strip().lower() != district.strip().lower():
                continue
            enriched = dict(record)
            enriched["stale"] = bool(record.get("stale_test")) or _is_stale(
                record.get("date"), self.fixed_today, self.price_stale_days
            )
            records.append(enriched)

        return {
            "source": doc.get("source"),
            "fetched_at": doc.get("fetched_at"),
            "age_minutes": _age_minutes(doc.get("fetched_at"), self.now),
            "cached": cached,
            "stale_count": sum(1 for record in records if record["stale"]),
            "records": records,
        }
