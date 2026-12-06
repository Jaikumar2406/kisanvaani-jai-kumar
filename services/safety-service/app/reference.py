"""Reference data the rules need: chemicals with every alias, and dose limits.

It comes from data-service (`GET /reference/safety`, the cleaned tables), is
cached for a few minutes, and is never read from the raw pack files. If it
cannot be loaded the check fails, and the orchestrator fails closed.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import httpx

from .config import get_settings
from .text import find_all, normalise


# Speech-to-text writes product names in the speaker's script. The pack's alias
# list has Latin and Devanagari forms only, so the banned and restricted
# products also get Telugu and Tamil spellings here (machine-drafted; a native
# speaker should check them) and a common Latin variant.
EXTRA_ALIASES = {
    "endovan": "Endovane 35 EC",
    "ఎండోవేన్": "Endovane 35 EC",
    "ఎండోవాన్": "Endovane 35 EC",
    "எண்டோவேன்": "Endovane 35 EC",
    "என்டோவேன்": "Endovane 35 EC",
    "డైమెట్రాఫాస్": "Dimetrafos 36 SL",
    "டைமெட்ராஃபாஸ்": "Dimetrafos 36 SL",
    "டைமெட்ராபாஸ்": "Dimetrafos 36 SL",
    "కార్బోసల్ఫెక్స్": "Carbosulfex 25 EC",
    "கார்போசல்ஃபெக்ஸ்": "Carbosulfex 25 EC",
    "పారాక్లోరైడ్": "Paracloride 24 SL",
    "பாராக்ளோரைடு": "Paracloride 24 SL",
}


@dataclass
class Reference:
    # canonical chemical name -> {"status", "type"}
    chemicals: dict[str, dict] = field(default_factory=dict)
    # normalised alias (incl. canonical name and glossary words) -> canonical name
    aliases: dict[str, str] = field(default_factory=dict)
    # rows of dose_limits with numeric fields
    dose_limits: list[dict] = field(default_factory=list)

    @classmethod
    def from_payload(cls, payload: dict) -> "Reference":
        ref = cls()
        for row in payload.get("chemicals", []):
            name = row["chemical"]
            ref.chemicals[name] = {"status": str(row.get("status", "")).lower(), "type": row.get("type")}
            ref.aliases[normalise(name)] = name
            # "Quinathrin 25 EC" is also asked as "quinathrin".
            ref.aliases[normalise(name.split(" ")[0])] = name
        for row in payload.get("aliases", []):
            ref.aliases[normalise(row["alias"])] = row["chemical"]
        for alias, name in EXTRA_ALIASES.items():
            if name in ref.chemicals:
                ref.aliases.setdefault(normalise(alias), name)
        ref.dose_limits = list(payload.get("dose_limits", []))
        return ref

    def chemicals_in(self, text: str) -> list[str]:
        """Canonical chemicals named in the text, by name, alias or local word."""

        # Longest aliases first so "lal dawa" wins over a shorter overlap.
        found = find_all(text, sorted(self.aliases, key=len, reverse=True), whole=True)
        names: list[str] = []
        for alias in found:
            name = self.aliases[alias]
            if name not in names:
                names.append(name)
        return names

    def status(self, chemical: str) -> str:
        return self.chemicals.get(chemical, {}).get("status", "")

    def dose_rows(self, chemical: str, crop: str | None) -> list[dict]:
        return [
            row for row in self.dose_limits
            if row["chemical"].lower() == chemical.lower() and (crop is None or row["crop"].lower() == crop.lower())
        ]


_CACHE: dict[str, tuple[float, Reference]] = {}


def load_reference(token: str) -> Reference:
    """Fetch and cache the reference tables. Raises on failure (fail closed)."""

    settings = get_settings()
    cached = _CACHE.get("ref")
    if cached and time.monotonic() - cached[0] < settings.reference_ttl_seconds:
        return cached[1]
    response = httpx.get(
        f"{settings.data_service_url.rstrip('/')}/reference/safety",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10.0,
    )
    response.raise_for_status()
    ref = Reference.from_payload(response.json())
    if not ref.chemicals:
        raise RuntimeError("empty safety reference")
    _CACHE["ref"] = (time.monotonic(), ref)
    return ref
