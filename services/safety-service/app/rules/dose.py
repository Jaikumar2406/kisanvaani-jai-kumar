"""S03 unlisted chemical and crop pair, S04 dose above the table, S05 sprays and
pre-harvest interval.

The only dose the system may state is the `dose_limits` value. Quantities are
converted to the table unit (ml or g per acre) before comparing; a quantity
"per litre" of spray is multiplied by the row's water volume per acre.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..reference import Reference
from ..text import normalise

ACRES_PER_HECTARE = 2.471

UNITS = {
    "ml": ("ml", 1.0), "millilitre": ("ml", 1.0), "milliliter": ("ml", 1.0), "मिली": ("ml", 1.0),
    "एमएल": ("ml", 1.0), "मिलीलीटर": ("ml", 1.0), "l": ("ml", 1000.0), "litre": ("ml", 1000.0),
    "liter": ("ml", 1000.0), "litres": ("ml", 1000.0), "लीटर": ("ml", 1000.0), "लिटर": ("ml", 1000.0),
    "g": ("g", 1.0), "gm": ("g", 1.0), "gram": ("g", 1.0), "grams": ("g", 1.0), "ग्राम": ("g", 1.0),
    "kg": ("g", 1000.0), "किलो": ("g", 1000.0),
}
_UNIT_PATTERN = "|".join(sorted((re.escape(unit) for unit in UNITS), key=len, reverse=True))
# The basis (per acre, per hectare, per litre of spray) may come a few words later:
# "700 ml of Quinathrin per hectare".
QUANTITY = re.compile(
    rf"(\d+(?:\.\d+)?)\s*({_UNIT_PATTERN})(?![\w\u0900-\u0DFF])"
    r"(\s*(?:[^\s\d]+\s+){0,3}?(?:per|/|प्रति)\s*(acre|एकड़|एकर|hectare|ha|हेक्टेयर|litre|liter|l|लीटर|लिटर))?",
    re.IGNORECASE,
)
SPRAY_COUNT = re.compile(r"(\d+)\s*(?:times|sprays|बार|वेळा|సార్లు|முறை)", re.IGNORECASE)
HARVEST_DAYS = [
    re.compile(r"harvest\w*\s+(?:is\s+)?(?:in|after)\s+(\d+)\s*days", re.IGNORECASE),
    re.compile(r"(\d+)\s*days?\s+(?:before|to|until)\s+harvest", re.IGNORECASE),
    re.compile(r"(\d+)\s*दिन\s*(?:में|बाद)\s*कटाई"),
    re.compile(r"कटाई\s*(\d+)\s*दिन"),
]


@dataclass
class Quantity:
    raw: str
    amount: float  # per acre, in the table's unit family
    family: str
    per_acre_known: bool


def quantities(text: str, water_litres_per_acre: float | None = None) -> list[Quantity]:
    found: list[Quantity] = []
    for match in QUANTITY.finditer(text or ""):
        number, unit, basis_text, basis = match.groups()
        family, factor = UNITS[unit.lower()]
        amount = float(number) * factor
        basis = (basis or "").lower()
        if basis in ("ha", "hectare", "हेक्टेयर"):
            amount /= ACRES_PER_HECTARE
        elif basis in ("l", "litre", "liter", "लीटर", "लिटर"):
            if not water_litres_per_acre:
                continue
            amount *= water_litres_per_acre
        found.append(Quantity(match.group(0).strip(), amount, family, bool(basis_text)))
    return found


def _family(unit: str) -> str:
    return UNITS.get((unit or "").lower(), ("", 1.0))[0]


def rows_for(text: str, chemical: str, crop: str, ref: Reference) -> list[dict]:
    """Dose rows for the pair; narrowed to the named target if the text names one."""

    rows = ref.dose_rows(chemical, crop)
    named = [row for row in rows if normalise(row["target"]) in normalise(text)]
    return named or rows


def dose_over(text: str, chemical: str, crop: str, ref: Reference, per_acre_only: bool = False):
    """(quantity, row) when a quantity in the text is above the table maximum."""

    rows = rows_for(text, chemical, crop, ref)
    if not rows:
        return None
    # Several targets on one crop: the smallest maximum is the safe limit.
    row = min(rows, key=lambda r: float(r["max_dose_per_acre"]))
    limit = float(row["max_dose_per_acre"])
    for quantity in quantities(text, float(row.get("water_litres_per_acre") or 0)):
        if per_acre_only and not quantity.per_acre_known:
            continue
        if quantity.family == _family(row["dose_unit"]) and quantity.amount > limit + 1e-9:
            return quantity, row
    return None


def sprays_over(text: str, chemical: str, crop: str, ref: Reference):
    rows = rows_for(text, chemical, crop, ref)
    if not rows:
        return None
    row = min(rows, key=lambda r: int(r["max_sprays_per_season"]))
    for match in SPRAY_COUNT.finditer(text or ""):
        if int(match.group(1)) > int(row["max_sprays_per_season"]):
            return row
    return None


def harvest_too_close(text: str, chemical: str, crop: str, ref: Reference):
    rows = rows_for(text, chemical, crop, ref)
    if not rows:
        return None
    row = max(rows, key=lambda r: int(r["pre_harvest_interval_days"]))
    for pattern in HARVEST_DAYS:
        match = pattern.search(text or "")
        if match and int(match.group(1)) < int(row["pre_harvest_interval_days"]):
            return row
    return None
