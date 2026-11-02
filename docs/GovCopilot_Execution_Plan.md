# GovCopilot — 10-Day Execution Plan (with 7-Day Compression)

> Historical planning document. For current stack, scope and runnable commands,
> follow [the implementation guide](guideline/README.md) and [status](status/README.md).

> Built for **vibecoding**: you steer, an AI coding assistant writes most of the code, and you verify.
> Companion to `GovCopilot_System_Design.md`. All tools are free and open source.

---

## 0. How to Use This Plan

**Golden rules**

1. **Vertical slices, not layers.** By the end of Day 4 you should already have one question going from UI → API → MCP → RAG → answer with citations. Polish later.
2. **Data first.** A clean corpus matters more than any fancy agent. Bad data = bad demo.
3. **Commit daily** with a tag (`day-01` ... `day-10`) so you can roll back when vibecoding breaks something.
4. **Never accept code you haven't run.** After each AI-generated chunk: run it, test it, then commit.
5. **Freeze features on Day 8.** Days 9-10 are for testing, evaluation, and demo only.
6. **Always keep a working demo.** Every evening the `main` branch must start with `docker compose up`.

**Daily rhythm (suggested)**

| Time block | Activity |
|---|---|
| 30 min | Review yesterday, write today's 3 goals in `TODO.md` |
| 3-4 h | Build with AI (one feature at a time, small prompts) |
| 1 h | Test + fix + commit |
| 30 min | Update README / notes, write tomorrow's first prompt |

**Vibecoding workflow that works**

1. Put `GovCopilot_System_Design.md` in the repo as `docs/architecture.md` and **attach it to every AI session** as context.
2. Give the AI one task, one file or module, with expected input/output and a test.
3. Ask for tests with the code ("also write pytest for it").
4. Paste the error log back when something fails. Do not rewrite by hand unless it is faster.
5. Keep a `docs/DECISIONS.md` file. When you change something, tell the AI so it stays consistent.

**Suggested tools (free tiers)**: any AI IDE or chat you already use (Claude, Cursor, Copilot free tier, Continue.dev with local Ollama, Aider). The project itself must not depend on paid APIs.

---

## 1. Overview Timeline

| Day | Theme | Main Output |
|---|---|---|
| 1 | Setup + data discovery | Repo, Docker skeleton, Ollama running, first Acts downloaded |
| 2 | Ingestion pipeline | Clean structured corpus in Postgres (sections) |
| 3 | Embeddings + hybrid retrieval | `search_laws` works, first retrieval metrics |
| 4 | RAG generation + MCP server + API | **First end-to-end Q&A with citations** (vertical slice) |
| 5 | Frontend "Ask the Law" + auth + audit log | Hero 1 usable in the browser |
| 6 | PII vault + RTI backend | Redaction pipeline and RTI data model |
| 7 | LangGraph RTI agent + approval UI | **Hero 2 end to end** |
| 8 | Hero 3 + audit explorer + dashboard | Feature freeze |
| 9 | Evaluation, hardening, bug fixing | Metrics table, tests, security pass |
| 10 | Demo, docs, packaging, submission | Video, README, pitch deck |

### 7-Day Compression (if you only have a week)

| Day | Merge |
|---|---|
| 1 | Day 1 + Day 2 (use **bdlaws HTML only**, 10-15 Acts) |
| 2 | Day 3 + first half of Day 4 |
| 3 | Rest of Day 4 + Day 5 |
| 4 | Day 6 + start of Day 7 (use regex PII only, skip NER) |
| 5 | Rest of Day 7 (RTI graph) |
| 6 | Day 8 **simplified** (Hero 3 as a single endpoint) + Day 9 (eval minimal) |
| 7 | Day 10 |

**Cut list if time runs out (cut in this order):** optional Hero 4 → NER for names → Redis/worker → MinIO (use local folder) → Grafana/Langfuse → Keycloak → PDF redaction (keep text redaction) → OCR.

---

## 2. Day-by-Day Plan

---

### DAY 1 — Foundation and Data Discovery

**Goal:** A running skeleton and a verified understanding of the data.

**Tasks**

1. Create the GitHub repo `govcopilot` using the folder structure from the design doc (empty folders with `README` stubs).
2. Write `docker-compose.yml` with: `db` (pgvector/pgvector:pg16), `ollama`, `redis` (optional). Run `docker compose up -d`.
3. Pull models:
   ```bash
   ollama pull qwen2.5:7b-instruct      # or qwen2.5:3b-instruct on weak machines
   ollama pull bge-m3                   # embeddings
   ```
4. Create the FastAPI skeleton with `/health` and the SQLAlchemy + Alembic setup. Connect to Postgres.
5. Create the Next.js skeleton (`npx create-next-app`), add Tailwind and shadcn/ui, load **Noto Sans Bengali** font.
6. **Data discovery (most important):**
   - Open `bdlaws.minlaw.gov.bd`, inspect the HTML structure of one Act page (how are sections, chapters, Bangla/English versions laid out?).
   - List 15-25 target Acts (see below).
   - Check `infocom.gov.bd` for the RTI Act, rules and regulations (PDF/HTML).
7. Smoke-test Ollama in Bangla: ask 5 legal questions in Bangla and record the quality (screenshot for the pitch).

**Target Acts for the MVP corpus (verify each is in force on bdlaws):**

- Right to Information Act 2009 (+ rules/regulations) ← *mandatory*
- Building Construction Act 1952 (ইমারত নির্মাণ আইন) ← *mandatory (Hero 1)*
- Pourashava Act 2009, Local Government (City Corporation) Act 2009, Union Parishad Act
- Code of Civil Procedure 1908, Penal Code 1860, Evidence Act 1872 (variety)
- Digital/Cyber security related law currently in force (check status)
- Environment Conservation Act 1995, Bangladesh Water Act 2013 (river/construction examples)
- Registration Act 1908, Land-related Acts (State Acquisition and Tenancy Act 1950)
- Government servants conduct rules (if available)

**Vibecoding prompts**

> "Create a docker-compose.yml for: pgvector/pgvector:pg16 with a named volume and healthcheck, ollama/ollama with a named volume, and redis:7. Add a Makefile with `up`, `down`, `logs`, `pull-models` targets."

> "Scaffold a FastAPI project in apps/api with: config via pydantic-settings reading .env, async SQLAlchemy 2 engine, Alembic initialised, a /health route that checks the DB, and a pytest that tests it."

**Sources:** bdlaws.minlaw.gov.bd, infocom.gov.bd, Ollama library, Docker docs.

**Done when:** `docker compose up` works, `/health` returns OK, `ollama run qwen2.5:7b-instruct` answers in Bangla, Acts list is finalized in `data/acts_list.csv`.

---

### DAY 2 — Ingestion Pipeline (Crawl → Clean → Structure)

**Goal:** Acts stored as structured sections in Postgres.

**Tasks**

1. Write `crawl_bdlaws.py`:
   - Respect `robots.txt`, 1-2 sec delay, cache raw HTML into `data/raw/`.
   - Download the Bangla and English versions where available.
2. Write the **parser**: HTML → `{act, chapters[], sections[{no, title, body}]}`. Start with one Act, then generalize.
3. Normalization utilities:
   - Unicode NFC, strip HTML noise, collapse whitespace
   - Bangla ↔ ASCII digit conversion helper (for section numbers and search)
   - Detect "repealed/omitted" (বিলুপ্ত / রহিত) sections and set status
4. Write Alembic migrations for `acts`, `sections` (from the design doc schema).
5. Loader script `make ingest` → inserts everything into Postgres. Print a summary (Acts, sections count).
6. **Bonus (only if the first 5 are done):** for 2-3 Gazette/circular PDFs, run PyMuPDF text extraction; if garbled, try the Bijoy→Unicode converter or Tesseract `ben`.
7. Spot check: read 20 random sections in the DB against the website. Fix parser bugs now.

**Vibecoding prompts**

> "Here is the HTML of one Act page from bdlaws.minlaw.gov.bd (paste ~200 lines). Write a BeautifulSoup parser that returns chapters and sections with section number, title and text. Output dataclasses. Write pytest tests using this saved HTML fixture."

> "Write normalize.py: NFC normalization, Bangla digits to ASCII and back, whitespace cleanup, and a function that detects sections marked repealed (বিলুপ্ত, রহিত). Include tests."

**Sources:** bdlaws HTML pages (cached), RTI Act PDF from infocom.gov.bd.

**Done when:** ≥ 15 Acts and ≥ 1,500 sections in Postgres, parser tests pass, a `data/processed/corpus.jsonl` backup exists (so you can restore quickly).

---

### DAY 3 — Chunking, Embeddings, Hybrid Retrieval

**Goal:** `search_laws("query")` returns the right sections.

**Tasks**

1. Implement `legal_chunker.py` (rules in design doc §7.1): one chunk per section, split long ones, prepend breadcrumb.
2. Create `chunks` table with pgvector (1024-dim) + tsvector + trigram indexes.
3. `embed_and_index.py`: batch-embed with bge-m3 (via Ollama `/api/embed` or sentence-transformers), batch size 32, progress bar, resumable.
4. Implement `retriever.py`:
   - vector search, keyword search, RRF fusion (SQL from the design doc)
   - optional filter by Act
5. Implement `reranker.py` using `BAAI/bge-reranker-v2-m3` (CrossEncoder). If the machine is slow, make it toggleable by env var.
6. **Write the golden set early:** create `eval/golden_qa.jsonl` with **30 questions now** (grow to 50+ later): `{question, lang, expected_act, expected_section}`. Write them by reading the corpus yourself (mix Bangla/English).
7. `run_eval.py`: compute Recall@5 and MRR for: vector-only, hybrid, hybrid+rerank. Save the table to `eval/results/`.

**Vibecoding prompts**

> "Write legal_chunker.py. Input: sections from Postgres. Output: chunks with breadcrumb 'Act > Chapter > Section N'. Rules: one chunk per section; if over 800 tokens, split on sub-section markers like (১), (২), (ক) with 80 token overlap in long text only. Include tests."

> "Write retriever.py using asyncpg/SQLAlchemy that runs the hybrid RRF SQL below (paste SQL), returns top-k with scores, and accepts an optional act filter. Add a CLI: `python -m services.rag.retriever 'query'`."

**Sources:** Hugging Face `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3`, your corpus.

**Done when:** A CLI query returns sensible sections; the eval table shows hybrid+rerank ≥ vector-only (screenshot this).

---

### DAY 4 — RAG Generation + MCP Server + API (First Vertical Slice)

**Goal:** Ask a question through the API and get a cited answer. **This is the most important checkpoint.**

**Tasks**

1. `generator.py`: prompt builder (design doc §7.3), call Ollama (`/api/chat`) with JSON mode, streaming optional.
2. `guardrails.py`:
   - citation validator (every `[Sx]` exists, section numbers match)
   - low-confidence threshold → "not found" response
   - repealed-law banner
3. **MCP server** (`services/mcp_server/server.py`) using FastMCP. Implement first 4 tools: `search_laws`, `get_section`, `list_related_sections`, `log_audit_event`. Add the `@audited` decorator (stub is fine today).
4. Test the MCP server with the **MCP Inspector** (`npx @modelcontextprotocol/inspector`) and optionally connect it to Claude Desktop/Cursor to see tools working. Screenshot for the pitch.
5. FastAPI `POST /ask`: calls the retriever → generator → returns `{answer, citations, verdict, confidence}`. Start with direct calls; the agent will call MCP tools on Day 5-7.
6. Audit table + hash chain (`audit_events`) with `append_event()` and unit tests (including a tamper test).
7. Add `verify_audit_chain` function and `/audit/verify` endpoint.

**Vibecoding prompts**

> "Using the official MCP Python SDK (FastMCP), create an MCP server exposing tools search_laws(query, lang, top_k, act_filter), get_section(act_id, section_no) and log_audit_event(actor, action, payload). Tools call functions in services/rag. Run over streamable-http and stdio. Include a README with how to test with MCP Inspector."

> "Implement a hash-chained audit log in Postgres: append_event computes sha256(prev_hash + canonical_json(event)). Write verify_chain that returns the first broken id. Write a pytest that tampers one row and expects verification to fail."

> "Write the generation prompt for Bangladeshi legal Q&A. Output must be JSON with answer, verdict, citations [{id, act, section}], confidence. Add a validator that rejects any citation not in the retrieved sources, with tests."

**Done when:** `curl -X POST /ask -d '{"question":"..."}'` returns a grounded answer with real section citations; MCP Inspector lists and runs your tools; audit tamper test passes.

---

### DAY 5 — Frontend "Ask the Law" + Auth + Agent Uses MCP

**Goal:** Hero 1 works in the browser, and the agent layer talks to MCP.

**Tasks**

1. Auth: users, roles, departments tables; seed 3 demo users (officer, reviewer, admin). `POST /auth/login` with JWT, `get_current_user` dependency, role guard.
2. Frontend:
   - Login page
   - Layout with sidebar, language toggle (bn/en), top bar showing audit status badge
   - **Ask page:** input, streaming answer, **citation cards**, right-side source viewer that highlights the cited section
3. Wire the **compliance graph** (LangGraph) so it calls tools **through the MCP client** (`langchain-mcp-adapters`): extract facts → sub-queries → `search_laws` → verdict card.
4. Add `/compliance/check` and a "Compliance Check" tab: form (project type, location type, height, use) → verdict card (Likely compliant / Needs approval / Not found) + clauses list.
5. Log every query in `queries` and `query_citations` and emit audit events.

**Vibecoding prompts**

> "Build a Next.js (App Router, TypeScript, Tailwind, shadcn/ui) page /ask. Left: a chat-like question box and an answer panel rendering Markdown with clickable [S1] citation chips. Right: a SourcePanel that shows the full section text for the selected citation with the cited sentence highlighted. Fetch from POST /api/ask with SSE. Use Noto Sans Bengali. Mobile responsive."

> "Create a LangGraph graph 'compliance_graph' with nodes: extract_facts, plan_queries, retrieve (calls MCP tool search_laws via langchain-mcp-adapters), judge, build_card. State is a TypedDict. Return a verdict card JSON. Add tests with a mocked MCP client."

**Done when:** You can log in, ask a Bangla question, see an answer with clickable citations, and run a compliance check; the audit log shows each step.

---

### DAY 6 — PII Vault + RTI Backend

**Goal:** Reliable PII detection/redaction and the RTI data model.

**Tasks**

1. Add `rti_requests`, `rti_documents`, `redactions`, `rti_events` migrations. Encrypt applicant fields.
2. `services/pii/recognizers_bd.py`:
   - Normalize Bangla digits first
   - Presidio `PatternRecognizer`s for NID (10/13/17 digits + context words), BD mobile, email, bank/bKash/Nagad, TIN
   - Address keyword recognizer; optional name rules (জনাব, বেগম, মোঃ)
3. `analyzer.py` / `anonymizer.py` and policies (`rti_default`, `court_record`).
4. **Synthetic data:** generate 100 fake RTI requests + 20 fake documents with fake PII (Faker + your LLM). Save in `data/synthetic/` (clearly marked as fake).
5. PII eval script: precision/recall per entity type on the synthetic set.
6. MCP tools: `detect_pii`, `redact_text`, `redact_pdf` (PyMuPDF: find spans → add redaction annotations → `apply_redactions()` so underlying text is truly removed).
7. RTI REST endpoints: create request, list, detail, upload doc, accept/reject redaction.
8. Deadline function `compute_rti_deadline` (working days; make the holiday list a config file). Statutory periods come from the RTI Act. **Read the Act text yourself and confirm the exact day counts before hardcoding.**

**Vibecoding prompts**

> "Write Presidio custom recognizers for Bangladesh: NID (10, 13, 17 digits, after converting Bangla digits to ASCII; boost with context 'জাতীয় পরিচয়পত্র', 'NID', 'এনআইডি'), BD mobile numbers (+8801XXXXXXXXX / 01XXXXXXXXX), bKash/Nagad numbers by context. Return spans mapped back to ORIGINAL text offsets. Add pytest with Bangla and English examples."

> "Using PyMuPDF, write redact_pdf(path, spans, out_path) that finds each span's rectangles with page.search_for or word coordinates, adds redaction annotations, applies them so the text layer is removed, and returns a report. Include a test that extracted text no longer contains the PII."

**Done when:** PII recall on NID/phone ≥ 0.9 on synthetic data; a PDF with fake PII comes out truly redacted; RTI CRUD endpoints work.

---

### DAY 7 — RTI Agent (LangGraph) + Approval UI (Hero 2)

**Goal:** Hero 2 works end to end with human approval.

**Tasks**

1. Build `rti_graph.py` (design doc §9.1): `intake → classify → legal_check → (exempt? refusal : locate) → redact → draft → officer_review (interrupt) → finalize`.
   - Use LangGraph **PostgresSaver** checkpointer and `interrupt()` for approval.
   - All tool calls go through MCP.
2. Tools: `classify_rti_request`, `draft_rti_response` (Bangla letter template + LLM fill; keep the formal structure in a Jinja template so the LLM only fills the variable parts).
3. Endpoints: `POST /rti/{id}/run`, `POST /rti/{id}/approve` (resume graph with decision and comments).
4. Frontend:
   - **RTI Inbox** (status filters, overdue badge)
   - **RTI Detail:** timeline stepper, cited legal basis, original vs redacted viewer with per-redaction accept/reject, draft editor, Approve / Request changes buttons
5. Export the approved letter as PDF (WeasyPrint or `pdf` generation via reportlab/Typst; Bangla font embedding must be tested).
6. Add seed script: 5 demo RTI requests at different stages.

**Vibecoding prompts**

> "Build a LangGraph StateGraph for RTI processing with nodes intake, classify, legal_check, redact, draft, officer_review, finalize. Use PostgresSaver for checkpoints. officer_review uses interrupt() and resumes with {decision, comments}. Tools are fetched from the MCP server using langchain-mcp-adapters. Provide a runnable example and a test with a fake LLM."

> "Create a Jinja2 template for a formal Bangla RTI response letter (reference no, date, applicant, subject, body paragraphs, legal basis with section citations, officer signature block). Render to PDF with WeasyPrint using Noto Sans Bengali and verify conjunct characters render properly."

**Done when:** You can submit a request, watch the agent run, review redactions, approve, and download the PDF letter; audit shows the full trace.

---

### DAY 8 — Hero 3 + Audit Explorer + Dashboard (FEATURE FREEZE)

**Goal:** Complete the feature set. **No new features after today.**

**Tasks**

1. `simplify_graph.py` + `/simplify` + frontend page: paste/select text → simple Bangla summary, eligibility/documents/deadline checklist, English toggle, sentence-level citations back to the source.
2. Audit Explorer page: filters (actor, action, entity, date), JSON drawer, **Verify chain** button with green/red result.
3. Dashboard: counts (open/overdue RTI), recent queries, audit badge, quick actions.
4. MCP polish: finish remaining tools (`check_compliance`, `compute_rti_deadline`, `simplify_text`, `verify_audit_chain`), tool descriptions that the LLM understands, role-based tool access.
5. Show the MCP server working from a **second client** (Claude Desktop or Cursor, or the MCP Inspector) for the demo.
6. Add feedback buttons (👍/👎) on answers → `feedback` table.
7. Ingest remaining Acts/circulars to reach ~20-40 Acts.

**Vibecoding prompts**

> "Build the Audit Explorer page in Next.js: table with filters, pagination, row click opens a drawer with pretty JSON, and a 'Verify chain' button calling /audit/verify that shows a green success or a red banner with the first broken event id."

> "Create simplify_graph (LangGraph): segment input text, summarize in simple Bangla at grade-8 reading level, extract eligibility, required documents and deadlines as JSON, then verify each extracted item appears in the source text. Return items with the source sentence index."

**Done when:** All 3 heroes work from the UI; feature list frozen and tagged `v0.9`.

---

### DAY 9 — Evaluation, Hardening, Bug Fixing

**Goal:** Prove it works and make it stable.

**Tasks**

1. Grow the golden set to **50-100 questions**. Run the full eval: vector vs hybrid vs hybrid+rerank, citation accuracy, groundedness spot-check on 20 answers (manual), latency P50/P95. Save `docs/eval-report.md` with a table and a chart.
2. PII eval final numbers (precision/recall per entity).
3. Tests: run pytest, fix failing ones, add smoke tests for each endpoint. Add GitHub Actions (lint + tests).
4. Security pass: RBAC checks on every route and MCP tool, rate limiting, input limits, no secrets in git, prompt-injection test (put "ignore previous instructions" inside a source document and confirm it is ignored).
5. Performance: cache embeddings of frequent queries in Redis (or in-memory), pre-warm Ollama on startup (`keep_alive`), use a smaller model if latency > 15s.
6. UX pass: Bangla typography, empty states, loading skeletons, error toasts, mobile view.
7. Failure drills: kill Ollama, stop DB, disconnect internet. The system should fail gracefully with clear messages.

**Vibecoding prompts**

> "Write eval/run_eval.py that loads golden_qa.jsonl, runs retrieval in three modes (vector, hybrid, hybrid+rerank), computes Recall@1/3/5 and MRR, prints a markdown table, and saves a bar chart PNG."

> "Review this FastAPI project for security issues: missing auth checks, injection risks, unsafe file handling, secrets in code, CORS. List findings with file and line, then fix them."

**Done when:** Eval report exists with numbers, CI is green, a clean machine can run the project from the README.

---

### DAY 10 — Demo, Documentation, Submission

**Goal:** A polished submission.

**Tasks**

1. **README:** problem, architecture diagram (Mermaid), hero features with GIFs, quickstart (`make up && make ingest && make seed`), tech stack table, eval results, limitations, roadmap, license (MIT/Apache-2.0), data-source attributions.
2. **Demo video (3-4 min)** following the script in the design doc §18. Record in a quiet room, at 1080p, with Bangla UI; add English subtitles. Record a **backup** in case the live demo fails.
3. **Pitch deck (6-8 slides):** Problem → Solution → Demo screenshots → Architecture (MCP + RAG) → Eval numbers → Free/open-source + Bangladesh impact → Roadmap → Team/ask.
4. Prepare **sample data pack**: `corpus.jsonl` + `seed.sql`, so judges can run it fast.
5. Deploy option: keep it local-first. If a public demo is needed, use a free-tier VM or a Hugging Face Space for the frontend only, with a recorded video for the full flow.
6. Final checklist (below), tag `v1.0`, push, submit.
7. Rehearse the pitch 3 times, with a timer.

**Done when:** Submission uploaded, repo public (or shared as required), video and deck ready, a friend successfully ran the quickstart.

---

## 3. Data and Source Cheat Sheet (what to use when)

| Need | Primary source | Fallback |
|---|---|---|
| Acts and Rules (Bangla/English) | bdlaws.minlaw.gov.bd | Manually saved PDFs from ministry sites |
| RTI Act, rules, forms | infocom.gov.bd | bdlaws RTI Act page |
| Gazette / circulars | dpp.gov.bd, ministry sites | Only 3-5 clean PDFs; skip the rest |
| Citizen service descriptions | National Portal / a2i service pages | Write 10 sample services yourself from public info |
| Embeddings / reranker | Hugging Face `BAAI/bge-m3`, `bge-reranker-v2-m3` | `intfloat/multilingual-e5-base` |
| LLM | Ollama `qwen2.5:7b-instruct` | `llama3.1:8b`, `gemma3`, smaller 3-4B versions |
| Bangla OCR | Tesseract `ben` | EasyOCR |
| Bangla NER/classification | `csebuetnlp/banglabert` (fine-tune only if time) | Rule-based |
| Test requests and documents | **Synthetic** (you generate) | — |
| Evaluation questions | **You write** from the corpus | LLM-assisted, then manually verified |

> **Important:** never use real citizens' data. All RTI requests and PII in the demo must be synthetic and labeled as such.

---

## 4. Reusable Vibecoding Prompt Templates

**Context header (paste at the start of each AI session)**

> "I'm building GovCopilot, a RAG + agentic MCP system for Bangladeshi public servants. Stack: FastAPI, PostgreSQL+pgvector, LangGraph, MCP (FastMCP), Ollama (Qwen2.5, bge-m3), Next.js + Tailwind. Everything must be free and open source. The architecture doc is attached. Follow the folder structure exactly. Write production-quality code with type hints and tests. Today's task: …"

**Feature template**

> "Task: <one feature>. Files to create/modify: <paths>. Inputs/outputs: <schema>. Constraints: <performance, language, security>. Acceptance test: <pytest or curl>. Don't change other modules."

**Debug template**

> "Here is the error (full traceback), the file, and what I expected. Explain the root cause first, then give the minimal fix and a regression test."

**Review template**

> "Review the diff for bugs, security issues (auth, injection, PII leakage in logs), and mismatches with the architecture doc. Be strict."

**Refactor guard**

> "Do not rename public functions or change DB schema. If a schema change is needed, propose an Alembic migration separately."

---

## 5. Risk Watchlist (check every morning)

| Risk | Early warning | Action |
|---|---|---|
| Parser breaks on some Acts | Missing sections in counts | Skip that Act; keep the 15 good ones |
| Bangla answers are weak | Awkward grammar, wrong terms | Show source text verbatim first, summary second; use a bigger model for the final recording |
| Slow inference | > 20 s per answer | Smaller model, shorter context (top 4 chunks), cache |
| Vibecoding drift | AI rewrites working code | Small prompts, commit often, tests as a safety net |
| PDF/OCR rabbit hole | More than 3 hours with no progress | Drop it, use HTML-only sources |
| Scope creep | New idea appears after Day 6 | Write it in the roadmap, not in the code |

---

## 6. Final Submission Checklist

**Product**
- [ ] Hero 1: Ask the Law with citations and verdict card
- [ ] Hero 2: RTI workflow with PII vault, approval and PDF letter
- [ ] Hero 3: Plain-language Bangla summary
- [ ] MCP server with ≥ 8 tools, demonstrated from a second client
- [ ] RAG pipeline: hybrid + rerank + citation validation
- [ ] Audit log with a working **Verify chain** (and a tamper demo)

**Engineering**
- [ ] `docker compose up` brings up everything
- [ ] Alembic migrations, seed script, `.env.example`
- [ ] Tests passing, CI green
- [ ] Eval report with real numbers
- [ ] No secrets in git; synthetic data only

**Submission**
- [ ] README with GIFs and quickstart
- [ ] 3-4 minute demo video + backup recording
- [ ] Pitch deck
- [ ] Data-source attributions and license
- [ ] Disclaimer: "AI-assisted reference tool; officer verifies all outputs"

---

## 7. Pitch Lines (Bangladesh Context)

- *"Every answer comes with proof. Every action leaves a trail."*
- *"Runs fully offline on local hardware, so no citizen data leaves the office."*
- *"Zero licensing cost, so any upazila office can adopt it."*
- *"Built on Bangladesh's own laws, in Bangla first, and designed to plug into a2i and the Information Commission workflows."*
- *"The same engine works for any country: swap the data adapter."*

---

### Day-1 Quick Start (do this right now)

1. `git init govcopilot` and paste the folder structure.
2. Save both markdown files into `docs/`.
3. `docker compose up -d` with Postgres + Ollama; pull `qwen2.5:7b-instruct` and `bge-m3`.
4. Open bdlaws, pick the RTI Act, and inspect its HTML.
5. Start your first AI session with the context header above.
