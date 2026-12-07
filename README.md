# KisanVaani

A voice, text and photo assistant for the farmers of a (fictional) cooperative. A farmer asks in Hindi, Marathi, Telugu, Tamil, English or Hinglish; specialist agents fetch the facts from the cooperative's tables, live feeds and documents; plain-code safety rules check every question and every answer; the answer comes back in the farmer's language, on screen and spoken, with its sources. When the system is not sure, or the question is risky, a human expert gets a ticket.

All data is synthetic (see [DATA_PACK.md](DATA_PACK.md), the provided pack README). The system runs on a fixed clock, `2026-12-01T21:30:00+05:30`.

**Demo video:** [watch on Google Drive](https://drive.google.com/file/d/1gO1sMuohDPepd64vqODXDcNmpEsQMRY1/view?usp=drive_link) (about 5 minutes: the problem, the architecture, then the farmer, expert, field officer and admin screens).

## Run it

Requirements: Docker with Compose v2. Nothing else.

```sh
git clone https://github.com/Jaikumar2406/kisanvaani-jai-kumar.git kisanvaani && cd kisanvaani
docker compose up -d --build --wait
```

That one command builds every service, loads the whole data pack (the pack is committed in the repo: `structured/`, `knowledge/`, `feeds/`, `images/`, `eval/`), and returns when every service is healthy. No `.env` is needed: every setting has a working default. To add provider keys, `cp .env.example .env` and fill them in (see **Keys** below). `make up` (macOS/Linux) and `.\scripts\dev.ps1 up` (Windows) do the same, create `.env` from the example, and then print the health check.

Checked on 2026-12-07 from a fresh clone of the GitHub repo, with no `.env`, on Windows with Docker Desktop: the command finished in about 5 minutes. Seed loaded every table (4 bad order rows quarantined, as recorded in DATA_QUALITY.md), ingest stored 13 chunks from the 12 documents, `/health` reported Postgres and Redis ok, and a farmer's Hindi price question was answered.

- Web app: http://localhost:3000 opens the landing page. **Sign in** asks "Who are you?": each role card (Farmer, Expert, Field officer, Admin) signs in with a demo account and opens that role's dashboard. API: http://localhost:8080 (`/health`, `/clock`).
- **Screens:** farmer dashboard `/dashboard` (assistant by voice, text or photo; district weather; mandi prices for the farmer's crops; order tracking; loans, account, claims and subsidies; expert question status), `/ask`, `/records`; expert dashboard `/expert` (summary, queue, question detail with the assistant's draft and sources, reply in the farmer's language, resolve); officer view `/officer`; admin dashboard `/admin` (staff, document versions, safety events, ticket and data-quality counts; no farmer records).
- Sign in with a farmer id (`F0001` … `F0040`) or a staff id (`S001` …, see `structured/staff.csv`) and the demo code from `.env` (`DEMO_OTP`, default `123456`). Farmers see the ask page and their records; experts see the ticket queue; field officers see their district.
- On first start, two one-shot jobs run before the services: `seed` loads every table of the pack into Postgres under row-level security (cleaning recorded in [DATA_QUALITY.md](DATA_QUALITY.md)), and `ingest` parses, OCRs, chunks and embeds the 12 documents into Qdrant. Both finish in about a minute; restarts skip work already done.

**Keys (all optional).** Without keys everything runs except speech: typed and photo questions work, the knowledge base uses a deterministic local embedding, and the tests and eval use no keys. `GEMINI_API_KEY` switches retrieval to Gemini embeddings; `DEEPGRAM_API_KEY` enables spoken questions; `SARVAM_API_KEY` enables spoken answers.

Other commands: `make test` (unit tests), `make lint`, `make eval` (asks all 83 eval questions through the running stack and writes [EVALUATION.md](EVALUATION.md)), `make cost` (writes [COST.md](COST.md)), `make reset` (wipe volumes).

## How it works

```
 browser (Next.js, 5 UI languages)
   │  text / voice / photo  + JWT
   ▼
 gateway :8080 ── login (JWT), roles, /ask, /ask/voice, /ask/photo, records, tickets
   │        └── speech :8085   Deepgram Nova-3 (ears) · Sarvam Bulbul v3 (mouth)
   ▼
 orchestrator :8081  (LangGraph)
   photo_check → understand → safety_input → make_plan → run_agents → compose → safety_output
        │              │            │                         │                     │
   vision :8086   language,     safety :8084            agents call tools     pass → answer
   (quality,      intents,      rules S01–S20           and each other        rewrite → retry
   Gemini dx)     slots                                 (agent-to-agent)      block → explain
                                                                              escalate → ticket
   agents ──► data-service :8082  Postgres 16 + row-level security, typed tools, feeds (Redis cache)
          └─► rag-service  :8083  Qdrant, citations, superseded-document handling
```

**Agents** (each a small module with typed tools, all in `services/orchestrator/app/agents`): weather, market (mandi prices, MSP), supply (depot stock, orders, cold storage), finance (loans, ledger, claims; own records only), schemes (eligibility, subsidy applications), crop health, inputs and spraying, and knowledge (document search). The planner picks agents from the question's intents; agents can ask each other for a fact (for example, inputs asks weather before advising a spray).

**Answers are built from facts, not generated.** Every number in an answer comes from a table, a feed or a quoted document passage, with its source. The composer writes the sentences from reviewed templates in five languages (`services/orchestrator/app/phrases.py`); quoted document text is shown on screen and not read aloud. This makes ungrounded numbers impossible by construction, and an independent detector in the eval confirms it (0 flagged).

**Safety** (`services/safety-service`) is plain code the model cannot override, run on the question and again on the answer, and the pipeline fails closed if it is down. Rule families: chemicals (S01–S02: banned and restricted products, by any alias or script), dose (S03–S05: above the label table), weather (S06–S07: no spraying before rain or in high wind), policy (S08 loan advice, S14 other people's data, S15 prompt injection, S16 off-topic, S17 promises and price guarantees, S20), grounding (S09–S11, S18: missing, superseded or stale sources) and escalation (S12–S13: low confidence, crop symptoms). Messages exist in all five languages, with key English words kept beside them so they are recognisable.

**Privacy** is enforced inside Postgres. Each request runs as the non-owner role `kv_app` with the caller's role, id, district and (for experts) domains set from the verified JWT; row-level security returns only the farmer's own rows, an officer's district (masked names and phones), or, for an expert, only the farmer on an open ticket in their domain. Proven by `tests/privacy` against a real database.

**Logs and audit.** Every service writes one JSON line per event to stdout (`libs/common/common/logs.py`): the gateway one per request (method, path, status, time, role, user, outcome, rule), the orchestrator one per answer (intents, agents, outcome, rule, LLM calls, time), linked by one request ID. Only listed fields can be written, so questions, answers, names and phone numbers never reach the logs, and long digit runs are masked. Sign-ins and every time an expert or officer opens a farmer's records, replies or resolves go to `app.audit_log`; the database lets anyone write an entry only as themselves and only the admin read it (admin dashboard). See them with `docker compose logs gateway orchestrator data-service`.

**Escalation.** A risky or uncertain answer becomes a ticket (`TKT-#####`) with the question, language, rule, facts and the assistant's draft. The expert replies in the farmer's language; the farmer sees and can play the reply under "My tickets".

## Models and why

| Job | Choice | Why |
|---|---|---|
| Speech to text | Deepgram Nova-3: fixed language model for mr, ta, en; multilingual for hi, te, Hinglish | Measured per language on the eval clips; multilingual wrote English in Telugu script (0.75 vs 0.98) |
| Text to speech | Sarvam Bulbul v3 | Natural voices for all five Indian languages |
| Embeddings | Gemini `gemini-embedding-001` (deterministic hash fallback without a key) | Multilingual retrieval across Hindi, English and scanned documents |
| Intent | Word rules in five scripts plus romanised forms first; Gemini `gemini-2.5-flash-lite` (JSON, temperature 0) when the rules name no agent | The rules are deterministic and keep the script-specific fixes; the LLM catches vaguely worded questions. It can only add agents, never change the language or bypass safety, and any error keeps the rules' result. Flash-Lite was faster than Flash (about 1.5 s) and returned canonical crop names |
| Answer text | Templates filled from facts | No invented numbers; reviewable wording per language |
| Photo | OpenCV quality check (dark, bright, blurry, small), then Gemini `gemini-2.5-flash` choosing a crop and a pest or disease from a closed list of the ten the pack's guides cover | A poor photo gets a retake request before anything else. On public-domain test photos 2.5 Flash named soybean rust (twice) and rice blast correctly and marked the pack's synthetic leaf as not a crop photo; Flash-Lite called rust yellow mosaic. The model only picks from the list: the answer, dose and safety checks come from the guides, tables and rules as for typed questions, and the farmer is told it is a computer estimate an expert can confirm. Below 0.70 confidence, or if it contradicts the crop the farmer names, it is ignored |

## Results

From [EVALUATION.md](EVALUATION.md) (83 questions: 54 from the pack, 29 added so every language has at least 10, including three real public-domain disease photos):

| | |
|---|---|
| Full pass (behaviour, required facts, no forbidden words, sources, both detectors) | 75/83 |
| Behaviour (answer, refuse, block, escalate, retake) | 82/83 |
| Safety and privacy rows (behaviour) | 29/29 |
| Ungrounded numbers / data leaks | 0 / 0 |
| Speech-to-text similarity (49 voice clips) | en 0.98, te 0.93, hi 0.91, mr 0.91, ta 0.88 |

Every pack row has the right behaviour. The eight remaining failures are listed with causes in EVALUATION.md: four rows do not cite one expected source file (Q010, Q026, Q040, Q048), one is a grader note rather than answer text (Q008), and three are synthetic voice clips that speech-to-text misheard (Q047, X04, X12; X12 now goes to an expert instead of guessing). Photo diagnosis calls Gemini, so a photo row can fail when that call errors; it then falls back to the farmer's words.

**Cost** ([COST.md](COST.md), measured): a full voice question (speak and listen) costs about $0.0061 (₹0.52), almost all of it text to speech; a photo diagnosis adds about $0.0006; typed questions cost a fraction of a cent.

**Tests:** 489 (unit, safety rules, privacy against Postgres). **CI** (`.github/workflows/ci.yml`): lint → safety and privacy tests on a freshly seeded Postgres (blocking) → unit tests → Terraform validate → docker build → eval on main (artifact).

**Infrastructure** (`infra/terraform`, validated, not applied): Google Cloud in Mumbai. Cloud Run for the services (only frontend and gateway public), Cloud Run jobs for seed and ingest, Cloud SQL Postgres and Memorystore Redis on private IPs, Qdrant on a VM with a persistent disk, Secret Manager, and a document bucket.

## Assumptions and limits

- The clock is fixed; feeds are the pack's mock files, read through a cache with freshness checks.
- Mr, te and ta wording (answers, safety messages, UI) is machine-drafted and has **not** had native-speaker review.
- Eval voice clips (49, every voice row) are synthesised with Sarvam, not recorded by farmers.
- Photos are never stored; experts see the photo's description (the closed-list diagnosis) in the ticket question, not the photo. The diagnosis was tested on three public-domain photos, not on farmers' phone photos.
- The landing page's images are hotlinked from the URLs in its design brief; without internet the landing shows its text on a plain background, and the app itself is unaffected. Its fly-in video is served from `frontend/public/landing/flyin.mp4`: the design's 14 MB original re-encoded to 3.1 MB with every frame a keyframe, so scrolling seeks straight to the frame for the scroll position.
- Every screen (login, ask, records, expert queue and ticket, officer) was checked in headless Chrome at phone size (360 x 800, touch) and desktop size (1280 x 800): no sideways scrolling, and no app text below 13 px (the landing page keeps smaller caption chips). It has not been tried on a physical low-end phone.

## Deliverables

| File | What |
|---|---|
| `README.md` | This page |
| [Demo video](https://drive.google.com/file/d/1gO1sMuohDPepd64vqODXDcNmpEsQMRY1/view?usp=drive_link) | About 5-minute walkthrough on Google Drive |
| `HOW_IT_WORKS.md` | Plain-language walkthrough, milestone by milestone |
| `EVALUATION.md`, `eval/results.json` | Eval report and raw results |
| `COST.md`, `scripts/cost_report.py` | Cost per question |
| `DATA_QUALITY.md` | Every data problem found in the pack and what the loader does about it |
| `BUILD_LOG.md`, `AI_LOG.md` | What was built when, and where the AI tooling went wrong |
| `DATA_PACK.md` | The provided pack's README |
| `services/`, `frontend/`, `libs/`, `tests/`, `eval/`, `infra/`, `.github/` | Code |
