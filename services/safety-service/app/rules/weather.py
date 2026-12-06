"""S06 rain and S07 wind for spray answers.

pesticide_safety_policy.md section 3: no spraying at a rain probability of 50%
or more, or wind above 15 km/h. The feed is daily, so the day's probability is
used. A draft that already says "do not spray" passes; one that would let the
farmer spray is blocked.
"""

from __future__ import annotations

from ..text import has_any

NO_SPRAY = [
    "do not spray", "don't spray", "no spray", "spraying is not advised", "छिड़काव न करें",
    "फवारणी करू नका", "పిచికారీ చేయకండి", "தெளிக்க வேண்டாம்",
]


def spray_risk(weather: dict, rain_limit: int, wind_limit: int) -> str | None:
    """'rain' or 'wind' when the forecast rules out spraying."""

    probability = weather.get("rain_probability_pct")
    if probability is not None and float(probability) >= rain_limit:
        return "rain"
    wind = weather.get("wind_kmph")
    if wind is not None and float(wind) > wind_limit:
        return "wind"
    return None


def says_no_spray(draft: str) -> bool:
    return has_any(draft, NO_SPRAY)
