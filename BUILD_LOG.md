> **Note (5 Dec):** written for the v1 stack. Where it names Pinecone, Vite or a hand-written orchestrator, `docs/ARCHITECTURE.md` and `docs/TECH_STACK.md` are authoritative.

# BUILD_LOG

Status key: todo | built (waiting for your check) | approved

| Phase | Title | Status | Checked on |
|---|---|---|---|
| P00 | Scaffold and infrastructure | built (M0, waiting for your check) | |
| P01 | Profile the data pack | built (M1a, waiting for your check) | |
| P02 | Database schema and reference tables | built (M1a, waiting for your check) | |
| P03 | Market and operations tables | built (M1a, waiting for your check) | |
| P04 | Farmer, staff and private tables | built (M1a, waiting for your check) | |
| P05 | Data cleaner and quality report | todo (basic checks live in the seed) | |
| P06 | Row-level security | built (M1a, waiting for your check) | |
| P07 | Feed connectors with cache | todo | |
| P08 | Market tools | built (M2a, waiting for your check) | |
| P09 | Supply and order tools | built (M2a, orders only, waiting for your check) | |
| P10 | Finance tools | todo | |
| P11 | Weather and chemical tools | todo | |
| P12 | First orchestrator (text) | todo | |
| P13 | First text screen | todo | |
| P14 | Login and JWT | todo | |
| P15 | Gateway protects every route | todo | |
| P16 | Privacy tests (CI-blocking) | todo | |
| P17 | Read the documents | todo | |
| P18 | OCR the scanned circular | todo | |
| P19 | Chunk the documents | todo | |
| P20 | Pinecone index and upload | todo | |
| P21 | Search with citations | todo | |
| P22 | Agent framework and intent | todo | |
| P23 | Market and supply agents | todo | |
| P24 | Weather and inputs agents with agent-to-agent calls | todo | |
| P25 | Finance and schemes agents | todo | |
| P26 | Crop health agent | todo | |
| P27 | Orchestrator v1: multi-agent with trace | todo | |
| P28 | Safety: chemical names | todo | |
| P29 | Safety: doses | todo | |
| P30 | Safety: weather | todo | |
| P31 | Safety: grounding, citations, versions | todo | |
| P32 | Safety: advice, injection, off-topic, privacy | todo | |
| P33 | Escalation and tickets | todo | |
| P34 | Deepgram speech to text | todo | |
| P35 | Sarvam text to speech | todo | |
| P36 | Voice screen and Hindi end to end | todo | |
| P37 | Marathi, Telugu, Tamil and Hinglish | todo | |
| P38 | UI languages | todo | |
| P39 | Photo quality check | todo | |
| P40 | Crop photo analysis with Gemini | todo | |
| P41 | Expert dashboard | todo | |
| P42 | Farmer records and officer views | todo | |
| P43 | Admin stub | todo | |
| P44 | Eval runner | todo | |
| P45 | Extra questions and voice clips | todo | |
| P46 | CI pipeline | todo | |
| P47 | Terraform and cost per question | todo | |
| P48 | Final docs and fresh-clone test | todo | |

## Assumptions
- Provider choices: Gemini Flash (LLM), Deepgram (STT), Sarvam (TTS), Pinecone (vector DB).
- Gemini model id is set in `LLM_MODEL`; confirm the current id in AI Studio.
- 'Tomorrow' means 2 Dec 2026. Prices are Rs per quintal.
- Officer access is by district (staff.district); mismatches with farmers.field_officer_id will be logged as data quality issues (P05).

## Notes from each phase
(The AI tool adds a short note here after each phase: what changed, anything surprising.)

### M0 / P00 — scaffold and infrastructure (2026-12-05)
Built on the **authoritative M-plan** (Qdrant + Next.js + LangGraph), using P00 only for step detail.
- Repo layout created for `gateway`, `orchestrator`, `data-service`, `rag-service`, `safety-service`, `speech-service`, `vision-service`, `frontend`, `libs/common`, `tests/{unit,safety,privacy,e2e}`, `infra/terraform`, `.github/workflows`.
- `docker-compose.yml`: postgres, redis, qdrant, gateway (health-gated). Infra ports are internal-only to avoid clashes with other local projects; only gateway publishes `8080`. One-shot `seed`/`ingest` placeholders live behind the `jobs` profile.
- Gateway (`services/gateway`): `GET /health` (Postgres + Redis) and `GET /clock` (fixed `2026-12-01T21:30:00+05:30`). Config via env only.
- `libs/common`: `Identity`, `Source`, `Fact`, `ToolResult`, `Verdict` per LLD section 2.
- `.env.example` cleaned: removed Pinecone, added `QDRANT_URL`, `EMBED_MODEL`, `DEMO_OTP`, plus Gemini/Deepgram/Sarvam keys.
- Tests: `tests/unit/test_gateway_health.py` (3 passing).
- **Adaptations:** the data pack already lives at the repo root (`structured/`, `knowledge/`, `feeds/`, `images/`, `eval/`), so it is used in place instead of copying into `data-pack/`. `make` is not installed on this Windows machine; `scripts/dev.ps1` provides the same `up/down/reset/health/test` actions.
- **Local fix:** stale `kisanvaani` containers/volumes from an earlier v1 run were removed and volumes reset so Postgres initialised with the current password.

### M1a / P01–P04, P06 — data pack loaded under RLS (2026-12-05)
Covers profiling (P01), all five schemas/tables (P02–P04) and row-level security (P06). P05 (full cleaner + separate quality report) stays open; the seed already logs findings.
- **Profiler:** `scripts/profile_data.py` (stdlib only) writes `reports/data_profile.md`. Counts match the pack docs except `staff.csv` = 13 where the docs mention 13 or 14 (still D-24). `last_updated` is a timestamp, not a date; future plan dates and negative ledger values are legitimate.
- **Schema:** `services/data-service/sql/001_schema.sql` — schemas `ref, market, ops, farmer, app`; `market.mandi_prices` has a `(district, commodity, date)` index; owner runs it, so it is idempotent and safe to re-run.
- **RLS:** `services/data-service/sql/002_rls.sql` — a non-superuser role `kv_app`; `ENABLE` + `FORCE` RLS on `farmer.farmers` and every child private table. Policies: own (`app.role/app.user_id`), officer by `app.district`, expert by `app.domains` + open `app.tickets`; no identity = no rows.
- **Loader:** `python -m app.seed.load` (service `seed`) creates `kv_app`, builds the schema, applies RLS, truncates and reloads every CSV, derives `ref.chemical_aliases` (24 rows), and writes data-quality findings to `app.data_quality_issues`.
- **Loaded counts:** farmers 40, staff 13, orders 80, ledger 239, loans 32, claims 13, subsidies 2, bookings 2, mandi 364, inventory 120, cold_storage 8, chemicals 9, dose_limits 12, glossary 32, schemes 3, depots 8, msp 6.
- **Quality finding:** 4 orders are marked `delivered` with `delivered_on` after the fixed date (2–4 Dec 2026); logged, not rewritten.
- **Data-service:** `services/data-service` exposes `GET /health` (SELECT 1 as `kv_app`, port `8082`); compose waits for `seed` to finish. Gateway and data-service both healthy.
- **Verified RLS** via psql as `kv_app`: no identity → 0 orders; farmer `F0001` → 4 (own only); officer `Indore` → 14 (district). Matches superuser baselines.
- **Tests:** `pytest tests` → 13 passed, 2 skipped (privacy tests skip because Postgres has no published host port; verified manually with `docker compose exec`).

### M2a / P08–P09 — market and order tools (2026-12-05)
Covers market tools (P08) and the own-orders half of supply tools (P09); depot/stock tools remain for M2b.
- **Endpoints:** `POST /tools/{name}` on `data-service` (`services/data-service/app/main.py`), with `GET /tools` listing names. Identity comes only from a verified HS256 JWT (`app/deps.py`); the body carries only `{args}`.
- **Tools:** `get_latest_price` (feed `prices_latest.json` first, `market.mandi_prices` fallback, stale flag), `get_price_history` (table, trend in code), `get_my_orders` (RLS, farmer role only).
- **Shared contracts:** tools return `common.models.ToolResult`. The image build context moved to the repo root with a root `.dockerignore`, and `PYTHONPATH=/app/libs/common`, so `libs/common` is reused rather than duplicated.
- **Verified:** soybean/Indore → modal 4850, min 4310, max 5420, source `prices_latest.json` (matches the raw feed); `get_price_history` → `ok`, trend `rising`, source `mandi_prices.csv`; `F0001` orders → 4, `F0002` → 2 (RLS isolation); no token → 401; officer on `get_my_orders` → 403.
- **Tests:** `tests/unit/test_tool_market.py` (feed oracle, stale, trend) and `tests/unit/test_tool_orders.py` (facts, source, status filter). Full suite: 20 passed, 2 skipped.
