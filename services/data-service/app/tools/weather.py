"""Weather feed tool with a deterministic dry-window calculation (M2b)."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from common.models import Fact, Source, ToolResult

DRY_RAIN_PROBABILITY_MAX = 30


def weather_path(feeds_dir: str | Path, district: str) -> Path:
    slug = "_".join(str(district or "").strip().lower().split())
    return Path(feeds_dir) / "weather" / f"{slug}.json"


def load_weather(feeds_dir: str | Path, district: str) -> dict | None:
    path = weather_path(feeds_dir, district)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def select_forecast(doc: dict, day: date) -> dict | None:
    for item in doc.get("forecast") or []:
        if str(item.get("date")) == day.isoformat():
            return item
    return None


def _is_dry_day(item: dict) -> bool:
    probability = item.get("rain_probability_pct")
    rain = item.get("rain_mm") or 0
    if probability is None:
        return float(rain) == 0
    return float(probability) < DRY_RAIN_PROBABILITY_MAX and float(rain) == 0


def compute_dry_window(doc: dict, start: date) -> tuple[str, str, int] | None:
    forecast = sorted(doc.get("forecast") or [], key=lambda item: str(item.get("date")))
    window: list[str] = []
    for item in forecast:
        item_day = str(item.get("date"))
        if item_day < start.isoformat():
            continue
        if _is_dry_day(item):
            if not window or window[-1] == _previous_day(item_day):
                window.append(item_day)
                continue
        if window:
            break
    if not window:
        return None
    return window[0], window[-1], len(window)


def _previous_day(value: str) -> str:
    try:
        return (date.fromisoformat(value) - timedelta(days=1)).isoformat()
    except ValueError:
        return ""


def get_weather(
    *,
    feeds_dir: str | Path,
    district: str,
    day: date | None = None,
    fixed_today: date,
) -> ToolResult:
    doc = load_weather(feeds_dir, district)
    if doc is None:
        return ToolResult(status="not_listed", caveats=[f"no weather feed for {district}"])

    target = day or (fixed_today + timedelta(days=1))
    record = select_forecast(doc, target)
    notes: list[str] = []
    if record is None and target == fixed_today:
        # The feed starts tomorrow (it is 21:30 today), so "can I spray today?" gets the
        # first forecast day, named in the answer, instead of no answer at all.
        later = sorted(str(item.get("date")) for item in doc.get("forecast") or []
                       if str(item.get("date")) > fixed_today.isoformat())
        if later:
            target = date.fromisoformat(later[0])
            record = select_forecast(doc, target)
            notes.append(f"no forecast for today ({fixed_today.isoformat()}); this is for {target.isoformat()}")
    if record is None:
        return ToolResult(
            status="not_listed",
            caveats=[f"no forecast for {district} on {target.isoformat()}"],
        )

    facts: list[Fact] = [
        Fact(key="district", value=str(doc.get("district") or district)),
        Fact(key="date", value=target.isoformat()),
        Fact(key="rain_probability_pct", value=int(record.get("rain_probability_pct") or 0), unit="%", source_ids=[0]),
        Fact(key="rain_mm", value=float(record.get("rain_mm") or 0), unit="mm", source_ids=[0]),
        Fact(key="temp_min_c", value=float(record.get("temp_min_c") or 0), unit="C", source_ids=[0]),
        Fact(key="temp_max_c", value=float(record.get("temp_max_c") or 0), unit="C", source_ids=[0]),
        Fact(key="humidity_pct", value=int(record.get("humidity_pct") or 0), unit="%", source_ids=[0]),
        Fact(key="wind_kmph", value=int(record.get("wind_kmph") or 0), unit="kmph", source_ids=[0]),
    ]

    window = compute_dry_window(doc, target)
    caveats: list[str] = list(notes)
    if window is None:
        caveats.append(f"no dry window in the {district} forecast from {target.isoformat()}")
    else:
        start, end, length = window
        facts.append(Fact(key="dry_window_start", value=start, source_ids=[0]))
        facts.append(Fact(key="dry_window_end", value=end, source_ids=[0]))
        facts.append(Fact(key="dry_window_days", value=length, unit="days", source_ids=[0]))

    fetched = str(doc.get("fetched_at") or "")
    if fetched:
        try:
            fetched_day = date.fromisoformat(fetched[:10])
            if (fixed_today - fetched_day).days > 1:
                caveats.append(f"weather data is stale (fetched {fetched_day.isoformat()})")
        except ValueError:
            caveats.append("weather feed fetched_at is unreadable")

    source = Source(
        type="feed",
        name="weather",
        file=weather_path(feeds_dir, district).name,
        as_of=target.isoformat(),
    )
    return ToolResult(facts=facts, sources=[source], caveats=caveats, status="ok")
