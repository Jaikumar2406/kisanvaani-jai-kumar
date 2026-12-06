"""Write DATA_QUALITY.md from the database after `seed` (P05).

Usage:
    python scripts/make_quality_report.py

If Postgres is not reachable from the host (the compose file keeps 5432
internal), the script reads the same rows through `docker compose exec`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_SERVICE = ROOT / "services" / "data-service"
if str(DATA_SERVICE) not in sys.path:
    sys.path.insert(0, str(DATA_SERVICE))

from app.seed.report import fetch_report_data, render_report  # noqa: E402

OUTPUT = ROOT / "DATA_QUALITY.md"
SQL = """
SELECT json_build_object(
  'issues', coalesce((
    SELECT json_agg(json_build_object(
      'source', source, 'table_name', table_name, 'row_ref', row_ref,
      'issue_type', issue_type, 'detail', detail, 'action', action
    ) ORDER BY issue_id)
    FROM app.data_quality_issues
  ), '[]'::json),
  'quarantine', coalesce((
    SELECT json_agg(json_build_object(
      'source', source, 'row_ref', row_ref, 'reason', reason
    ) ORDER BY id)
    FROM app.quarantined_rows
  ), '[]'::json)
)::text;
"""


def _from_host() -> dict | None:
    try:
        import psycopg
    except Exception:  # noqa: BLE001
        return None
    try:
        conn = psycopg.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=os.getenv("POSTGRES_PORT", "5432"),
            dbname=os.getenv("POSTGRES_DB", "kisanvaani"),
            user=os.getenv("POSTGRES_USER", "kisanvaani"),
            password=os.getenv("POSTGRES_PASSWORD", "change_me_local"),
            connect_timeout=2,
        )
    except Exception:  # noqa: BLE001
        return None
    try:
        return fetch_report_data(conn)
    finally:
        conn.close()


def _from_docker() -> dict | None:
    user = os.getenv("POSTGRES_USER", "kisanvaani")
    db = os.getenv("POSTGRES_DB", "kisanvaani")
    command = [
        "docker", "compose", "exec", "-T", "postgres",
        "psql", "-U", user, "-d", db, "-At", "-c", SQL,
    ]
    try:
        result = subprocess.run(
            command, cwd=ROOT, capture_output=True, text=True, timeout=30, check=True
        )
    except Exception:  # noqa: BLE001
        return None
    text = result.stdout.strip()
    return json.loads(text) if text else None


def main() -> None:
    data = _from_host() or _from_docker()
    if data is None:
        raise SystemExit(
            "could not read app.data_quality_issues; run seed first and keep Postgres up"
        )
    report = render_report(
        data,
        generated_for=os.getenv("FIXED_NOW", "2026-12-01T21:30:00+05:30")[:10],
    )
    OUTPUT.write_text(report + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT} ({len(data['issues'])} issues, {len(data['quarantine'])} quarantined)")


if __name__ == "__main__":
    main()
