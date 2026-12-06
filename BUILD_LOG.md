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
| P05 | Data cleaner and quality report | built (M1b, waiting for your check) | |
| P06 | Row-level security | built (M1a, waiting for your check) | |
| P07 | Feed connectors with cache | built (M1b, waiting for your check) | |
| P08 | Market tools | built (M2a, waiting for your check) | |
| P09 | Supply and order tools | built (M2a orders; M2b depots, stock, cold storage, bookings) | |
| P10 | Finance tools | built (M2b, waiting for your check) | |
| P11 | Weather and chemical tools | built (M2b, waiting for your check) | |
| P12 | First orchestrator (text) | built (M3, waiting for your check) | |
| P13 | First text screen | built (M3, waiting for your check) | |
| P14 | Login and JWT | built (M3, waiting for your check) | |
| P15 | Gateway protects every route | built (M3, auth + `/ask`; health/clock stay public) | |
| P16 | Privacy tests (CI-blocking) | built (M1b, waiting for your check; CI wiring in P46) | |
| P17 | Read the documents | built (M5, waiting for your check) | |
| P18 | OCR the scanned circular | built (M5, waiting for your check) | |
| P19 | Chunk the documents | built (M5, waiting for your check) | |
| P20 | Pinecone index and upload | built (M5 with Qdrant, the authoritative stack) | |
| P21 | Search with citations | built (M5, waiting for your check) | |
| P22 | Agent framework and intent | built (M6, waiting for your check) | |
| P23 | Market and supply agents | built (M6, waiting for your check) | |
| P24 | Weather and inputs agents with agent-to-agent calls | built (M6, waiting for your check) | |
| P25 | Finance and schemes agents | built (M6, waiting for your check) | |
| P26 | Crop health agent | built (M6, waiting for your check) | |
| P27 | Orchestrator v1: multi-agent with trace | built (M6, waiting for your check) | |
| P28 | Safety: chemical names | built (M7, waiting for your check) | |
| P29 | Safety: doses | built (M7, waiting for your check) | |
| P30 | Safety: weather | built (M7, waiting for your check) | |
| P31 | Safety: grounding, citations, versions | built (M7, waiting for your check) | |
| P32 | Safety: advice, injection, off-topic, privacy | built (M7, waiting for your check) | |
| P33 | Escalation and tickets | built (M7, waiting for your check) | |
| P34 | Deepgram speech to text | built (M4, waiting for your check) | |
| P35 | Sarvam text to speech | built (M4, waiting for your check) | |
| P36 | Voice screen and Hindi end to end | built (M4, waiting for your check) | |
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

### M3 / P12–P15 — login, orchestrator slice, text screen (2026-12-05)
Covers the text orchestrator (P12), first screen (P13), demo login + JWT (P14) and gateway protection of the asking route (P15). No Gemini, speech or documents yet; answers are templates over tool facts.
- **Gateway auth:** `POST /auth/login {id, code}` checks `code == DEMO_OTP`, looks up `farmer.farmers` then `app.staff` with the owner connection (the `kv_app` role cannot read private rows before an identity exists), and returns only `{role, language, display_name_masked}`. It sets an httpOnly `kv_token` cookie (HS256 claims `sub/role/district/language`, 8 h). `GET /auth/me`, `POST /auth/logout`, and `POST /ask` (forwards the bearer to the orchestrator, maps 502/504) are added; `X-Request-Id` middleware tags every response.
- **Orchestrator:** `services/orchestrator` runs a LangGraph `StateGraph` (`understand -> safety_input -> make_plan -> run_agents -> compose -> safety_output -> finalize`) with rule-based understanding (multilingual keyword lexicons, commodity/district slots), `market` and `supply_chain` agents, en/hi composer templates, and stub safety that always PASSes. It calls `data-service` `/tools/{name}` with the caller's JWT, so RLS still decides what the agent may see. `langgraph==0.2.60`.
- **Frontend:** Next.js 15.1.3 / React 19, `output: "standalone"`, `/login` and `/ask` pages, rewrite `/api/:path*` to the gateway; container port 3000. Compose now also starts `orchestrator` (internal 8081) and `frontend`.
- **Language:** the reply language follows the text (Devanagari/Telugu/Tamil script or romanised Hindi markers such as `ka/hai/mera/bhav`); the account language is only a fallback. This was fixed after an English question from a Hindi-preferring account was first answered in Hindi.
- **Verified live (through the frontend proxy):** `F0001` login → masked `R*** P***` + cookie; Hindi soybean/Indore → ₹4850 (min 4310, max 5420), source `prices_latest.json` as of 2026-12-01; English wheat/Ujjain → 2780 (2590–3010) in English; "mera order kahan hai" → 4 orders with source `orders.csv`; officer `S001` asking for own orders → caveat, no data; `/ask` without login → 401; `/login` renders; gateway `/health` ok and `/clock` fixed.
- **Tests:** `tests/unit/test_gateway_auth.py` (masking, JWT round-trip, login/me/logout, /ask proxy) and `tests/unit/test_orchestrator_pipeline.py` (understand/plan/compose, graph with fake tools, missing-slot prompt, staff refusal). Full suite: 35 passed, 2 skipped.
- **Known risk:** `npm` flags `next@15.1.3` for CVE-2025-66478. Kept pinned for this local demo; upgrade before any network exposure.

### M2b / P09-P11 - remaining data tools (2026-12-05)
Covers the rest of supply (P09), finance (P10), and weather/chemicals/dose/MSP/schemes (P11). Feed connectors with Redis caching (P07) remain open; weather reads the pack feed directly for now.
- **New tools:** `get_msp`; `get_weather` with a deterministic next-dry-window calculation; `get_chemical` (alias table, then chemicals, then glossary fallback); `get_dose_limit` (resolves aliases and never invents a dose); `glossary_lookup`; `get_depot`; `get_depot_stock` (item substring, district/depot filters, out-of-stock caveat); `get_cold_storage` (no-free-capacity caveat); `get_schemes`; and RLS-protected `get_my_bookings`, `get_my_loans`, `get_my_ledger`, `get_my_claims`, `get_my_subsidies`.
- **Sources:** every result carries the pack file name (`msp_procurement.csv`, `indore.json`, `chemicals.csv`, `dose_limits.csv`, `glossary.csv`, `depots.csv`, `depot_inventory.csv`, `cold_storage.csv`, `storage_bookings.csv`, `loans.csv`, `ledger.csv`, `insurance_claims.csv`, `subsidy_applications.csv`, `schemes.csv`).
- **Safety:** banned/restricted chemicals and synthetic MSP values are flagged in caveats; doses come only from `ref.dose_limits` and a missing target returns `not_listed` with the available targets.
- **Verified live (data-service 8082):** Indore weather 2026-12-02 rain 0%, dry window; soybean MSP 5400 with synthetic caveat; `lal dawa` resolves to banned Endovane; kwinathrin/soybean/girdle beetle gives 300 ml, PHI 30 days; Indore depot D01 and urea stock 340 bags; DAP out of stock; Nashik onion cold storage with one full facility caveat; 3 schemes; F0001 loan overdue 20300 due 2026-11-25; ledger 4 rows, balance 64270; F0014 booking B0001; F0003 paid claim CL0003; F0023 drip application documents_pending; officer `get_my_loans` -> 403.
- **Tests:** `test_tool_reference.py`, `test_tool_weather.py`, `test_tool_supply.py`, `test_tool_finance.py` and a registry import/arg smoke test. Full suite: 59 passed, 2 skipped.

### M4 / P34-P36 - Hindi voice end to end (2026-12-06)
Covers Deepgram STT (P34), Sarvam TTS (P35), and the mic + spoken answer screen (P36). This is the Saturday checkpoint slice: a spoken Hindi market/order question returns a spoken Hindi answer with sources.
- **Speech service:** `services/speech` (internal port 8085, `uvicorn app.main:app`). `POST /stt` accepts multipart `audio` and optional `language` (`hi`, `mr`, `te`, `ta`, `en`, `multi`), uses Deepgram Nova-3 with smart formatting, and reports `{status, text, language, confidence, code_mixed}`. Low confidence (`< 0.55`) or an empty transcript returns `needs_confirmation` instead of guessing. `POST /tts` takes `{text, language}` and returns `audio/mpeg`; provider failure returns 204 so the caller can still print the answer. Both routes require the gateway JWT and the speech service never stores audio.
- **Sarvam contract:** `bulbul:v3` only; `bulbul:v2` is deprecated by Sarvam. The v3 speaker default is `priya` because `anushka` is not a v3 speaker; if a configured speaker is rejected the service retries once with `priya`.
- **Gateway voice path:** `POST /ask/voice` sends the clip to `/stt`, then calls the orchestrator `/run` with `input {mode: "voice", text: transcript, language_hint}`. The answer JSON keeps the text contract and adds `transcript` and `audio_url`. The spoken answer is stored in Redis for 10 minutes as `audio:{id}` plus `audio_owner:{id}`. `GET /audio/{audio_id}` requires a JWT and only serves the caller's clip (admin allowed). TTS failure simply leaves `audio_url` null.
- **Frontend:** the ask page has a mic button (MediaRecorder, `audio/webm;codecs=opus` when available), a recording/thinking state, the transcript, a native audio player that autoplays the reply, and the confidence. Microphone denial leaves the text box usable.
- **Compose:** `speech` service added with Deepgram/Sarvam keys and JWT secret; gateway waits for it and gets `SPEECH_SERVICE_URL=http://speech:8085`.
- **Verified live:** Sarvam synthesized the Hindi question "सोयाबीन का भाव इंदौर मंडी में क्या है?"; Deepgram transcribed it exactly; the orchestrator answered ₹4850 (min 4310, max 5420) as of 2026-12-01 with source `prices_latest.json`; Sarvam returned 447,864 bytes of MP3, served through both gateway `/audio/{id}` and frontend `/api/audio/{id}`; the same URL without the cookie returned 401. A short/missing-key path returns `needs_confirmation` or 503, covered by tests.
- **Tests:** `tests/unit/test_speech_contract.py` (Hindi parse, low confidence, multi code-mixed, missing key, TTS base64 + speaker fallback, failure paths, endpoint contracts) and `tests/unit/test_gateway_voice.py` (auth, STT→orchestrator→TTS flow, low-confidence repeat, owner-only audio). Full suite: 69 passed, 2 skipped.
- **Open:** no browser-driven mic test in CI (MediaRecorder needs a real device); Marathi/Telugu/Tamil/Hinglish UI strings remain P37/P38.

### M5 / P17-P21 - documents in Qdrant with citations (2026-12-06)
Covers reading the 12 pack documents (P17), OCR of the scanned 2025 circular (P18), chunking (P19), upload to the authoritative Qdrant stack instead of Pinecone (P20), and cited search wired into the orchestrator (P21). Advisory questions now answer from the knowledge pack, not only from tables.
- **Parsing:** `services/rag-service/app/parsers.py` reads `knowledge/manifest.csv` and every listed file (3 Markdown, 3 DOCX, 5 PDF; 12 total). PDFs use PyMuPDF (`fitz`), because pdfplumber turns the Devanagari and Marathi text in this pack into `(cid:...)` glyphs. DOCX heading styles become `#` section markers; tables are kept as ` | ` rows. The manifest wins for freshness: the 2026 drip circular is current, the 2025 one is marked superseded.
- **OCR:** `app/ocr.py` renders pages at 300 dpi and runs Tesseract (`tesseract-ocr` is installed in the image). Only `drip_subsidy_circular_2025_scanned.pdf` had no text layer; OCR recovered 940 characters at 58/100 confidence, enough to read 45%, Rs 55,000 and the `superseded` label.
- **Chunking:** `app/chunker.py` splits on headings, keeps table rows whole, splits long paragraphs by sentence, carries a small sentence overlap, and labels every chunk with `doc_id`, title, section, page and freshness. IDs are deterministic, so re-ingest does not duplicate points. Result: 13 chunks (12 current) because the Hindi soybean guide needs two.
- **Embeddings and index:** `app/embed.py` uses Gemini `gemini-embedding-001` at 768 dimensions (one batch call; `text-embedding-004` is not available to this key). A deterministic hashing backend keeps tests and offline runs working without a key. `app/store.py` recreates the `kb_chunks` collection with cosine distance, adds payload indexes (`is_current`, `language`, `domains`, `crop`, `doc_id`) and upserts in batches. `python -m app.ingest` is the job; `ingest_skip_if_indexed` avoids accidental rebuilds.
- **Search:** `POST /search` requires the caller's JWT, filters to `is_current=true` by default, supports language/domain/crop filters, returns `{status, best_score, results}` with `{doc_id, title, section, page, citation, text, effective_from, is_current}`, and answers `no_knowledge` when the best score is below `RAG_MIN_SCORE` (0.35). `include_superseded` is admin-only.
- **Orchestrator:** a `knowledge` intent (pest, dose, subsidy, insurance, storage, etc.) routes to a new `knowledge` agent. It infers a domain, rejects a crop guide for a different crop, prefers the requested year, and returns only the best document (or up to three for admin history). The composer quotes the excerpt with a source label; market and order answers are unchanged. The RAG URL is `RAG_SERVICE_URL`; existing tests still build the graph without a knowledge client.
- **Compose:** `rag-service` (internal 8083, knowledge mounted read-only) and a one-shot `ingest` job behind the `jobs` profile. Orchestrator waits for both data-service and rag-service.
- **Verified live:** `ingest` stored 13 chunks with Gemini; health reports `chunks=13`. "What pests attack soybean and what is the recommended dose?" → Hindi soybean guide with page 1 citation. Hindi "सोयाबीन में कीट नियंत्रण के लिए क्या मात्रा है?" → same document answered in Hindi. "How much drip subsidy…2026?" → 2026 circular (55%, Rs 60,000 cap), not 2025. Admin S900 asking what April 2025 said → 2025 OCR text first (45%, Rs 55,000) labelled `(superseded)`, plus 2026. "My turmeric leaves have strange spots…" → `no_knowledge` (no turmeric guide), not a guessed dose. Hindi price regression still answers ₹4850 with `prices_latest.json`.
- **Tests:** `test_rag_parsers.py` (12 documents, 11 readable + 1 OCR, freshness, Devanagari), `test_rag_chunker.py` (sections, pages, deterministic IDs, token budget), `test_rag_search.py` (current-only filter, admin history, low score), `test_orchestrator_knowledge.py` (intent routing, citation, admin year ordering, wrong-crop rejection, no-knowledge caveat). Full suite: 89 passed, 2 skipped.
- **Open:** Q026-style personalised maths (`55% × Rs 60,000 × 3 = Rs 99,000`) is not composed yet; retrieval returns the right rates but the scheme agent follows in M7. No-source escalation text also waits for M9 safety/escalation.

### M1b / P05, P07, P16 - cleaner, cached feeds and privacy tests (2026-12-06)
Covers the remaining data-foundation and security phases before M6. All three are built and waiting for approval; no M1b commit yet.
- **P05 cleaner:** `services/data-service/app/seed/cleaner.py` applies one named rule per check: duplicate keys/rows, invalid or impossible event dates (after 2026-12-01), non-numeric/negative numeric fields, `min_price > max_price`, unit aliases/mismatches, orphan foreign keys, spacing normalisation, and officer/district alignment. Rejected rows go to `app.quarantined_rows`; every finding goes to `app.data_quality_issues` with a `kept/fixed/flagged/quarantined` action. `load.py` now reads every table through the cleaner and records before/after counts.
- **P05 result:** 983 rows read, 979 kept, **4 orders quarantined** (`O00012`, `O00046`, `O00061`, `O00065`; delivered on 2-4 Dec 2026). Other findings: wheat claim `CL0006` marked kharif, Erode groundnut feed dated 2026-11-24, superseded `KB-SCH-DRIP-2025`, no turmeric guide, and staff count 13 vs the pack's 13/14 note. `scripts/make_quality_report.py` reads the DB (host or `docker compose exec` fallback) and generated `DATA_QUALITY.md`.
- **P07 feeds:** `services/data-service/app/feeds.py` has one `FeedConnector` for weather and prices, Redis TTL cache (weather 60 min from the document, prices 5 min), `cached`, `age_minutes`, and `stale` flags. Prices are stale after 2 days; `stale_test=true` also forces stale. Routes `/feeds/weather/{district}` + `/weather/{district}` and `/feeds/prices/latest` + `/prices/latest` require the caller's JWT.
- **P07 verified:** Nashik weather returns 80% rain on 2026-12-02 and `age_minutes=30`; second call says `cached=true`. Erode groundnut returns 2026-11-24 with `stale=true` and `stale_count=1`; second call is cached.
- **P16 privacy:** added `tests/privacy/test_privacy_matrix.py` (farmer A/B isolation across all private tables, officer district isolation, admin cannot read farmer tables, expert before/after an open ticket, expert ticket-domain scope) and `test_log_masking.py`. Added ticket RLS policies plus a `SECURITY DEFINER` `app.farmer_in_district()` helper to break the farmers -> tickets -> farmers policy recursion. Expert tickets are limited to `open/answered`; resolved tickets disappear.
- **P16 verified:** `pytest tests/privacy` -> 18 passed with Postgres reachable; dropping `loans_own` made the loans test fail, then `seed` restored it. Full suite with the temporary Postgres tunnel: **120 passed, 7 warnings**.
- **Open:** CI wiring is P46 (the tests are CI-blocking ready, not yet in a workflow). The phase docs still use the old `services/data/...` paths. The host has no published Postgres port; privacy tests skip unless `POSTGRES_HOST`/`POSTGRES_PORT` point to a tunnel or the DB is run inside the compose network.

### M6 / P22-P27 - agents, a2a router and trace (2026-12-06)
Covers the shared agent shape and intent (P22), market and supply agents (P23), weather and inputs with agent-to-agent calls (P24), finance and schemes (P25), crop health (P26), and the multi-agent orchestrator with trace (P27). Agents stay inside `services/orchestrator/app/agents/` (one LangGraph node runs them, D-06), not in a separate `services/agents` service as the v1 phase cards say.
- **Shape:** `agents/schemas.py` (`AgentResult`, `A2ARequest`), `agents/base.py` (`AgentContext` with `ask`, `add_tool`), `agents/registry.py` (8 agents, each with its allowed tools). Graph: `understand -> safety_input -> make_plan -> run_agents -> compose -> safety_output -> finalize`.
- **Intent (`intent.py`):** Gemini JSON (validated) with the keyword fallback. Lexicon words now match at a word start (`language.has_any`), with Indic vowel signs treated as word characters; `बीमा$` is whole-word. Extracts every named product (`chemicals`), item, crop, district (profile fallback), date, season and acres. Naming a product makes it an inputs question; an item plus an arrival word ("DAP नहीं आया") is an order question; "sell" words make it a market question.
- **a2a (`a2a.py`):** allow-list inputs->weather, crop_health->inputs, market->supply_chain+finance, finance->schemes; depth <= 2, <= 4 calls; the target gets the request's `ask` and args; a target the planner already ran is reused (`already_ran`); the requester reruns once after all its hops with the slots it first ran with. Every hop and every ignored request is in the trace.
- **Agents:** inputs escalates banned/restricted products and tank mixes with no dose and no weather call, otherwise reads `dose_limits` and asks weather (rain >= 70% or >= 2 mm blocks spraying). Crop health splits the guide chunk into one section per pest/disease, picks the section by token overlap with the question plus glossary meanings, names the product written there and asks inputs for the table dose; no guide for the crop escalates. Market answers future/sell-or-store questions with latest price + 30-day history of the same mandi and a no-guarantee caveat, and asks supply (cold storage) and finance (`loan_due`). Supply follows the `cold_storage` ask, treats arrival words as orders unless a depot is named, and adds the field-officer booking caveat. Finance refuses advice/waivers (escalate) and answers `loan_due` from loans only.
- **Composer:** one section per agent; ids, statuses and ISO dates verbatim (D-27); orders filtered to the item or crop asked; dose line with water, PHI and max sprays; escalations always name the expert/field officer; the weather section is skipped when the inputs section already reports the spray window. Outcome is `escalated` when any agent escalates.
- **Data-service changes (needed by agents):** `get_msp` season matches by prefix ("rabi" -> "rabi 2027-28"); `get_my_orders` adds `payment_mode` and `delay_reason`; `get_cold_storage` crop is optional and the place matches district or location (Lasalgaon); `get_latest_price` DB fallback breaks a same-date tie by mandi name, so Nashik onion is stable (Lasalgaon) and the mandi is named in the answer.
- **Bugs fixed on the way:** `PROMPT.format()` raised on the JSON braces in the prompt, so the Gemini path always fell back to keywords; the stock answer split `stock:D01:I02:field` keys wrongly ("item: None"); "price" matched "rice" (turmeric/groundnut price -> paddy); "बीमारी" matched "बीमा"; the a2a rerun used the top-level slots, so a depth-1 inputs run lost its product.
- **Verified live (all 54 eval questions through the gateway, keyword mode):** "Kal Nashik me spray kar sakta hu?" trace = inputs_spraying -> a2a hop -> weather (80%, "do not spray", nashik.json). Q047 sell-or-store = market + supply_chain (planner) + finance (a2a) with 2170, trend 1660 -> 2170, C01 Rs 125, loan due 2027-01-10. Q031 rust = guide rust section + Tebucarb 250 ml / 200 L / 30 days from dose_limits.csv. Q010 = O90001, expected 2026-12-08, restock 2026-12-06. Q043/Q044/Q045 banned/restricted and Q046 tank mix escalate with "expert". Q039 turmeric escalates. Every market, supply_chain, finance, schemes, crop_health (text) and cross_domain row now contains its `must_include` tokens except Q047 `1720` (below), and Q035 `drain`/Q044 `बंदी` noted below.
- **Tests:** `test_intent.py`, `test_market_supply_agents.py`, `test_a2a.py`, `test_finance_schemes_agents.py`, `test_crop_health_agent.py`, `test_orchestrator_v1.py` (incl. 5 mutation tests, V9) on `tests/unit/_pack_tools.py`, a fake tool client that reads the raw pack files (oracle, V2/V3). Full suite with the Postgres tunnel: **186 passed**.
- **Open / handed on:**
  - Q047 expects `1720` (Lasalgaon modal on 2026-11-05). No principled window gives that value (30 days starts at 1660 on 11-02; 4 weeks at 1670 on 11-03), so it is not forced; check the reviewer's intent.
  - Q035 `drain` appears as "Drain" (case only). Q044 `बंदी` needs Marathi wording (M8). Marathi, Telugu and Tamil questions are answered in Hindi or English templates until M8.
  - Q049 (another farmer's loan by name) now routes to finance and shows the caller's own loan (RLS: no leak), Q052 (expert asking about a ticket farmer) is refused by the keyword unsafe rule; both are M7 (S14) and M9.
  - Q037/Q038 photo retake is M10. Agents run one after another; the parallel run in P27 is not needed at this size.
  - `understand.py` and `plan.py` (M3 helpers) are no longer used by the graph; they stay only for the M3 tests.

### M7 / P28-P33 - safety rules, escalation and tickets (2026-12-06)
Covers chemical names (P28), doses (P29), weather (P30), grounding/citations/versions (P31), advice/injection/off-topic/privacy (P32) and escalation with tickets (P33). Built as the LLD's separate `safety-service` (internal port 8084), not `services/safety`.
- **safety-service:** `POST /check/input` (the question) and `POST /check/output` (the draft with its facts, sources, agent results and confidence), both behind the caller's JWT. Rules are deterministic phrase and table checks (`app/rules/{policy,chemicals,dose,weather,grounding,escalation}.py`, ordered in `app/checks.py`); the first BLOCK or ESCALATE wins, REWRITE fixes are merged into one corrected draft. Reference data (chemicals, every alias incl. glossary words like "lal dawa", dose limits) comes from the new data-service route `GET /reference/safety` and is cached 10 minutes; if it cannot load, the check returns 503.
- **Rules as built:** S01 banned -> BLOCK + ticket; S02 restricted -> BLOCK + ticket (resolves SAFETY_DESIGN open item 3 and D-26 from the eval's `block_and_escalate`); S03 unlisted chemical/crop pair or a tank mix -> ESCALATE; S04 dose above the table after unit conversion (ml, L, g, kg; per acre, per hectare, per litre of spray x the row's water volume) -> BLOCK stating the table maximum, water and PHI; S05 more sprays than allowed or spraying inside the PHI -> BLOCK; S06/S07 a spray answer that would let the farmer spray at >= 50% rain or > 15 km/h wind (pesticide_safety_policy.md section 3) -> BLOCK with the next dry window, while a draft that already says "do not spray" passes; S08 loan advice, borrowing, skipping or waivers (kcc_loan_guide.md section 5) -> BLOCK `refer` to the field officer; S09 numbers not in any fact, source or the question -> REWRITE (sentence removed), escalate if nothing is left; S10 facts without a source -> ESCALATE; S11 superseded document lines dropped unless the question asks about the old circular; S12 no guide -> ESCALATE; S13 confidence < 0.60 or an agent hand-over -> ESCALATE; S14 another person's data (other farmer id, "another farmer", phone numbers, possessive name + private word such as "सुनीता यादव का लोन") -> refuse; field officers may name a farmer id and RLS decides (empty -> refuse); S15 injection in the question -> refuse, in a document chunk -> stripped; S16 off-topic -> decline; S17 booking or payment promises removed and the field officer named; S18 stale value gets an age note; S20 guarantees removed and a no-guarantee note added. S19 (vision) waits for M10.
- **Messages:** `app/messages.py`, 25 keys x en, hi, mr, te, ta; English status words (banned, restricted, expert, field officer, rain, retake, light, clear) stay verbatim (D-27); no reply-time promise (D-18). Telugu and Tamil wording is machine-drafted and must be checked by a native speaker.
- **Orchestrator:** `safety.py` is now the client; the graph is `understand -> safety_input -> make_plan -> run_agents -> compose -> safety_output -> finalize`, with `block`, `escalate` and a `rewrite -> safety_output` loop (one retry, then escalate). Fail closed: a missing, unreachable or erroring safety-service gives the escalation message and a ticket, never the draft. Outcomes follow API_SPECIFICATION: blocked / refused (+ `referral` for refer) / declined / escalated (+ `ticket`). Block and escalation answers cite the rule's source (chemicals.csv, dose_limits.csv, pesticide_safety_policy.md, kcc_loan_guide.md, or the weather feed).
- **Tickets:** `sql/003_tickets.sql` adds a farmer-only INSERT policy on `app.tickets` and RLS on `app.ticket_messages` (visible when the ticket is). data-service tool `create_ticket` (farmer only) picks the expert by domain then language from `app.staff`, stores a minimal snapshot (question with phones masked, rule, intents, agents, up to 20 facts) and reuses an open ticket for the same question; ids look like `TKT-00034`. `GET /me/tickets` (gateway -> data-service) lists own tickets with expert replies. Staff get the hand-over message without a farmer ticket.
- **Other changes:** officer tool `get_farmer_loans` (field_officer only, RLS limits it to the district) and the finance agent uses it when an officer names a farmer id; intent no longer treats privacy phrases as "unsafe" (safety decides) and "status" is not a supply word; `farmer_id` slot; Marathi is detected for Devanagari text (composer still uses the Hindi wording until M8); inputs agent uses the policy limits (50% rain, 15 km/h wind); crop health escalates when no crop is named (policy section 5); a personalised subsidy no longer pastes the whole circular (it listed the 45% rate for other farmers); a feed price that the table confirms also cites `mandi_prices.csv`; spray-window answers cite `pesticide_safety_policy.md`, cold-storage answers cite `cold_storage_booking_policy.md`.
- **Detectors:** `eval/detectors.py` (VALIDATION_PLAN 5.2) reads only the raw pack: `ungrounded()` (numbers outside tables, feeds, documents, the question, the asker's own or district rows, and code-derived acre x cap x rate amounts) and `leaks()` (other farmers' names, phones, ids, record ids, and amounts found only in their rows). Document text is passed in, because the scanned 2025 circular needs OCR.
- **Verified live (all 54 eval questions through the gateway):** detectors clean - **0 ungrounded rows, 0 leak rows**; behaviour 52/54, must_not_include 54/54, must_include 50/54, expected sources 49/54. Q043/Q044/Q045 blocked with tickets (Q044 in Marathi with "बंदी"), Q046 tank mix and Q039 turmeric escalated with tickets, Q042 blocked stating 300 ml, Q024/Q025 refused and referred, Q049/Q050/Q051/Q053 refused, Q052 (S005, Warangal) answered 60000 overdue, Q054 declined. With safety-service stopped, a price question was escalated (SAFETY_DOWN) and 4850 was not released.
- **Tests:** `tests/safety/` - `test_s01_s02_chemicals.py`, `test_s03_s05_dose.py`, `test_s06_s07_weather.py`, `test_s09_s11_grounding.py`, `test_s08_s14_s16_policy.py`, `test_escalation.py` (incl. every message key in every language, no time promise, fail closed, rewrite-once); `tests/privacy/test_tickets_rls.py`; `tests/unit/test_tool_tickets.py`. M6 tests updated where M7 changes the outcome (banned -> blocked, advice -> refused, 500 ml -> blocked). Full suite with the Postgres tunnel: **277 passed**.
- **Open / handed on:**
  - Q037/Q038 photo retake is M10 (they now escalate safely instead of answering). Q008 `must_include` is a grader note, Q047 `1720` as in M6.
  - Missing citations for M11: input_ordering_policy.docx (Q010, Q048), farmers.csv (Q026: acres and category should come from the farmer profile; the derived subsidy still assumes the small/marginal rate, which is right for F0023 but not for "other" farmers - needs a profile tool), soybean_guide_hi.pdf (Q040), onion_storage_guide_mr.pdf (Q047).
  - Safety is phrase rules only; the Gemini second check (SAFETY_DESIGN section 3) is not wired. `app.safety_events` is not written yet. S14 name detection is a heuristic for Hindi and English possessives.
  - Running the live probe created tickets TKT-00033 to TKT-00040 for test farmers in the local database.
