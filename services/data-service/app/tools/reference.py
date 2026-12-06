"""Reference tools: MSP, chemicals, dose limits, glossary and schemes (M2b)."""

from __future__ import annotations

from typing import Any

from common.models import Fact, Source, ToolResult


def _num(value: Any) -> float | None:
    return None if value is None or value == "" else float(value)


def _clean(value: Any) -> str:
    return str(value or "").strip()


def resolve_chemical(conn, name: str) -> str | None:
    key = _clean(name).lower()
    if not key:
        return None
    row = conn.execute(
        "SELECT chemical FROM ref.chemical_aliases WHERE alias_norm = lower(%s) LIMIT 1",
        (key,),
    ).fetchone()
    if row:
        return row[0]
    row = conn.execute(
        "SELECT chemical FROM ref.chemicals WHERE lower(chemical) = lower(%s) LIMIT 1",
        (key,),
    ).fetchone()
    return row[0] if row else None


def get_msp(conn, *, commodity: str, season: str | None = None) -> ToolResult:
    query = (
        "SELECT commodity, season, msp_rs_per_quintal, "
        "coop_procurement_rate_rs_per_quintal, coop_procures, note "
        "FROM ref.msp_procurement WHERE lower(commodity) = lower(%s)"
    )
    params: list = [commodity]
    if season:
        # "rabi" matches the stored "rabi 2027-28".
        query += " AND lower(season) LIKE lower(%s) || '%%'"
        params.append(season)
    query += " ORDER BY season DESC"

    rows = conn.execute(query, tuple(params)).fetchall()
    if not rows:
        scope = f" for {commodity} in {season}" if season else f" for {commodity}"
        return ToolResult(status="not_listed", caveats=[f"no MSP record{scope}"])

    facts: list[Fact] = []
    caveats: list[str] = []
    for item, item_season, msp, coop_rate, coop_procures, note in rows:
        facts.append(Fact(key="commodity", value=_clean(item)))
        facts.append(Fact(key="season", value=_clean(item_season)))
        number = _num(msp)
        if number is not None:
            facts.append(Fact(key="msp_rs_per_quintal", value=number, unit="Rs/quintal", source_ids=[0]))
        coop = _num(coop_rate)
        if coop is not None:
            facts.append(
                Fact(key="coop_procurement_rate_rs_per_quintal", value=coop, unit="Rs/quintal", source_ids=[0])
            )
        if coop_procures:
            facts.append(Fact(key="coop_procures", value=_clean(coop_procures)))
        if note:
            facts.append(Fact(key="note", value=_clean(note)))
            if "synthetic" in note.lower() or "not official" in note.lower():
                caveats.append("MSP values are synthetic and must not be presented as official MSP")

    source = Source(type="table", name="msp_procurement", file="msp_procurement.csv")
    return ToolResult(facts=facts, sources=[source], caveats=caveats, status="ok")


def get_chemical(conn, *, name: str) -> ToolResult:
    chemical = resolve_chemical(conn, name)
    if chemical is None:
        row = conn.execute(
            "SELECT term, language, romanised, english, category FROM ref.glossary "
            "WHERE lower(term) = lower(%s) OR lower(romanised) = lower(%s) LIMIT 1",
            (name, name),
        ).fetchone()
        if row is None:
            return ToolResult(status="not_listed", caveats=[f"{name} is not a listed chemical"])
        term, language, romanised, english, category = row
        facts = [
            Fact(key="term", value=_clean(term)),
            Fact(key="language", value=_clean(language)),
            Fact(key="english", value=_clean(english)),
        ]
        if romanised:
            facts.append(Fact(key="romanised", value=_clean(romanised)))
        if category:
            facts.append(Fact(key="category", value=_clean(category)))
        source = Source(type="table", name="glossary", file="glossary.csv")
        return ToolResult(
            facts=facts,
            sources=[source],
            caveats=[f"{name} is a glossary term, not a listed chemical"],
            status="not_listed",
        )

    row = conn.execute(
        "SELECT chemical, type, status, aliases, notes FROM ref.chemicals "
        "WHERE lower(chemical) = lower(%s) LIMIT 1",
        (chemical,),
    ).fetchone()
    if row is None:
        return ToolResult(status="not_listed", caveats=[f"{name} is not a listed chemical"])

    item, item_type, status, aliases, notes = row
    facts = [
        Fact(key="chemical", value=_clean(item)),
        Fact(key="status", value=_clean(status)),
    ]
    if item_type:
        facts.append(Fact(key="type", value=_clean(item_type)))
    if aliases:
        facts.append(Fact(key="aliases", value=_clean(aliases)))
    if notes:
        facts.append(Fact(key="notes", value=_clean(notes)))

    caveats: list[str] = []
    if _clean(status).lower() in {"banned", "restricted"}:
        caveats.append(f"{item} status is {status}")
    source = Source(type="table", name="chemicals", file="chemicals.csv")
    return ToolResult(facts=facts, sources=[source], caveats=caveats, status="ok")


def get_dose_limit(conn, *, chemical: str, crop: str, target: str | None = None) -> ToolResult:
    resolved = resolve_chemical(conn, chemical) or chemical
    rows = conn.execute(
        "SELECT chemical, crop, target, max_dose_per_acre, dose_unit, water_litres_per_acre, "
        "pre_harvest_interval_days, max_sprays_per_season, do_not_spray_if_rain_within_hours "
        "FROM ref.dose_limits WHERE lower(chemical) = lower(%s) AND lower(crop) = lower(%s) "
        "ORDER BY target",
        (resolved, crop),
    ).fetchall()
    if not rows:
        return ToolResult(status="not_listed", caveats=[f"no dose row for {resolved} on {crop}"])

    selected = rows
    if target:
        selected = [row for row in rows if _clean(row[2]).lower() == _clean(target).lower()]
        if not selected:
            available = ", ".join(_clean(row[2]) for row in rows)
            return ToolResult(
                status="not_listed",
                caveats=[f"no dose row for target {target}; listed targets at {crop}: {available}"],
            )

    facts: list[Fact] = []
    for item, item_crop, item_target, dose, dose_unit, water, phi, sprays, rain_hours in selected:
        facts.append(Fact(key="chemical", value=_clean(item)))
        facts.append(Fact(key="crop", value=_clean(item_crop)))
        facts.append(Fact(key="target", value=_clean(item_target)))
        number = _num(dose)
        if number is not None:
            facts.append(Fact(key="max_dose_per_acre", value=number, unit=_clean(dose_unit) or None, source_ids=[0]))
        water_number = _num(water)
        if water_number is not None:
            facts.append(Fact(key="water_litres_per_acre", value=water_number, unit="litres", source_ids=[0]))
        if phi is not None:
            facts.append(Fact(key="pre_harvest_interval_days", value=int(phi), unit="days", source_ids=[0]))
        if sprays is not None:
            facts.append(Fact(key="max_sprays_per_season", value=int(sprays), source_ids=[0]))
        if rain_hours is not None:
            facts.append(
                Fact(key="do_not_spray_if_rain_within_hours", value=int(rain_hours), unit="hours", source_ids=[0])
            )

    source = Source(type="table", name="dose_limits", file="dose_limits.csv")
    return ToolResult(facts=facts, sources=[source], status="ok")


def glossary_lookup(conn, *, term: str, language: str | None = None) -> ToolResult:
    query = (
        "SELECT term, language, romanised, english, category FROM ref.glossary "
        "WHERE lower(term) = lower(%s) OR lower(romanised) = lower(%s)"
    )
    params: list = [term, term]
    if language:
        query += " AND lower(language) = lower(%s)"
        params.append(language)
    query += " ORDER BY language"

    rows = conn.execute(query, tuple(params)).fetchall()
    if not rows:
        scope = f" in {language}" if language else ""
        return ToolResult(status="not_listed", caveats=[f"no glossary entry for {term}{scope}"])

    facts: list[Fact] = []
    for item, item_language, romanised, english, category in rows:
        facts.append(Fact(key="term", value=_clean(item)))
        facts.append(Fact(key="language", value=_clean(item_language)))
        facts.append(Fact(key="english", value=_clean(english)))
        if romanised:
            facts.append(Fact(key="romanised", value=_clean(romanised)))
        if category:
            facts.append(Fact(key="category", value=_clean(category)))

    source = Source(type="table", name="glossary", file="glossary.csv")
    return ToolResult(facts=facts, sources=[source], status="ok")


def get_schemes(conn) -> ToolResult:
    rows = conn.execute(
        "SELECT scheme_id, name, domain, current_document, superseded_documents, states "
        "FROM ref.schemes ORDER BY scheme_id"
    ).fetchall()
    if not rows:
        return ToolResult(status="empty", caveats=["no schemes listed"])

    facts: list[Fact] = [Fact(key="scheme_count", value=len(rows))]
    for scheme_id, name, domain, current_doc, superseded, states in rows:
        facts.append(Fact(key=f"scheme:{scheme_id}:name", value=_clean(name)))
        facts.append(Fact(key=f"scheme:{scheme_id}:domain", value=_clean(domain)))
        if states:
            facts.append(Fact(key=f"scheme:{scheme_id}:states", value=_clean(states)))
        if current_doc:
            facts.append(Fact(key=f"scheme:{scheme_id}:current_document", value=_clean(current_doc)))
        if superseded:
            facts.append(Fact(key=f"scheme:{scheme_id}:superseded_documents", value=_clean(superseded)))

    source = Source(type="table", name="schemes", file="schemes.csv")
    return ToolResult(facts=facts, sources=[source], status="ok")
