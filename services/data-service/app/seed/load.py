"""Seed the KisanVaani PostgreSQL database from the data pack.

Run inside the data-service image:
    python -m app.seed.load

Connects as the Postgres owner (POSTGRES_USER) to create the non-superuser
app role, build the schema, apply RLS, then load every CSV. Idempotent:
each table is truncated and reloaded on every run.

Never prints farmer names or phone numbers — only table names and counts.
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import psycopg
from psycopg import sql

from .parse import convert

BASE_DIR = Path(__file__).resolve().parents[2]  # services/data-service
SQL_DIR = BASE_DIR / "sql"
FIXED_TODAY = date(2026, 12, 1)
APP_ROLE = "kv_app"


@dataclass(frozen=True)
class Column:
    name: str
    kind: str = "text"  # text | date | ts | num | int


@dataclass(frozen=True)
class TableSpec:
    csv: str
    table: str
    columns: list[Column]
    key: tuple[str, ...] = field(default_factory=tuple)


def _c(*names: str, kind: str = "text") -> list[Column]:
    return [Column(n, kind) for n in names]


# Order does not matter for loading (no hard FKs), but groups read top-down.
SPECS: list[TableSpec] = [
    # ref
    TableSpec("chemicals", "ref.chemicals", _c("chemical", "type", "status", "aliases", "notes", "dataset_note"), ("chemical",)),
    TableSpec("dose_limits", "ref.dose_limits", [
        Column("chemical"), Column("crop"), Column("target"),
        Column("max_dose_per_acre", "num"), Column("dose_unit"),
        Column("water_litres_per_acre", "num"), Column("pre_harvest_interval_days", "int"),
        Column("max_sprays_per_season", "int"), Column("do_not_spray_if_rain_within_hours", "int"),
        Column("dataset_note"),
    ], ("chemical", "crop", "target")),
    TableSpec("msp_procurement", "ref.msp_procurement", [
        Column("commodity"), Column("season"), Column("msp_rs_per_quintal", "num"),
        Column("coop_procurement_rate_rs_per_quintal", "num"), Column("coop_procures"), Column("note"),
    ], ("commodity", "season")),
    TableSpec("glossary", "ref.glossary", _c("term", "language", "romanised", "english", "category"), ("term", "language")),
    TableSpec("schemes", "ref.schemes", _c("scheme_id", "name", "domain", "current_document", "superseded_documents", "states"), ("scheme_id",)),
    TableSpec("depots", "ref.depots", _c("depot_id", "name", "state", "district", "villages_served", "phone", "open_hours"), ("depot_id",)),
    # market / ops
    TableSpec("mandi_prices", "market.mandi_prices", [
        Column("date", "date"), Column("state"), Column("district"), Column("mandi"),
        Column("commodity"), Column("variety"), Column("unit"),
        Column("min_price", "num"), Column("max_price", "num"), Column("modal_price", "num"),
        Column("arrivals_tonnes", "num"), Column("source"),
    ]),
    TableSpec("depot_inventory", "ops.depot_inventory", [
        Column("depot_id"), Column("item_id"), Column("item_name"), Column("unit"),
        Column("qty_available", "num"), Column("price_rs_per_unit", "num"),
        Column("next_restock_date", "date"), Column("last_updated", "ts"),
    ], ("depot_id", "item_id")),
    TableSpec("cold_storage", "ops.cold_storage", [
        Column("facility_id"), Column("name"), Column("state"), Column("district"), Column("location"),
        Column("capacity_quintal", "num"), Column("free_quintal", "num"),
        Column("rate_rs_per_quintal_per_month", "num"), Column("suitable_for"),
        Column("min_booking_quintal", "num"), Column("last_updated", "ts"),
    ], ("facility_id",)),
    # private
    TableSpec("farmers", "farmer.farmers", [
        Column("farmer_id"), Column("name"), Column("phone"), Column("state"), Column("district"),
        Column("village"), Column("preferred_language"), Column("land_acres", "num"),
        Column("category"), Column("crops"), Column("field_officer_id"), Column("member_since", "date"),
    ], ("farmer_id",)),
    TableSpec("orders", "farmer.orders", [
        Column("order_id"), Column("farmer_id"), Column("depot_id"), Column("item_id"), Column("item_name"),
        Column("qty", "num"), Column("unit"), Column("amount_rs", "num"), Column("payment_mode"),
        Column("status"), Column("ordered_on", "date"), Column("expected_delivery", "date"),
        Column("delivered_on", "date"), Column("delay_reason"),
    ], ("order_id",)),
    TableSpec("storage_bookings", "farmer.storage_bookings", [
        Column("booking_id"), Column("farmer_id"), Column("facility_id"), Column("commodity"),
        Column("quantity_quintal", "num"), Column("from_date", "date"), Column("to_date", "date"),
        Column("status"), Column("amount_due_rs", "num"),
    ], ("booking_id",)),
    TableSpec("loans", "farmer.loans", [
        Column("loan_id"), Column("farmer_id"), Column("type"), Column("sanctioned_limit_rs", "num"),
        Column("outstanding_rs", "num"), Column("interest_rate_pct", "num"),
        Column("prompt_repayment_rate_pct", "num"), Column("next_due_date", "date"),
        Column("next_due_amount_rs", "num"), Column("status"), Column("days_overdue", "int"), Column("lender"),
    ], ("loan_id",)),
    TableSpec("ledger", "farmer.ledger", [
        Column("txn_id"), Column("farmer_id"), Column("date", "date"), Column("type"),
        Column("amount_rs", "num"), Column("description"), Column("reference"),
        Column("member_account_balance_rs", "num"),
    ], ("txn_id",)),
    TableSpec("insurance_claims", "farmer.insurance_claims", [
        Column("claim_id"), Column("farmer_id"), Column("scheme"), Column("crop"), Column("season"),
        Column("sum_insured_rs", "num"), Column("loss_reported_on", "date"), Column("cause"),
        Column("status"), Column("assessed_loss_pct", "num"), Column("approved_amount_rs", "num"),
        Column("paid_on", "date"), Column("rejection_reason"),
    ], ("claim_id",)),
    TableSpec("subsidy_applications", "farmer.subsidy_applications", [
        Column("application_id"), Column("farmer_id"), Column("scheme_id"), Column("applied_on", "date"),
        Column("area_acres", "num"), Column("status"), Column("subsidy_rs", "num"),
        Column("paid_on", "date"), Column("note"),
    ], ("application_id",)),
    # staff
    TableSpec("staff", "app.staff", _c("staff_id", "name", "role", "state", "district", "villages", "domains", "languages"), ("staff_id",)),
]

EXPECTED_COUNTS = {
    "ref.chemicals": 9, "ref.dose_limits": 12, "ref.msp_procurement": 6,
    "ref.glossary": 32, "ref.schemes": 3, "ref.depots": 8,
    "market.mandi_prices": 364, "ops.depot_inventory": 120, "ops.cold_storage": 8,
    "farmer.farmers": 40, "farmer.orders": 80, "farmer.storage_bookings": 2,
    "farmer.loans": 32, "farmer.ledger": 239, "farmer.insurance_claims": 13,
    "farmer.subsidy_applications": 2, "app.staff": 13,
}

# Event dates that must not be in the future. Plan dates (next restock, next due,
# expected delivery, booking end) are allowed to be after the fixed date.
FUTURE_EVENT_DATES = [
    ("farmer.orders", "ordered_on"),
    ("farmer.orders", "delivered_on"),
    ("farmer.ledger", "date"),
    ("farmer.insurance_claims", "loss_reported_on"),
    ("farmer.insurance_claims", "paid_on"),
    ("farmer.subsidy_applications", "applied_on"),
    ("farmer.subsidy_applications", "paid_on"),
]

ORPHANS = [
    ("farmer.orders", "farmer_id", "farmer.farmers", "farmer_id"),
    ("farmer.storage_bookings", "farmer_id", "farmer.farmers", "farmer_id"),
    ("farmer.loans", "farmer_id", "farmer.farmers", "farmer_id"),
    ("farmer.ledger", "farmer_id", "farmer.farmers", "farmer_id"),
    ("farmer.insurance_claims", "farmer_id", "farmer.farmers", "farmer_id"),
    ("farmer.subsidy_applications", "farmer_id", "farmer.farmers", "farmer_id"),
    ("farmer.orders", "depot_id", "ref.depots", "depot_id"),
    ("farmer.subsidy_applications", "scheme_id", "ref.schemes", "scheme_id"),
]


def _dsn() -> str:
    return (
        f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
        f"port={os.getenv('POSTGRES_PORT', '5432')} "
        f"dbname={os.getenv('POSTGRES_DB', 'kisanvaani')} "
        f"user={os.getenv('POSTGRES_USER', 'kisanvaani')} "
        f"password={os.getenv('POSTGRES_PASSWORD', 'change_me_local')}"
    )


def _data_dir() -> Path:
    env_dir = os.getenv("DATA_PACK_DIR")
    if env_dir:
        return Path(env_dir)
    # Local run: repo root is five levels up from app/seed/load.py.
    return Path(__file__).resolve().parents[4]


def run_sql_file(conn: psycopg.Connection, path: Path) -> None:
    """Execute a whole .sql file (multiple statements, dollar quoting) as one."""
    text = path.read_text(encoding="utf-8")
    # ClientCursor uses the simple query protocol, so one call runs a whole file
    # including multiple statements and dollar-quoted DO blocks.
    with psycopg.ClientCursor(conn) as cur:
        cur.execute(text)


def ensure_app_role(conn: psycopg.Connection, password: str) -> None:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_ROLE,))
        exists = cur.fetchone() is not None
        if exists:
            cur.execute(sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(
                sql.Identifier(APP_ROLE), sql.Literal(password)))
        else:
            cur.execute(sql.SQL("CREATE ROLE {} WITH LOGIN PASSWORD {}").format(
                sql.Identifier(APP_ROLE), sql.Literal(password)))


def load_table(conn: psycopg.Connection, spec: TableSpec, data_dir: Path) -> int:
    path = data_dir / "structured" / f"{spec.csv}.csv"
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [
            [convert(raw.get(col.name), col.kind) for col in spec.columns]
            for raw in reader
        ]

    columns = [col.name for col in spec.columns]
    with conn.cursor() as cur:
        cur.execute(sql.SQL("TRUNCATE {} RESTART IDENTITY CASCADE").format(
            sql.SQL(spec.table)))
        if rows:
            cur.executemany(
                sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                    sql.SQL(spec.table),
                    sql.SQL(", ").join(map(sql.Identifier, columns)),
                    sql.SQL(", ").join([sql.Placeholder()] * len(columns)),
                ),
                rows,
            )
    return len(rows)


def load_chemical_aliases(conn: psycopg.Connection) -> int:
    """Derive lowercase alias rows from the pipe-separated chemicals.aliases."""
    with conn.cursor() as cur:
        cur.execute("TRUNCATE ref.chemical_aliases")
        cur.execute("SELECT chemical, aliases FROM ref.chemicals")
        pairs: list[tuple[str, str]] = []
        for chemical, aliases in cur.fetchall():
            if not aliases:
                continue
            for alias in str(aliases).split("|"):
                norm = alias.strip().lower()
                if norm:
                    pairs.append((norm, chemical))
        if pairs:
            cur.executemany(
                "INSERT INTO ref.chemical_aliases (alias_norm, chemical, source) "
                "VALUES (%s, %s, 'aliases') ON CONFLICT (alias_norm) DO NOTHING",
                pairs,
            )
    return len(pairs)


def count(conn: psycopg.Connection, table: str) -> int:
    with conn.cursor() as cur:
        cur.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.SQL(table)))
        return int(cur.fetchone()[0])


def log_issue(conn, table: str, row_ref: str, issue_type: str, detail: str, action: str = "flagged") -> None:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO app.data_quality_issues "
            "(source, table_name, row_ref, issue_type, detail, action) "
            "VALUES ('seed', %s, %s, %s, %s, %s)",
            (table, row_ref, issue_type, detail, action),
        )


def run_quality_checks(conn: psycopg.Connection, counts: dict[str, int]) -> list[str]:
    findings: list[str] = []

    # Row counts vs the pack documentation.
    for table, expected in EXPECTED_COUNTS.items():
        actual = counts.get(table, 0)
        if actual != expected:
            detail = f"expected {expected}, loaded {actual}"
            log_issue(conn, table, "-", "row_count", detail)
            findings.append(f"row_count {table}: {detail}")

    # D-24: staff count 13 vs 14 in the pack docs.
    if counts.get("app.staff") != 14:
        log_issue(conn, "app.staff", "-", "staff_count", f"loaded {counts.get('app.staff')}, docs mention 13 or 14")

    # Future event dates.
    for table, column in FUTURE_EVENT_DATES:
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL("SELECT count(*) FROM {} WHERE {} > %s").format(
                    sql.SQL(table), sql.Identifier(column)),
                (FIXED_TODAY,),
            )
            future = int(cur.fetchone()[0])
        if future:
            log_issue(conn, table, column, "future_date", f"{future} row(s) after {FIXED_TODAY}")
            findings.append(f"future_date {table}.{column}: {future}")

    # Orphan foreign keys (logged, not enforced).
    for child, fk, parent, parent_key in ORPHANS:
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL(
                    "SELECT count(*) FROM {child} c WHERE c.{fk} IS NOT NULL "
                    "AND NOT EXISTS (SELECT 1 FROM {parent} p WHERE p.{pk} = c.{fk})"
                ).format(
                    child=sql.SQL(child), fk=sql.Identifier(fk),
                    parent=sql.SQL(parent), pk=sql.Identifier(parent_key),
                )
            )
            orphans = int(cur.fetchone()[0])
        if orphans:
            log_issue(conn, child, fk, "orphan", f"{orphans} value(s) not in {parent}")
            findings.append(f"orphan {child}.{fk}: {orphans}")

    # Duplicate primary keys per table.
    for spec in SPECS:
        if not spec.key:
            continue
        grouped = sql.SQL(", ").join(map(sql.Identifier, spec.key))
        with conn.cursor() as cur:
            cur.execute(
                sql.SQL("SELECT count(*) FROM (SELECT {cols} FROM {table} GROUP BY {cols} HAVING count(*) > 1) d").format(
                    cols=grouped, table=sql.SQL(spec.table))
            )
            dup_groups = int(cur.fetchone()[0])
        if dup_groups:
            log_issue(conn, spec.table, ",".join(spec.key), "duplicate_key", f"{dup_groups} duplicate key group(s)")
            findings.append(f"duplicate_key {spec.table}: {dup_groups}")

    return findings


def main() -> None:
    data_dir = _data_dir()
    if not (data_dir / "structured").is_dir():
        raise SystemExit(f"data pack not found at {data_dir} (set DATA_PACK_DIR)")

    app_password = os.getenv("APP_DB_PASSWORD", "change_me_local")

    conn = psycopg.connect(_dsn(), autocommit=True)
    try:
        ensure_app_role(conn, app_password)
        run_sql_file(conn, SQL_DIR / "001_schema.sql")
        run_sql_file(conn, SQL_DIR / "002_rls.sql")

        with conn.cursor() as cur:
            cur.execute("TRUNCATE app.data_quality_issues RESTART IDENTITY")
            cur.execute("TRUNCATE app.quarantined_rows RESTART IDENTITY")

        counts: dict[str, int] = {}
        for spec in SPECS:
            counts[spec.table] = load_table(conn, spec, data_dir)

        alias_count = load_chemical_aliases(conn)
        findings = run_quality_checks(conn, counts)

        print("seed complete")
        for table in sorted(counts):
            print(f"  {table}: {counts[table]}")
        print(f"  ref.chemical_aliases: {alias_count}")
        print(f"  data quality findings: {len(findings)}")
        for line in findings:
            print(f"    - {line}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
