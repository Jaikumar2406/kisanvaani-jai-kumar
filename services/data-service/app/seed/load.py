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
import json
import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from .cleaner import (
    ORPHAN_PARENTS,
    CleanResult,
    QualityIssue,
    Quarantine,
    clean_rows,
    staff_alignment_issues,
)
from .parse import convert

BASE_DIR = Path(__file__).resolve().parents[2]  # services/data-service
SQL_DIR = BASE_DIR / "sql"
FIXED_TODAY = date(2026, 12, 1)
APP_ROLE = "kv_app"
PRICE_STALE_DAYS = 2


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

# Event dates that must not be in the future are enforced by cleaner.py.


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


def read_table(spec: TableSpec, data_dir: Path) -> list[dict]:
    path = data_dir / "structured" / f"{spec.csv}.csv"
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def insert_rows(conn: psycopg.Connection, spec: TableSpec, rows: list[dict]) -> None:
    columns = [col.name for col in spec.columns]
    values = [
        [convert(row.get(col.name), col.kind) for col in spec.columns]
        for row in rows
    ]
    with conn.cursor() as cur:
        cur.execute(sql.SQL("TRUNCATE {} RESTART IDENTITY CASCADE").format(
            sql.SQL(spec.table)))
        if values:
            cur.executemany(
                sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                    sql.SQL(spec.table),
                    sql.SQL(", ").join(map(sql.Identifier, columns)),
                    sql.SQL(", ").join([sql.Placeholder()] * len(columns)),
                ),
                values,
            )


def orphan_checker(conn: psycopg.Connection, table: str):
    parents = {field: parent for field, parent in ORPHAN_PARENTS.get(table, [])}
    cache: dict[str, set[str]] = {}

    def missing(field: str, value: str) -> bool:
        parent = parents.get(field)
        if parent is None:
            return False
        if parent not in cache:
            with conn.cursor() as cur:
                cur.execute(sql.SQL("SELECT {} FROM {}").format(
                    sql.Identifier(field), sql.SQL(parent)))
                cache[parent] = {str(row[0]) for row in cur.fetchall()}
        return value not in cache[parent]

    return missing


def store_issues(conn: psycopg.Connection, issues: list[QualityIssue]) -> None:
    if not issues:
        return
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO app.data_quality_issues "
            "(source, table_name, row_ref, issue_type, detail, action) "
            "VALUES ('seed', %s, %s, %s, %s, %s)",
            [(i.table_name, i.row_ref, i.issue_type, i.detail, i.action) for i in issues],
        )


def store_quarantine(conn: psycopg.Connection, rows: list[Quarantine]) -> None:
    if not rows:
        return
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO app.quarantined_rows (source, row_ref, raw, reason) "
            "VALUES (%s, %s, %s, %s)",
            [(q.source, q.row_ref, Jsonb(q.raw), q.reason) for q in rows],
        )


def load_table(
    conn: psycopg.Connection,
    spec: TableSpec,
    data_dir: Path,
    fixed_today: date,
) -> CleanResult:
    raw_rows = read_table(spec, data_dir)
    result = clean_rows(
        table=spec.table,
        columns={col.name: col.kind for col in spec.columns},
        key=spec.key,
        rows=raw_rows,
        fixed_today=fixed_today,
        orphan_check=orphan_checker(conn, spec.table),
        fallback_ref=spec.columns[0].name if spec.columns else "",
    )
    store_issues(conn, result.issues)
    store_quarantine(conn, result.quarantined)
    insert_rows(conn, spec, result.rows)
    return result


DOCUMENT_COLUMNS = (
    "doc_id", "path", "title", "format", "language", "domain", "state", "crop", "version",
    "effective_from", "supersedes", "superseded_by", "publisher",
)


def load_documents(conn: psycopg.Connection, data_dir: Path) -> int:
    """The document register for the admin screen (P43): one row per manifest entry.

    A document is current unless another one supersedes it. Chunks live in Qdrant;
    this table only lists versions.
    """
    manifest_path = data_dir / "knowledge" / "manifest.csv"
    if not manifest_path.is_file():
        return 0
    with manifest_path.open("r", encoding="utf-8", newline="") as handle:
        documents = list(csv.DictReader(handle))
    rows = []
    for doc in documents:
        values = [(doc.get(column) or "").strip() or None for column in DOCUMENT_COLUMNS]
        rows.append((*values, not (doc.get("superseded_by") or "").strip()))
    with conn.cursor() as cur:
        cur.execute("TRUNCATE app.documents")
        cur.executemany(
            f"INSERT INTO app.documents ({', '.join(DOCUMENT_COLUMNS)}, is_current) "
            f"VALUES ({', '.join(['%s'] * (len(DOCUMENT_COLUMNS) + 1))})",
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


def run_quality_checks(
    conn: psycopg.Connection,
    read_counts: dict[str, int],
    kept_counts: dict[str, int],
) -> list[str]:
    findings: list[str] = []

    # Row counts vs the pack documentation, measured before cleaning.
    for table, expected in EXPECTED_COUNTS.items():
        actual = read_counts.get(table, 0)
        if actual != expected:
            detail = f"expected {expected}, read {actual}"
            log_issue(conn, table, "-", "row_count", detail)
            findings.append(f"row_count {table}: {detail}")

    # Before/after counts make the cleaner's effect visible in DATA_QUALITY.md.
    for table in sorted(read_counts):
        kept = kept_counts.get(table, 0)
        read = read_counts[table]
        detail = f"read {read}; kept {kept}; quarantined {read - kept}"
        log_issue(conn, table, "-", "load_counts", detail, "kept")
        if kept != read:
            findings.append(f"load_counts {table}: {detail}")

    # D-24: staff count 13 vs 14 in the pack docs.
    if read_counts.get("app.staff") != 14:
        log_issue(
            conn, "app.staff", "-", "staff_count",
            f"loaded {read_counts.get('app.staff')}, docs mention 13 or 14",
        )

    findings.extend(_check_claims(conn))
    findings.extend(_check_late_orders(conn))
    findings.extend(_check_staff_alignment(conn))
    return findings


def _check_claims(conn: psycopg.Connection) -> list[str]:
    findings: list[str] = []
    with conn.cursor() as cur:
        cur.execute(
            "SELECT claim_id, crop, season, sum_insured_rs, assessed_loss_pct, "
            "approved_amount_rs, status, paid_on, rejection_reason "
            "FROM farmer.insurance_claims ORDER BY claim_id"
        )
        rows = cur.fetchall()

    previous_id = ""
    for claim_id, crop, season, insured, loss_pct, approved, status, paid_on, reason in rows:
        if claim_id < previous_id:
            log_issue(conn, "farmer.insurance_claims", claim_id, "id_order", "claim ids are not ascending")
            findings.append(f"id_order farmer.insurance_claims: {claim_id}")
        previous_id = claim_id

        if insured is not None and loss_pct is not None and approved is not None:
            expected = float(insured) * float(loss_pct) / 100
            if abs(expected - float(approved)) > 1:
                log_issue(
                    conn, "farmer.insurance_claims", claim_id, "claim_amount",
                    f"approved {approved} != sum insured x assessed loss ({expected:.0f})",
                )
                findings.append(f"claim_amount {claim_id}: {approved} vs {expected:.0f}")
        if status == "paid" and not paid_on:
            log_issue(conn, "farmer.insurance_claims", claim_id, "paid_without_date", "status paid but paid_on is empty")
            findings.append(f"paid_without_date {claim_id}")
        if status == "rejected" and not reason:
            log_issue(conn, "farmer.insurance_claims", claim_id, "rejected_without_reason", "status rejected but rejection_reason is empty")
            findings.append(f"rejected_without_reason {claim_id}")

        # Wheat is a rabi crop; a kharif claim is worth a human look.
        if str(crop or "").lower() == "wheat" and "kharif" in str(season or "").lower():
            log_issue(
                conn, "farmer.insurance_claims", claim_id, "crop_season",
                f"wheat is not a kharif crop (season {season})",
            )
            findings.append(f"crop_season {claim_id}")
    return findings


def _check_late_orders(conn: psycopg.Connection) -> list[str]:
    """Undelivered orders past their expected date with no delay reason (kept; answers say they are late)."""

    with conn.cursor() as cur:
        cur.execute(
            "SELECT order_id, status, expected_delivery FROM farmer.orders "
            "WHERE status IN ('placed', 'packed', 'dispatched') AND expected_delivery < %s "
            "AND coalesce(delay_reason, '') = '' ORDER BY order_id",
            (FIXED_TODAY,),
        )
        rows = cur.fetchall()
    for order_id, status, expected in rows:
        days = (FIXED_TODAY - expected).days
        log_issue(
            conn, "farmer.orders", order_id, "late_no_reason",
            f"{status}, expected {expected.isoformat()} ({days} days ago), no delay_reason", "kept",
        )
    return [f"late_no_reason {row[0]}" for row in rows]


def _check_staff_alignment(conn: psycopg.Connection) -> list[str]:
    with conn.cursor() as cur:
        cur.execute("SELECT staff_id, district FROM app.staff")
        staff = {row[0]: str(row[1] or "").strip().lower() for row in cur.fetchall()}
        cur.execute("SELECT farmer_id, field_officer_id, district FROM farmer.farmers")
        farmers = cur.fetchall()

    issues = staff_alignment_issues(staff, farmers)
    store_issues(conn, issues)
    return [f"officer_mismatch {issue.row_ref}" for issue in issues]


def run_external_checks(conn: psycopg.Connection, data_dir: Path) -> list[str]:
    """Flag stale feed rows and document version gaps (kept, handled at answer time)."""
    findings: list[str] = []

    prices_path = data_dir / "feeds" / "prices_latest.json"
    if prices_path.is_file():
        payload = json.loads(prices_path.read_text(encoding="utf-8"))
        for record in payload.get("records") or []:
            record_date = str(record.get("date") or "")
            stale_by_age = False
            try:
                stale_by_age = (
                    FIXED_TODAY - date.fromisoformat(record_date[:10])
                ).days > PRICE_STALE_DAYS
            except ValueError:
                stale_by_age = True
            if record.get("stale_test") or stale_by_age:
                ref = f"{record.get('commodity')}/{record.get('mandi') or record.get('district')}"
                log_issue(
                    conn, "feed.prices_latest", ref, "stale_feed",
                    f"dated {record_date}; stale_test={bool(record.get('stale_test'))}",
                    "kept",
                )
                findings.append(f"stale_feed {ref}")

    manifest_path = data_dir / "knowledge" / "manifest.csv"
    if manifest_path.is_file():
        with manifest_path.open("r", encoding="utf-8", newline="") as handle:
            documents = list(csv.DictReader(handle))
        for doc in documents:
            if doc.get("superseded_by"):
                log_issue(
                    conn, "rag.documents", doc.get("doc_id") or "", "superseded_document",
                    f"superseded by {doc['superseded_by']}", "kept",
                )
                findings.append(f"superseded_document {doc.get('doc_id')}")
        crops = {str(doc.get("crop") or "").strip().lower() for doc in documents}
        if "turmeric" not in crops:
            log_issue(
                conn, "rag.documents", "turmeric", "coverage_gap",
                "no turmeric guide in the pack; questions must escalate", "flagged",
            )
            findings.append("coverage_gap turmeric")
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
        run_sql_file(conn, SQL_DIR / "003_tickets.sql")
        run_sql_file(conn, SQL_DIR / "004_admin.sql")
        run_sql_file(conn, SQL_DIR / "005_accounts.sql")

        with conn.cursor() as cur:
            cur.execute("TRUNCATE app.data_quality_issues RESTART IDENTITY")
            cur.execute("TRUNCATE app.quarantined_rows RESTART IDENTITY")

        read_counts: dict[str, int] = {}
        kept_counts: dict[str, int] = {}
        for spec in SPECS:
            result = load_table(conn, spec, data_dir, FIXED_TODAY)
            read_counts[spec.table] = result.read_count
            kept_counts[spec.table] = result.kept_count

        alias_count = load_chemical_aliases(conn)
        document_count = load_documents(conn, data_dir)
        findings = run_quality_checks(conn, read_counts, kept_counts)
        findings.extend(run_external_checks(conn, data_dir))

        print("seed complete")
        for table in sorted(read_counts):
            print(f"  {table}: {kept_counts[table]}/{read_counts[table]} kept")
        print(f"  ref.chemical_aliases: {alias_count}")
        print(f"  app.documents: {document_count}")
        print(f"  data quality findings: {len(findings)}")
        for line in findings:
            print(f"    - {line}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
