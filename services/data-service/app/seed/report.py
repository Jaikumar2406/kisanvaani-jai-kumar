"""Render DATA_QUALITY.md from the cleaner's findings (P05)."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Any

COUNT_RE = re.compile(r"read (\d+); kept (\d+); quarantined (\d+)")

HANDLING = {
    "quarantined_row": "Rejected before insert. The raw row stays in `app.quarantined_rows`; tools never see it.",
    "duplicate_key": "Dropped the duplicate and kept the last row, as the schema requires.",
    "duplicate_row": "Dropped the exact duplicate before insert.",
    "whitespace": "Normalised before insert. Only spacing changed; names are not re-cased.",
    "unit_normalised": "Converted to the canonical unit before insert.",
    "unit_mismatch": "Rejected rather than guessed; the row is quarantined.",
    "officer_mismatch": "Kept and flagged (D-14). Officer scope still uses the officer's district.",
    "stale_feed": "Kept. The feed connector marks `stale=true` and answers carry a caveat.",
    "superseded_document": "Kept. Indexed with `is_current=false`; cited only when history is asked for.",
    "coverage_gap": "No source document. Knowledge questions return `no_knowledge` and escalate.",
    "row_count": "Read count differs from the pack documentation; review the source file.",
    "staff_count": "Pack documentation disagrees (13 vs 14). Recorded rather than invented.",
    "claim_amount": "Flagged for a human check; tools still show the stored amount.",
    "paid_without_date": "Flagged; status and amount are still returned as stored.",
    "rejected_without_reason": "Flagged; status is still returned as stored.",
    "crop_season": "Flagged for review; the claim is not edited.",
    "id_order": "Flagged only; the ids are still returned as stored.",
    "late_no_reason": "Kept. The orders tool adds the days late, and the answer tells the farmer the order is late, that no reason is recorded, and that their field officer can check it.",
}

TITLES = {
    "quarantined_row": "Quarantined rows",
    "duplicate_key": "Duplicate keys",
    "duplicate_row": "Duplicate rows",
    "whitespace": "Whitespace normalised",
    "unit_normalised": "Units normalised",
    "unit_mismatch": "Unknown units",
    "officer_mismatch": "Officer/district mismatches",
    "stale_feed": "Stale feed records",
    "superseded_document": "Superseded documents",
    "coverage_gap": "Coverage gaps",
    "row_count": "Row-count mismatches",
    "staff_count": "Staff count",
    "claim_amount": "Claim amount checks",
    "paid_without_date": "Paid claims without a date",
    "rejected_without_reason": "Rejected claims without a reason",
    "crop_season": "Crop/season checks",
    "id_order": "Non-ascending ids",
    "late_no_reason": "Late orders without a delay reason",
}


def fetch_report_data(conn) -> dict[str, Any]:
    issues = [
        {
            "source": row[0], "table_name": row[1], "row_ref": row[2],
            "issue_type": row[3], "detail": row[4], "action": row[5],
        }
        for row in conn.execute(
            "SELECT source, table_name, row_ref, issue_type, detail, action "
            "FROM app.data_quality_issues ORDER BY issue_id"
        ).fetchall()
    ]
    quarantine = [
        {"source": row[0], "row_ref": row[1], "reason": row[2]}
        for row in conn.execute(
            "SELECT source, row_ref, reason FROM app.quarantined_rows ORDER BY id"
        ).fetchall()
    ]
    return {"issues": issues, "quarantine": quarantine}


def _counts(issues: list[dict]) -> dict[str, tuple[int, int, int]]:
    counts: dict[str, tuple[int, int, int]] = {}
    for issue in issues:
        if issue["issue_type"] != "load_counts":
            continue
        match = COUNT_RE.search(issue["detail"])
        if match:
            counts[issue["table_name"]] = tuple(int(part) for part in match.groups())
    return counts


def render_report(data: dict[str, Any], *, generated_for: str = "2026-12-01") -> str:
    issues = data.get("issues") or []
    quarantine = data.get("quarantine") or []
    counts = _counts(issues)
    by_type: dict[str, list[dict]] = defaultdict(list)
    for issue in issues:
        if issue["issue_type"] != "load_counts":
            by_type[issue["issue_type"]].append(issue)

    total_read = sum(read for read, _, _ in counts.values())
    total_kept = sum(kept for _, kept, _ in counts.values())
    total_quarantined = len(quarantine)
    actions = Counter(issue["action"] for issue in issues if issue["issue_type"] != "load_counts")

    lines = [
        "# DATA_QUALITY",
        "",
        f"Generated from `app.data_quality_issues` and `app.quarantined_rows` after `seed` "
        f"(fixed clock {generated_for}).",
        "",
        "## Summary",
        "",
        f"- Rows read: **{total_read}**; kept: **{total_kept}**; quarantined: **{total_quarantined}**.",
        f"- Findings: **{len(issues) - len(counts)}** ("
        + ", ".join(f"{action} {count}" for action, count in sorted(actions.items()))
        + ").",
        "- Quarantined rows never reach the tools or the assistant; details stay in the database, "
        "not in this report.",
        "",
        "## Row counts before and after cleaning",
        "",
        "| Table | Read | Kept | Quarantined |",
        "|---|---:|---:|---:|",
    ]
    for table in sorted(counts):
        read, kept, dropped = counts[table]
        lines.append(f"| `{table}` | {read} | {kept} | {dropped} |")

    if quarantine:
        lines += ["", "### Quarantined rows by table", "", "| Table | Rows |", "|---|---:|"]
        for table, number in sorted(Counter(row["source"] for row in quarantine).items()):
            lines.append(f"| `{table}` | {number} |")

    lines += ["", "## Findings and handling", ""]
    if not by_type:
        lines.append("No findings. Every row passed the cleaner.")
    for issue_type in sorted(by_type, key=lambda name: (-len(by_type[name]), name)):
        rows = by_type[issue_type]
        lines += [
            f"### {TITLES.get(issue_type, issue_type)} ({len(rows)})",
            "",
            f"**Handling:** {HANDLING.get(issue_type, 'Flagged for review.')}",
            "",
            "| Table | Row | Detail | Action |",
            "|---|---|---|---|",
        ]
        for issue in rows[:50]:
            detail = str(issue["detail"]).replace("|", "\\|")
            lines.append(
                f"| `{issue['table_name']}` | `{issue['row_ref']}` | {detail} | {issue['action']} |"
            )
        if len(rows) > 50:
            lines.append(f"| … | … | {len(rows) - 50} more | … |")
        lines.append("")

    lines += [
        "## Known pack conditions that are not row errors",
        "",
        "- Mandis are closed on Sundays. Missing Sunday rows are expected, not an error.",
        "- The 2025 drip subsidy circular is superseded by the 2026 circular.",
        "- There is no turmeric guide; those questions must escalate instead of guessing.",
        "- Synthetic feeds are used for weather and prices; stale values are labelled at answer time.",
        "",
    ]
    return "\n".join(lines)
