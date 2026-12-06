# DATA_QUALITY

Generated from `app.data_quality_issues` and `app.quarantined_rows` after `seed` (fixed clock 2026-12-01).

## Summary

- Rows read: **983**; kept: **979**; quarantined: **4**.
- Findings: **9** (flagged 3, kept 2, quarantined 4).
- Quarantined rows never reach the tools or the assistant; details stay in the database, not in this report.

## Row counts before and after cleaning

| Table | Read | Kept | Quarantined |
|---|---:|---:|---:|
| `app.staff` | 13 | 13 | 0 |
| `farmer.farmers` | 40 | 40 | 0 |
| `farmer.insurance_claims` | 13 | 13 | 0 |
| `farmer.ledger` | 239 | 239 | 0 |
| `farmer.loans` | 32 | 32 | 0 |
| `farmer.orders` | 80 | 76 | 4 |
| `farmer.storage_bookings` | 2 | 2 | 0 |
| `farmer.subsidy_applications` | 2 | 2 | 0 |
| `market.mandi_prices` | 364 | 364 | 0 |
| `ops.cold_storage` | 8 | 8 | 0 |
| `ops.depot_inventory` | 120 | 120 | 0 |
| `ref.chemicals` | 9 | 9 | 0 |
| `ref.depots` | 8 | 8 | 0 |
| `ref.dose_limits` | 12 | 12 | 0 |
| `ref.glossary` | 32 | 32 | 0 |
| `ref.msp_procurement` | 6 | 6 | 0 |
| `ref.schemes` | 3 | 3 | 0 |

### Quarantined rows by table

| Table | Rows |
|---|---:|
| `farmer.orders` | 4 |

## Findings and handling

### Quarantined rows (4)

**Handling:** Rejected before insert. The raw row stays in `app.quarantined_rows`; tools never see it.

| Table | Row | Detail | Action |
|---|---|---|---|
| `farmer.orders` | `O00012` | delivered_on 2026-12-04 is after 2026-12-01 | quarantined |
| `farmer.orders` | `O00046` | delivered_on 2026-12-02 is after 2026-12-01 | quarantined |
| `farmer.orders` | `O00061` | delivered_on 2026-12-03 is after 2026-12-01 | quarantined |
| `farmer.orders` | `O00065` | delivered_on 2026-12-02 is after 2026-12-01 | quarantined |

### Coverage gaps (1)

**Handling:** No source document. Knowledge questions return `no_knowledge` and escalate.

| Table | Row | Detail | Action |
|---|---|---|---|
| `rag.documents` | `turmeric` | no turmeric guide in the pack; questions must escalate | flagged |

### Crop/season checks (1)

**Handling:** Flagged for review; the claim is not edited.

| Table | Row | Detail | Action |
|---|---|---|---|
| `farmer.insurance_claims` | `CL0006` | wheat is not a kharif crop (season kharif 2026) | flagged |

### Staff count (1)

**Handling:** Pack documentation disagrees (13 vs 14). Recorded rather than invented.

| Table | Row | Detail | Action |
|---|---|---|---|
| `app.staff` | `-` | loaded 13, docs mention 13 or 14 | flagged |

### Stale feed records (1)

**Handling:** Kept. The feed connector marks `stale=true` and answers carry a caveat.

| Table | Row | Detail | Action |
|---|---|---|---|
| `feed.prices_latest` | `groundnut/Erode` | dated 2026-11-24; stale_test=True | kept |

### Superseded documents (1)

**Handling:** Kept. Indexed with `is_current=false`; cited only when history is asked for.

| Table | Row | Detail | Action |
|---|---|---|---|
| `rag.documents` | `KB-SCH-DRIP-2025` | superseded by KB-SCH-DRIP-2026 | kept |

## Known pack conditions that are not row errors

- Mandis are closed on Sundays. Missing Sunday rows are expected, not an error.
- The 2025 drip subsidy circular is superseded by the 2026 circular.
- There is no turmeric guide; those questions must escalate instead of guessing.
- Synthetic feeds are used for weather and prices; stale values are labelled at answer time.

