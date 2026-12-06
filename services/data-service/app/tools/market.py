"""Market tools: latest price and price history (LLD section 5, M2a).

Latest price prefers the feed file `feeds/prices_latest.json` and falls back to
`market.mandi_prices`. History always comes from the table. Trend is computed in
code; the LLM never derives a number.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from common.models import Fact, Source, ToolResult

PRICE_UNIT = "Rs/quintal"


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _place(record: dict) -> str:
    return _norm(record.get("district") or record.get("mandi"))


def _matches(record: dict, commodity: str, district: str) -> bool:
    return _norm(record.get("commodity")) == _norm(commodity) and _place(record) == _norm(district)


def load_feed_records(feeds_dir: str | Path) -> list[dict]:
    path = Path(feeds_dir) / "prices_latest.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("records") or [])


def select_latest_feed_record(records: list[dict], commodity: str, district: str) -> dict | None:
    matches = [r for r in records if _matches(r, commodity, district)]
    if not matches:
        return None
    return max(matches, key=lambda r: str(r.get("date") or ""))


def is_stale(as_of: Any, fixed_today: date, stale_days: int) -> bool:
    if not as_of:
        return True
    try:
        day = date.fromisoformat(str(as_of)[:10])
    except ValueError:
        return True
    return (fixed_today - day).days > stale_days


def compute_trend(values: list[float]) -> str:
    if len(values) < 2 or values[0] == 0:
        return "flat"
    change = (values[-1] - values[0]) / values[0]
    if change > 0.02:
        return "rising"
    if change < -0.02:
        return "falling"
    return "flat"


def _as_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _latest_result(record: dict, source: Source, district: str, fixed_today: date, stale_days: int) -> ToolResult:
    facts = [Fact(key="commodity", value=_norm(record.get("commodity")))]
    if record.get("mandi"):
        facts.append(Fact(key="mandi", value=str(record["mandi"])))
    facts.append(Fact(key="district", value=district))
    facts.append(Fact(key="date", value=str(record.get("date") or "")))
    for key, label in (("modal_price", "modal_price"), ("min_price", "min_price"), ("max_price", "max_price")):
        number = _as_float(record.get(key))
        if number is not None:
            facts.append(Fact(key=label, value=number, unit=PRICE_UNIT, source_ids=[0]))

    caveats: list[str] = []
    if is_stale(record.get("date"), fixed_today, stale_days):
        caveats.append(f"price data is stale (as of {record.get('date')})")

    return ToolResult(facts=facts, sources=[source], caveats=caveats, status="ok")


def get_latest_price(
    conn,
    *,
    commodity: str,
    district: str,
    feeds_dir: str | Path,
    fixed_today: date,
    stale_days: int = 3,
) -> ToolResult:
    record = select_latest_feed_record(load_feed_records(feeds_dir), commodity, district)
    if record is not None:
        source = Source(
            type="feed",
            name="prices_latest",
            file="prices_latest.json",
            as_of=str(record.get("date") or "") or None,
        )
        result = _latest_result(record, source, district, fixed_today, stale_days)
        # When the table holds the same day's modal price, the table confirms the feed.
        if conn is not None and record.get("date"):
            row = conn.execute(
                "SELECT modal_price FROM market.mandi_prices WHERE lower(commodity) = lower(%s) "
                "AND lower(mandi) = lower(%s) AND date = %s",
                (commodity, record.get("mandi") or district, record["date"]),
            ).fetchone()
            if row and _as_float(row[0]) == _as_float(record.get("modal_price")):
                result.sources.append(
                    Source(type="table", name="mandi_prices", file="mandi_prices.csv", as_of=str(record["date"]))
                )
        return result

    if conn is None:
        return ToolResult(status="not_listed", caveats=[f"no price for {commodity} in {district}"])

    row = conn.execute(
        "SELECT date, mandi, min_price, max_price, modal_price "
        "FROM market.mandi_prices "
        "WHERE lower(commodity) = lower(%s) "
        "AND (lower(district) = lower(%s) OR lower(mandi) = lower(%s)) "
        # Several mandis can share a district (Nashik onion); break the tie by name
        # so the answer is stable, and the mandi is named in the facts.
        "ORDER BY date DESC, mandi LIMIT 1",
        (commodity, district, district),
    ).fetchone()
    if row is None:
        return ToolResult(status="not_listed", caveats=[f"no price for {commodity} in {district}"])

    db_record = {
        "date": row[0],
        "mandi": row[1],
        "commodity": commodity,
        "min_price": row[2],
        "max_price": row[3],
        "modal_price": row[4],
    }
    source = Source(
        type="table",
        name="mandi_prices",
        file="mandi_prices.csv",
        as_of=str(row[0]),
    )
    return _latest_result(db_record, source, district, fixed_today, stale_days)


def get_price_history(
    conn,
    *,
    commodity: str,
    district: str,
    days: int,
    fixed_today: date,
) -> ToolResult:
    if conn is None:
        return ToolResult(status="error", caveats=["database connection required"])

    since = fixed_today - timedelta(days=days)
    rows = conn.execute(
        "SELECT date, min_price, max_price, modal_price "
        "FROM market.mandi_prices "
        "WHERE lower(commodity) = lower(%s) "
        "AND (lower(district) = lower(%s) OR lower(mandi) = lower(%s)) "
        "AND date > %s AND date <= %s "
        "ORDER BY date",
        (commodity, district, district, since, fixed_today),
    ).fetchall()
    if not rows:
        return ToolResult(status="empty", caveats=[f"no price history for {commodity} in {district} in the last {days} days"])

    facts: list[Fact] = [Fact(key="days", value=days)]
    modals: list[float] = []
    for row_date, min_price, max_price, modal_price in rows:
        modal = _as_float(modal_price)
        if modal is not None:
            modals.append(modal)
            facts.append(Fact(key=f"modal_price:{row_date}", value=modal, unit=PRICE_UNIT, source_ids=[0]))
        for label, value in (("min", min_price), ("max", max_price)):
            number = _as_float(value)
            if number is not None:
                facts.append(Fact(key=f"{label}_price:{row_date}", value=number, unit=PRICE_UNIT, source_ids=[0]))

    facts.append(Fact(key="trend", value=compute_trend(modals), source_ids=[0]))
    latest = rows[-1][0]
    source = Source(type="table", name="mandi_prices", file="mandi_prices.csv", as_of=str(latest))
    return ToolResult(facts=facts, sources=[source], status="ok")
