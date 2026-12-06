# HOW_IT_WORKS

Plain-language guide. It grows as phases are approved. If you can read this file you can explain the project.

## The idea in one paragraph
A farmer speaks, types or sends a photo in their language. The system turns speech into text (Deepgram), works out what the question is about (word rules in every script, and Gemini when the rules are unsure), fetches the facts from tables, feeds or documents, writes a short answer from those facts using reviewed sentence templates, checks the question and the answer are safe (our own code), and speaks it back (Sarvam). If it is not sure, a human expert answers.

## The journey of one question
```
Farmer speaks -> [Deepgram] text -> [Orchestrator] what is this about?
   -> [Agents] fetch facts from: Postgres tables | weather/price feeds | Qdrant documents
   -> [Orchestrator] write short answer from facts only (templates, 5 languages)
   -> [Safety gate] banned chemical? dose too high? rain coming? loan advice? made-up number?
        PASS -> [Sarvam] speak answer     BLOCK -> explain why     ESCALATE -> expert ticket
```

## The golden rules
1. Every number comes from a table or feed, never from the LLM.
2. Privacy is enforced inside the database (row-level security).
3. Safety is plain code that the LLM cannot override.
4. When unsure, ask a human and tell the farmer what happens next.
5. The system clock is fixed at 1 Dec 2026, 21:30 IST.

## Who does what (the services)
| Service | Job in plain words |
|---|---|
| gateway | Front door: login, checks your pass, only lets you see what your role allows |
| data | Holds the tables, cleans bad data, reads weather and price feeds, offers fact-lookup tools |
| rag | Reads documents, cuts them into pieces, stores them in Qdrant, finds the right piece for a question |
| agents | Specialists: weather, market, supply and orders, finance, schemes, crop health, inputs and spraying |
| orchestrator | Traffic controller: picks specialists, merges their facts, writes the answer |
| safety | The last gate before the farmer sees anything; also creates expert tickets |
| speech | Ears (Deepgram) and mouth (Sarvam) |
| vision | Checks photo quality (dark, bright, blurry, too small), then asks Gemini which known pest or disease a clear photo shows |
| frontend | The web page farmers, officers and experts use |

## What is built so far

### M0 / P00 Scaffold and infrastructure (built, waiting for your check)
- **What:** a Postgres database, a Redis cache, a Qdrant vector store, and a gateway that says whether the stack is alive.
- **How:** `docker-compose.yml` starts the three infra containers plus the gateway. The gateway (`services/gateway/app/main.py`) checks Postgres and Redis on `/health`; `/clock` returns the fixed time from `.env` (`2026-12-01T21:30:00+05:30`). Shared contracts live in `libs/common`.
- **Why:** everything else plugs into this base. One command must start it: `make up` (Linux/macOS) or `.\scripts\dev.ps1 up` (Windows).
- **Check:** start the stack, then hit `/health` (status ok, postgres ok, redis ok) and `/clock` (the fixed time).

### M1a / P01–P04, P06 The tables and who may see them (built, waiting for your check)
- **What:** the real data pack is now in Postgres, and private farmer records are protected inside the database itself.
- **How:** the `seed` job (`services/data-service/app/seed/load.py`) creates a non-superuser role `kv_app`, builds five schemas (`ref`, `market`, `ops`, `farmer`, `app`) from `001_schema.sql`, turns on row-level security with `002_rls.sql`, then truncates and reloads every CSV. The data-service (`services/data-service/app/main.py`) is the only thing that connects as `kv_app`; its `/health` proves the door works.
- **Who sees what:** a farmer sees only their own rows; a field officer sees farmers in their district; an expert sees the farmer on an escalated ticket; with no identity the database returns zero private rows. Public reference, market and cold-storage data is readable by all.
- **Data quality:** bad-looking rows (for example orders marked delivered after the fixed date) are recorded in `app.data_quality_issues` instead of being silently changed.
- **Check:** `make seed` (or `.\scripts\dev.ps1 up` on Windows) then `curl http://localhost:8082/health`. The seed prints one line per table with its row count.

### M2a / P08–P09 Market and order tools (built, waiting for your check)
- **What:** the data-service can now answer "what is soybean in Indore" and "show my orders", each with a source.
- **How:** the orchestrator (later) calls `POST /tools/{name}` with the user's signed pass. The pass says who you are, so identity never comes from the question. `get_latest_price` reads the price feed first and falls back to the `market.mandi_prices` table, and warns when the price is old. `get_price_history` computes rising/falling/flat in code, not by the LLM. `get_my_orders` runs inside the farmer's row-level security, so it always returns only their orders; an officer calling it is refused.
- **Check:** a soybean/Indore request returns modal 4850, min 4310, max 5420 with source `prices_latest.json`; farmer `F0001` sees 4 orders and `F0002` sees 2; a request with no pass gets 401.

### M3 / P12–P15 Login, the orchestrator and the first screen (built, waiting for your check)
- **What:** a farmer can now log in with a demo ID and code, type a question, and get a short answer with its source, in English or Hindi.
- **How:** the gateway checks the demo code, looks up the person, and gives back a signed pass in a cookie; it never returns the full name or phone. The `/ask` route passes your question and your signed pass to the orchestrator. The orchestrator works out the topic (market price or your orders), asks the data-service tools for the facts, and writes an answer from those facts only. Because the tools still receive your pass, the database keeps showing you only your own rows. Safety gates exist in the pipeline but are stubs for now (they always pass). Answers are filled in from templates, so no Gemini key is needed yet.
- **Screen:** `http://localhost:3000` has a demo login and an ask box. Try `F0001` / `123456`, then ask "soybean ka bhav Indore mandi mein?" or "mera order kahan hai".
- **Check:** Hindi soybean/Indore returns modal ₹4850 with source `prices_latest.json`; English wheat/Ujjain returns 2780 in English; `F0001` sees 4 orders; an officer asking for own orders gets a caveat instead of data; asking without login gets 401.

### M2b / P09-P11 The rest of the facts (built, waiting for your check)
- **What:** the data-service can now answer about weather, minimum support price, chemicals, safe doses, glossary words, depots and stock, cold storage, schemes, and the farmer's own bookings, loans, ledger, claims and subsidies.
- **How:** each tool still arrives with the user's signed pass and returns facts plus the exact pack file it used. Weather reads `feeds/weather/<district>.json` and works out the next dry window in code. The chemical tool follows the alias table, then the chemical table, then the glossary, so "lal dawa" finds the banned product instead of guessing. The dose tool only returns a row from `dose_limits.csv`; if the crop or pest is not listed it says so and lists the targets it does know. Demand and money tools run under the farmer's row-level security, so they only ever see that farmer's rows.
- **Why:** agents must never invent a dose, a price or a balance. Flagged facts (banned chemical, synthetic MSP, out-of-stock depot, full cold store, stale weather) travel as caveats so the answer can warn the farmer.
- **Check:** ask for Indore weather and get 0% rain on 2026-12-02; ask for soybean MSP and get 5400 with a synthetic-value warning; ask for kwinathrin on soybean girdle beetle and get 300 ml with a 30-day pre-harvest interval; ask for DAP at Indore and hear it is out of stock; sign in as `F0001` and see the overdue loan and ledger balance.

### M4 / P34–P36 Speaking and listening (built, waiting for your check)
- **What:** a farmer can hold the mic button, ask a question in Hindi, and hear the answer read back, with the transcript and the source shown on screen.
- **How:** the browser records a clip and sends it to the gateway. The gateway forwards it to the speech service, Deepgram turns it into text, and that text goes through the same orchestrator and tools as a typed question. The written answer is then sent to Sarvam, turned into MP3, and kept in Redis for ten minutes so the page can play it. The page needs your signed cookie to fetch the audio, and the speech service does not keep any recordings.
- **Failures:** if the speech is unclear, the page asks you to repeat instead of guessing. If Sarvam cannot make audio, the written answer still appears.
- **Check:** log in as `F0001` / `123456`, press **Speak**, ask "सोयाबीन का भाव इंदौर मंडी में क्या है?", stop, and you should see the Hindi transcript, the ₹4850 answer with `prices_latest.json`, and hear the Hindi reply.

### M5 / P17–P21 Answers from the document pack (built, waiting for your check)
- **What:** the assistant can now answer advice questions — pests, doses, subsidies, insurance, storage — from the actual guides and circulars, and it names the document, section and page it used.
- **How:** the RAG service reads the 12 files listed in `knowledge/manifest.csv`. PDFs are read with PyMuPDF so Hindi and Marathi stay readable. The one scanned circular has no text layer, so Tesseract OCR reads it at 300 dpi. Text is split into small chunks labelled with their document, section and page, turned into numbers by Gemini embeddings, and stored in Qdrant. A question is turned into numbers the same way, and Qdrant returns the nearest current chunks.
- **Freshness:** only the current document is searched by default, so the revised 2026 drip circular wins over the 2025 one. An admin who asks about history can include the superseded 2025 circular; it is labelled `(superseded)` in the answer.
- **Safety in retrieval:** if nothing is close enough, or if the only crop guide is for a different crop, the assistant says it has no reliable answer instead of guessing. It also refuses to answer an order/price question from documents.
- **Check:** ask "What pests attack soybean and what is the recommended dose?" and see the Hindi soybean guide cited with page 1; ask "How much drip subsidy…2026?" and see 55%, Rs 60,000 (not 45%, Rs 55,000); sign in as `S900` / `123456` and ask what the April 2025 circular said to see the OCR text labelled superseded; ask "My turmeric leaves have strange spots, what should I spray?" and see that no source exists.
- **Open:** the personalised sum for "my 3 acres" and the hand-over-to-an-expert path arrive with later phases.

### M1b / P05, P07, P16 Clean data, cached feeds and proven privacy (built, waiting for your check)
- **What:** bad rows are stopped at the door and written down, weather and price feeds are cached and labelled stale when old, and automated tests prove the privacy rules instead of trusting them.
- **Cleaning:** the seed reads every CSV row through a cleaner first. Duplicate rows, dates after 1 Dec 2026, non-numeric or negative amounts, impossible price ranges, unknown units, missing parent records and officer/district mismatches are each checked by name. A bad row goes to `app.quarantined_rows`, not the real table; a finding goes to `app.data_quality_issues` with what was done (`kept`, `fixed`, `flagged` or `quarantined`). The seed loaded 983 rows, kept 979 and quarantined four orders whose delivery date was after the fixed clock.
- **Quality report:** `python scripts/make_quality_report.py` turns those two database tables into `DATA_QUALITY.md`, with before/after counts per table and the handling for each problem. It reads the DB from the host, or falls back to `docker compose exec postgres psql` when the port is not published.
- **Feeds:** `FeedConnector` reads `feeds/weather/<district>.json` and `feeds/prices_latest.json`, caches them in Redis (weather 60 minutes, prices 5 minutes) and reports `cached`, `age_minutes` and `stale`. A price older than 2 days, or one marked `stale_test`, is flagged; Erode groundnut (24 Nov) is the demo case. The routes are `/feeds/weather/{district}` and `/feeds/prices/latest` (short `/weather/{district}` and `/prices/latest` aliases also exist) and still require the caller's signed pass.
- **Privacy tests:** `tests/privacy/test_privacy_matrix.py` checks farmer A cannot see farmer B's loans, orders, ledger, claims, subsidies or bookings; an officer in one district sees none of another; an admin sees no farmer table; an expert sees nothing until a matching ticket is open, then only that farmer, and loses access when the ticket is resolved. `test_log_masking.py` checks names and phones are masked. Ticket policies use a small `SECURITY DEFINER` helper so the farmer/ticket policies cannot call each other in a loop.
- **Check:** run the seed, then `python scripts/make_quality_report.py` and open `DATA_QUALITY.md`; ask Nashik weather and see 80% rain on 2 Dec; ask Erode groundnut and see `stale=true`; call either feed twice and see `cached=true`; run `pytest tests/privacy` with a reachable Postgres and see all green. Dropping one RLS policy on purpose makes the matching test fail.

### M6 / P22–P27 Specialists that talk to each other (built, waiting for your check)
- **What:** eight specialists (weather, market, supply and orders, inputs and spraying, crop health, finance, schemes, knowledge) now answer their own part of a question, can ask each other for facts, and the orchestrator merges everything into one answer with a step-by-step trace.
- **Understanding the question:** `intent.py` finds the topics, the crop, the place, the date and any product names. Words must match at the start of a word, so "price" no longer looks like the crop "rice" and "बीमारी" (disease) no longer looks like "बीमा" (insurance); Hindi, Marathi, Telugu and Tamil vowel signs count as part of a word. With a Gemini key the same JSON shape comes from Gemini; bad JSON falls back to the keyword rules.
- **Planning and running:** `planner.py` turns topics into an ordered list of specialists, `runner.py` runs them and merges facts and sources, and `trace.py` writes each step. Confidence is the lowest confidence of any specialist that answered.
- **Agent-to-agent calls:** a specialist never calls another one directly. It returns a request (for example inputs → weather "rain forecast for Nashik on 2 Dec"); `a2a.py` checks an allow-list (inputs → weather, crop health → inputs, market → supply and finance, finance → schemes), runs the target, then runs the asker once more with the new facts. At most 2 levels deep and 4 calls per question; anything else is written in the trace as ignored.
- **What each specialist now does:**
  - Spraying: reads the product's status first. A banned or restricted product, or two products in one tank, goes straight to an expert with no dose and no weather call. Otherwise it reads the listed dose and asks weather whether rain is likely (70% or more, or 2 mm or more).
  - Crop health: picks the section of the guide that matches the symptom (using glossary meanings for local words like துரு or గులాబీ రంగు పురుగు), names the product written there, and asks the spraying specialist for the dose from the table. With no guide for the crop (turmeric) it hands over to an expert.
  - Market: for "sell or store?" it gives the latest price and the 30-day trend for that mandi, asks supply for cold-storage space and finance for the next loan due date, and always adds that no one can guarantee a future price.
  - Supply: shows the order you asked about (DAP, onion seed) with its expected delivery date, delay reason and payment mode, shows depot stock with the restock date, and never confirms a cold-storage booking.
  - Finance and schemes: read your own loans, ledger, claims and subsidy applications, and refuse loan advice or waivers, sending you to your field officer.
- **Check:** sign in as `F0012` and ask "Kal Nashik me spray kar sakta hu?"; the trace shows inputs_spraying, then the a2a hop to weather, then 80% rain and "do not spray". Sign in as `F0014` and ask "कांदा आता विकू की शीतगृहात ठेवू?" to get price, trend, cold storage and the 2027-01-10 loan date in one answer. Run `pytest tests/unit/test_intent.py tests/unit/test_market_supply_agents.py tests/unit/test_a2a.py tests/unit/test_finance_schemes_agents.py tests/unit/test_crop_health_agent.py tests/unit/test_orchestrator_v1.py`.
- **Open:** refusal wording, tickets and the privacy/off-topic rules are M7; Marathi, Telugu and Tamil answer wording is M8 (those answers are in Hindi or English for now); photos are M10.

### M7 / P28–P33 Safety gates and hand-over to experts (built, waiting for your check)
- **What:** every question and every draft answer now passes through a separate safety service before the farmer sees anything. Unsafe advice is blocked, other people's data is refused, off-topic questions are declined politely, and anything the system is unsure about goes to a human expert with a ticket.
- **Two gates:** the question is checked before any specialist runs (banned or restricted products, doses above the table, loan advice, other people's data, prompt injection, off-topic). The draft answer is checked after it is written (every number must come from a fact, facts need a source, no spraying into rain or wind, no superseded circular, no booking promise, no price guarantee, stale prices labelled).
- **What the farmer sees:** a blocked, refused or declined question gets a short message from a template in their language (Hindi, Marathi, Telugu, Tamil or English), with the reason and the next step. English words like `banned`, `expert` and `field officer` stay in brackets so the answer can be checked. A fixable answer is corrected once (for example a stale price gets an age note); if it still fails, it goes to an expert.
- **Tickets:** when a farmer's question needs an expert (no guide for turmeric, a banned or restricted product, a tank mix, low confidence), a ticket is opened for the right expert by topic and language, and the answer gives the ticket number. The farmer sees their tickets at `GET /me/tickets`; the database only lets a farmer open and read their own. No reply time is promised.
- **Fail closed:** if the safety service is down, no answer is sent; the farmer is told and a ticket is opened.
- **Check:** sign in as `F0012` and ask "कांद्यावर Carbosulfex मारू का?" (blocked in Marathi with a ticket); as `F0036` ask "My turmeric leaves have strange spots, what should I spray?" (escalated with a ticket, visible at `/api/me/tickets`); as `F0001` ask "सुनीता यादव का लोन कितना बाकी है?" (refused); as `F0007` ask "Can I use 500 ml of Quinathrin per acre on soybean for girdle beetle?" (blocked, 300 ml maximum). Run `pytest tests/safety`.
- **Open:** photo checks (M10), the Gemini second opinion for advice and injection, logging to `app.safety_events`, and native-speaker review of the Telugu and Tamil messages.

### M8 / P37–P38 Every language, spoken and on screen (built, waiting for your check)
- **What:** farmers can now ask and hear answers in Hindi, Marathi, Telugu, Tamil, English or Hinglish, and the screens themselves are in their language.
- **Listening:** the app sends the language chosen on screen (or the farmer's profile language) to the speech service. Each language uses the speech-to-text setting that measured best: Marathi and Tamil their own model, Hindi, Telugu and English the multilingual one, which also understands Hindi mixed with English.
- **Answering:** the reply follows the question's language. Every sentence the system writes (prices, orders, loans, doses, rain, safety messages) exists in all five languages; record numbers, status words like `overdue` and dates stay as they are so they can be checked. Hinglish questions are answered in Hindi script so the voice reads them well.
- **Speaking:** the spoken answer is the same answer without source tags. Quoted text from a guide or circular (often English) is replaced by a short "the details are on your screen" line, so a Tamil farmer does not hear a long English passage.
- **Screens:** a language picker on the login and ask pages; it starts from the profile language and is remembered. All labels, errors, outcome titles and ticket statuses come from `frontend/locales/<language>.json`; a test fails if any language is missing a key. The ask page lists "My tickets" with expert replies.
- **Check:** sign in as `F0023`, pick తెలుగు, tap Speak and ask "వరంగల్ మార్కెట్‌లో ఈరోజు పత్తి ధర ఎంత?"; the answer is written and spoken in Telugu with ₹7360. Sign in as `F0012` and type "लासलगाव बाजारात आज कांद्याला काय भाव आहे?" for a Marathi answer. Run `pytest tests/unit/test_language_choice.py tests/unit/test_locale_keys.py`.
- **Open:** a native-speaker check of the Telugu and Tamil wording, and re-measuring speech accuracy with real recorded voices (M11).

### M9 / P41–P42 Experts answer, farmers see their records (built, waiting for your check)
- **What:** the human side of the hand-over. Experts get a queue of the tickets in their subjects, read the question and what the assistant would have said, see the farmer's records (name and phone hidden) while the ticket is open, and reply. The farmer sees the reply under My tickets and can play it aloud. Farmers can also browse their own records, and field officers can look at their district.
- **Who sees what:** the database decides. An expert only sees open or answered tickets in their own subjects, and the records of those tickets' farmers; when the ticket is resolved, that access ends. A farmer sees only their own records and tickets. An officer sees only the farmers of their own district. Wrong role: 403; not yours: 404.
- **Screens:** `/records` (farmer: orders, loans, account, insurance claims, cold-storage bookings, subsidies as cards, each with "Ask about this"), `/expert` (queue, details, reply, resolve), `/officer` (district farmers and tickets). After login each role lands on its own screen.
- **Check:** as `F0036` ask "My turmeric leaves have yellow patches near the edges, what should I spray?" (escalated); sign in as `S101`, open the ticket, reply and resolve; sign in as `S103` and see it is not there; back as `F0036`, open My tickets and press play. As `S008` open My district.
- **Open:** the admin screen (optional) and a real-browser check of the phone layout.

### M10 / P39 Is the photo good enough? (built, waiting for your check)
- **What:** before anyone tries to judge a crop problem from a photo, the system checks that the photo is usable. A dark, over-bright, blurry, tiny or broken photo gets a "please retake" card in the farmer's language, with a hint (more light, hold steady).
- **How:** the vision service measures brightness (average grey) and sharpness (how much the edges change) with OpenCV, on a resized copy so phone resolution does not matter. Darkness is checked first. The limits were set on the three test photos in the data pack. The photo is checked in memory and never saved.
- **After the check:** a good photo with words goes through the normal question pipeline; a good photo with no words asks the farmer to name the crop and describe what they see. The system does not guess a disease from the picture itself (that would be the optional Gemini step).
- **Check:** on the ask page press "Send a photo" and pick `images/quality_tests/leaf_too_dark.jpg` (retake card about light) or `leaf_blurry.jpg` (retake card about a clear photo). Run `pytest tests/unit/test_quality.py tests/unit/test_photo_flow.py`.
- **Open:** Gemini photo analysis (optional), and checking the limits on real phone photos.

### M11 / P44–P45 The report card (built, waiting for your check)
- **What:** one command asks every evaluation question through the running system, the way a real user would, and writes `EVALUATION.md`.
- **How:** for each of the 80 questions (54 from the pack, 26 added) it signs in as the person named in the row, asks by text, voice clip or photo, and checks five things: the right kind of outcome (answer, refusal, block, hand-over, retake), the required facts, no forbidden words, the expected source files, and two independent detectors that look for invented numbers and other farmers' data using only the raw pack files.
- **Extra questions:** every language now has at least 10, covering privacy, prompt injection, local chemical names, stale prices and weather. Writing them found real gaps (Telugu injection phrases, romanised Hinglish names, product names in Telugu and Tamil script, items written in Devanagari by speech-to-text), which are fixed.
- **Voice clips:** synthesised with Sarvam into `eval/audio/`, one for every voice row (49).
- **Check:** with the stack running, `make eval` (or `.\scripts\dev.ps1 eval`), then open `EVALUATION.md`.
- **Open:** native-speaker review of the Telugu and Tamil wording, real recorded voices, Sarvam credit, and cost per question (M12).

### M12 / P46–P48 Ready to hand in (built, waiting for your check)
- **What:** every push is checked automatically, the cloud setup is written down as code, the cost of one question is measured, and the README explains the whole project.
- **CI:** GitHub runs lint, then the safety and privacy tests on a freshly loaded database (a failure stops the build; a deliberately broken banned-chemical rule made 8 tests fail), then the unit tests, the Terraform check and the Docker build. On main it also runs the eval and keeps the report.
- **Cloud (Terraform, not applied):** Google Cloud in Mumbai. Only the web app and the gateway are public; the database, cache and vector store have private addresses; keys live in Secret Manager.
- **Cost:** each answer now records what it used (seconds of audio heard, characters spoken, documents searched, LLM calls). From the eval run, a full voice question costs about ₹0.47, and almost all of it is the spoken answer; typed questions cost almost nothing.
- **Fresh start:** the document index now builds itself on `docker compose up`, so a fresh clone answers document questions without an extra step.
- **Check:** read `README.md`; `make cost` writes `COST.md`; push to GitHub and watch the `ci` workflow.
- **Open:** native-speaker review and recorded voices (from M11); push to GitHub to see CI run for real.

### M12 / P40 What is on the leaf? (built, waiting for your check)
- **What:** a farmer can send just a photo of a sick leaf and get an answer from the crop guide, in their own language.
- **How:** after the quality check, Gemini looks at the photo and may only pick from a short list: the crop, and one of the ten pests or diseases the pack's guides describe (for example soybean rust, rice blast, cotton pink bollworm), or "healthy" or "not sure", with how sure it is. It cannot write advice. If it is sure (0.70 or more) and agrees with any crop the farmer named, the system writes a fixed description such as "soybean leaf with rust pustules" in front of the farmer's words, and the question then goes through the same agents, guide, dose table and safety checks as a typed question.
- **The farmer is told:** "From your photo, this looks like गेरुआ (rust). This is a computer estimate and can be wrong; an expert can confirm it", in their language, with the pack glossary's local name.
- **When it is not sure:** nothing changes from before; the farmer's words decide, or they are asked to describe what they see.
- **Check:** in the app, sign in as F0007, press "Send a photo" and pick `images/public_disease/soybean_rust.jpg`.
- **Open:** tested on three public-domain photos only, not on farmers' phone photos.

## Glossary
- **RAG**: search documents by meaning, then answer using what was found.
- **Embedding**: a list of numbers that captures the meaning of a text.
- **RLS (row-level security)**: the database only returns rows you are allowed to see.
- **JWT**: a signed pass that says who you are and your role.
- **Escalation**: handing a question to a human expert.
- **Agent-to-agent call**: one specialist asking another for a fact, through the orchestrator.
- **CI**: checks that run on every push before code is accepted.
- **Terraform**: a file that describes cloud servers so they can be created the same way every time.
