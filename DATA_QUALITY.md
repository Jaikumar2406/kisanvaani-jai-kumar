# DATA_QUALITY

Generated from `app.data_quality_issues` and `app.quarantined_rows` after `seed` (fixed clock 2026-12-01).

## Summary

- Rows read: **983**; kept: **979**; quarantined: **4**.
- Findings: **39** (flagged 3, kept 32, quarantined 4).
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

### Late orders without a delay reason (30)

**Handling:** Kept. The orders tool adds the days late, and the answer tells the farmer the order is late, that no reason is recorded, and that their field officer can check it.

| Table | Row | Detail | Action |
|---|---|---|---|
| `farmer.orders` | `O00003` | dispatched, expected 2026-11-12 (19 days ago), no delay_reason | kept |
| `farmer.orders` | `O00004` | packed, expected 2026-11-28 (3 days ago), no delay_reason | kept |
| `farmer.orders` | `O00005` | placed, expected 2026-11-05 (26 days ago), no delay_reason | kept |
| `farmer.orders` | `O00010` | dispatched, expected 2026-11-01 (30 days ago), no delay_reason | kept |
| `farmer.orders` | `O00015` | placed, expected 2026-11-22 (9 days ago), no delay_reason | kept |
| `farmer.orders` | `O00016` | placed, expected 2026-11-25 (6 days ago), no delay_reason | kept |
| `farmer.orders` | `O00019` | dispatched, expected 2026-11-02 (29 days ago), no delay_reason | kept |
| `farmer.orders` | `O00020` | packed, expected 2026-11-17 (14 days ago), no delay_reason | kept |
| `farmer.orders` | `O00021` | dispatched, expected 2026-11-03 (28 days ago), no delay_reason | kept |
| `farmer.orders` | `O00022` | dispatched, expected 2026-11-22 (9 days ago), no delay_reason | kept |
| `farmer.orders` | `O00024` | dispatched, expected 2026-11-06 (25 days ago), no delay_reason | kept |
| `farmer.orders` | `O00025` | dispatched, expected 2026-11-20 (11 days ago), no delay_reason | kept |
| `farmer.orders` | `O00029` | dispatched, expected 2026-11-03 (28 days ago), no delay_reason | kept |
| `farmer.orders` | `O00031` | packed, expected 2026-11-04 (27 days ago), no delay_reason | kept |
| `farmer.orders` | `O00033` | packed, expected 2026-11-02 (29 days ago), no delay_reason | kept |
| `farmer.orders` | `O00037` | placed, expected 2026-11-26 (5 days ago), no delay_reason | kept |
| `farmer.orders` | `O00038` | placed, expected 2026-11-19 (12 days ago), no delay_reason | kept |
| `farmer.orders` | `O00041` | packed, expected 2026-11-20 (11 days ago), no delay_reason | kept |
| `farmer.orders` | `O00044` | packed, expected 2026-11-25 (6 days ago), no delay_reason | kept |
| `farmer.orders` | `O00047` | placed, expected 2026-11-22 (9 days ago), no delay_reason | kept |
| `farmer.orders` | `O00049` | placed, expected 2026-11-01 (30 days ago), no delay_reason | kept |
| `farmer.orders` | `O00050` | placed, expected 2026-11-22 (9 days ago), no delay_reason | kept |
| `farmer.orders` | `O00057` | placed, expected 2026-11-14 (17 days ago), no delay_reason | kept |
| `farmer.orders` | `O00062` | placed, expected 2026-11-01 (30 days ago), no delay_reason | kept |
| `farmer.orders` | `O00067` | dispatched, expected 2026-11-11 (20 days ago), no delay_reason | kept |
| `farmer.orders` | `O00069` | packed, expected 2026-11-03 (28 days ago), no delay_reason | kept |
| `farmer.orders` | `O00073` | packed, expected 2026-11-15 (16 days ago), no delay_reason | kept |
| `farmer.orders` | `O00074` | placed, expected 2026-11-30 (1 days ago), no delay_reason | kept |
| `farmer.orders` | `O00075` | placed, expected 2026-11-24 (7 days ago), no delay_reason | kept |
| `farmer.orders` | `O00077` | packed, expected 2026-11-09 (22 days ago), no delay_reason | kept |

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

