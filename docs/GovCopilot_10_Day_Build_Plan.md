# GovCopilot BD — 10-Day Vibe-Coding Build Plan

> Historical planning document. For current stack, scope and runnable commands,
> follow [the implementation guide](guideline/README.md) and [status](status/README.md).

> **Version:** 1.0 · **Start:** whenever the team begins · **Duration:** 10 focused build days; 7-day fallback below  
> **Read first:** [`GovCopilot_System_Design.md`](GovCopilot_System_Design.md)  
> **Constraints:** Bangladesh context, **zero paid AI APIs**, real MCP server + real RAG, verifiable competition demo.  
> **Scope:** Three must-have features — **PolicyLens**, **PolicyDiff**, **ActionDesk**.

---

## 1. What “finished” means on competition day

You are not building a new national government platform in 10 days. You are building a **working, clearly scoped local prototype** that can:

1. Index **8–12 manually verified, public, official Bangladeshi government policy PDFs**.
2. Answer Bangla and English questions using **hybrid RAG**, with citations to exact PDF pages and source URLs; abstain if unsupported.
3. Show a **real MCP Python server** and a **real client call** connecting the agent to the indexed corpus.
4. Compare **two manually verified editions** of a policy, with marked textual differences and explanation drafts supported by both sources.
5. Generate a **JSON action checklist and a Markdown memo**, which a demo reviewer may approve/reject, with an audit log.
6. Produce an evaluation report and a reproducible demo with **no paid AI API calls**.

### Strict feature cutline

| Must ship | Can add only after all musts pass | Do NOT attempt |
|---|---|---|
| Real PDF ingest and metadata | PDF OCR for difficult scans | National identity login |
| Page-aligned hybrid RAG | Local reranking | Scrape all ministries |
| MCP tools actively called | Live source refresh job | Autonomous policy enforcement |
| Citation-backed chat | PDF highlight rectangles | Whole-country data lake |
| Two-version diff | Bangla speech input | Blockchain/ZKP |
| Draft + human approval | Pretty KPI dashboard | Actual agency integration without permission |

**Golden rule for vibe coding:** A green UI is not done until a test demonstrates that the backend genuinely uses a real official PDF, the index, the MCP tool, and the database.

---

## 2. First decisions (make these before writing code)

**Recommended project identity:** `govcopilot-bd`, “Policy Intelligence & Action Desk.”

**Corpus domain choice:** Cabinet Division + MoPA administrative policies, not procurement + finance + judiciary all at once. The first demo topic can be **government service simplification / administrative policies**.

**Official source pages to use (checked October 2026):**

| Source | Where to find the documents | How to use it in this sprint |
|---|---|---|
| Cabinet Division — policies | https://cabinet.gov.bd/pages/policies/ | Download 4–6 administrative/service-delivery guideline PDFs, copy exact source links |
| MoPA — policies | https://mopa.gov.bd/pages/policies | Download 4–6 policy PDFs; check for an authentic prior/amended pair |
| MoPA — notices (backup) | https://mopa.gov.bd/pages/notices/ | Use only if core corpus is short; notices are not automatically legislation |
| BG Press gazettes (backup) | https://www.dpp.gov.bd/bgpress/index.php/document/gazettes/index.html | Optional authority cross-check, not a required live API |
| Bangladesh Laws (backup) | https://bdlaws.minlaw.gov.bd/ | Optional limited legal reference; careful with amendments |

**Candidate starting titles** (seen in official listings, but you must open/download and verify each file):

- Cabinet Division: `সেবা সহজীকরণ নির্দেশিকা, ২০২৬`.
- Cabinet Division: `সরকারি দপ্তরের ওয়েবসাইট নির্দেশিকা, ২০২৬`.
- Cabinet Division: `মন্ত্রিসভা-বৈঠকের জন্য সারসংক্ষেপ প্রণয়ন... নির্দেশিকা` (2026 listing).
- MoPA: `জনপ্রশাসন প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা, ২০২৩`.
- MoPA: `জনপ্রশাসন প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা, ২০২৩ (সংশোধিত)` (listed January 2026).
- Other documents: pick by download quality and clear metadata, **do not invent titles or assume an amendment relationship**.

**One canonical stack for the sprint:** Next.js + Tailwind (frontend); FastAPI + SQLAlchemy/SQLite (backend); PyMuPDF (PDF); sentence-transformers BGE-M3 (embed); FAISS + SQLite FTS5 (RAG); local Ollama `qwen3:4b` (LLM); Python MCP SDK v2 (tool server/client); pytest (tests).

**Hardware gate (Day 1, early):** Test `ollama run qwen3:4b` and embedding a 3-sentence Bengali snippet before investing in UI. If the machine cannot handle it, switch immediately to `qwen3:1.7b` + smaller multilingual embedding and **rebuild the index**. If you cannot run local models at all, a no-paid-API demo may use a separately documented no-charge endpoint **only if permitted and available**, but that compromises local/offline/privacy claims; local is the primary plan.

---

## 3. Project management system (simple, enforceable)

Use **GitHub Issues** or a `TASKS.md` with columns `Backlog → In progress → Tested → Done`. Keep one branch per story and merge only when tests pass.

**Every issue must include:** Scope, input/output, affected files, source/document IDs, tests, acceptance criteria, and screenshot or command output.

**Daily rhythm:**

- **Start:** choose 2–4 small deliverables (avoid asking the coding agent to build a whole platform at once).
- **Implement:** request one file/module/API at a time; require type-checked code and tests.
- **Verify:** run commands yourself, inspect DB/index, and reproduce one user flow.
- **Close:** commit a working checkpoint, write known failures, and record the next dependency.

**Suggested Git tags:** `d1-sources`, `d2-scaffold`, `d3-ingestion`, `d4-retrieval`, `d5-chat`, `d6-mcp`, `d7-diff`, `d8-actions`, `d9-quality`, `d10-demo`.

**Do not skip version control.** AI coding agents can accidentally undo working integrations; use one safe commit per milestone.

---

## 4. Day-by-day roadmap (primary 10-day path)

## DAY 1 — Source acquisition, scope and hardware spike

**Goal:** Make the project real before writing architecture-heavy code. Finish with verified PDFs and a working local LLM, not a Figma mock.

### Tasks

1. Create Git repository, copy system design into `docs/`, set `.gitignore` for PDFs/indexes/DB/.env/exports.
2. Open the **Cabinet Division policies** and **MoPA policies** archives. Download **at least 6** readable public PDFs to `data/raw/`; target 8–12 by Day 3.
3. Populate `data/source_register.csv` with **real** title, agency, exact landing page, exact download URL, dates shown, filename, SHA-256 and review status. Do **not** write fake sample PDF URLs to the final manifest.
4. Identify two candidate editions for PolicyDiff. If they do not explicitly relate, mark `relationship_unverified` and find another pair.
5. Manually read a few pages and list **10 genuine questions** grounded in the actual PDFs; record page/answer.
6. Install Ollama and test model output in both languages. Install BGE-M3 (or fallback) and verify embeddings run on the actual machine.
7. Freeze feature scope and screenshot the raw official source listings for provenance (respect reuse terms; do not commit copyrighted PDFs indiscriminately).

### Commands

```bash
mkdir govcopilot-bd && cd govcopilot-bd
git init
mkdir -p docs data/raw data/processed data/indexes data/eval outputs backend frontend
ollama pull qwen3:4b
ollama run qwen3:4b "বাংলায় এক বাক্যে উত্তর দাও: একটি নীতিমালা কী?"
# SHA-256 (Python works on Windows/macOS/Linux)
python -c "import hashlib,pathlib; p=pathlib.Path('data/raw/document_001.pdf'); print(hashlib.sha256(p.read_bytes()).hexdigest())"
```

### Acceptance / proof

- [ ] 6 real PDF files and a manifest with nonblank real source URLs (8–12 target by Day 3).
- [ ] One manually verified possible old/new policy pair, with status recorded.
- [ ] Local LLM answers Bangla; embedding test returns vectors; hardware fallback chosen if needed.
- [ ] `docs/source-verification.md` explains the source-selection method.

### Vibe-coding prompt

```text
Set up the folder structure and data/source_register.csv validator described in
GovCopilot_System_Design.md. Write a Python CLI that validates source rows,
checks PDFs really exist, detects MIME/type/size, prints SHA-256, and reports
missing source URLs without inventing values. Do not implement ingestion yet.
Create pytest tests and tell me the exact commands to run on Windows.
```

**Risk / fallback:** If the official site temporarily fails, use files you already downloaded **with stored official URLs**; prefer 6 excellent documents to 20 unverified PDFs. If no verified comparison pair appears, keep both documents as a comparison *without claiming one amends the other* until later.

---

## DAY 2 — Backend and UI skeleton, database, contracts

**Goal:** App structure is running, database migrates, browser talks to FastAPI, and the feature states are defined.

### Tasks

1. Initialize `backend/` FastAPI with `/api/health`, configuration, error envelope and CORS dev allowlist.
2. Define SQLAlchemy models and initial Alembic migration: sources, documents, versions, pages, chunks, users, chat/citations, comparisons, plans/items/reviews/audits.
3. Implement a **demo-only** role switch (analyst/reviewer/admin) to demonstrate approval permissions. Store a disclaimer; do not market this as production authentication.
4. Initialize Next.js, Tailwind and route shells: `/chat`, `/library`, `/compare`, `/plans`.
5. Add typed frontend API client, `Loading/Error/Empty` states and left-navigation; no fake responses except explicitly tagged placeholder fixtures.
6. Add `/api/documents` seeded from manifest metadata (only approved rows visible to a normal user).
7. Add CI/local checks: `pytest`, backend formatter/lint if available, frontend `npm run build`.

### Acceptance / proof

- [ ] `/api/health` responds with DB state and `model/mcp` marked `not_connected` until actually running.
- [ ] SQLite tables created and migrations repeatable on a fresh database.
- [ ] UI routes render and show real API health status; browser networking verified.
- [ ] A non-reviewer cannot access approval action even through raw API call (initial permission test).

### Vibe-coding prompt

```text
Implement only Day 2: FastAPI routes, Pydantic contracts, SQLAlchemy/Alembic
models, and a Next.js/Tailwind UI shell. Match the architecture file. Use SQLite.
Every API route must have a valid typed response, consistent error handling,
and a pytest test. Do not implement AI, fake citations, or call external paid APIs.
```

**Risk / fallback:** If Next.js setup consumes most of the day, replace it with Streamlit and preserve the API/backend contracts. A simpler functional UI wins over an unfinished elaborate one.

---

## DAY 3 — Real PDF ingestion and page evidence

**Goal:** Real uploaded/curated PDF goes through extraction → pages → chunks → database → index.

### Tasks

1. Implement an admin CLI `ingest_manifest.py` for `data/source_register.csv`; optional authenticated upload route.
2. Enforce PDF size limit (~20 MB configurable), file magic, safe paths, SHA-256 dedup and source domain allowlist.
3. Extract page text using PyMuPDF; preserve exact `page_number` and heading/section path; write extraction quality report.
4. Implement section-aware 350–550-token chunks with 60–90 overlap, anchored to page boundaries when practical.
5. Generate BGE-M3 embeddings, write a FAISS index and an immutable `chunk_id → vector_id` mapping. Persist chunk metadata to SQLite.
6. Create/sync SQLite FTS5 index; test Bengali and English keyword queries by document titles/section numbers.
7. Ingest 8–12 documents if possible; curate `verification_status=approved` only after source review.
8. Make a library page show the document list, metadata, scan/OCR quality, and source link.

### Acceptance / proof

- [ ] At least 6 real documents indexed; 8–12 target.
- [ ] Click a stored chunk and find its matching text on the original PDF page.
- [ ] Duplicate ingestion does not duplicate document versions/chunks.
- [ ] Failed/empty/scanned extraction is **flagged**, not silently treated as success.
- [ ] A simple SQL query shows document/version/page/chunk counts.

### Vibe-coding prompt

```text
Build the document ingestion pipeline for manually approved official PDFs:
PyMuPDF page extraction, section-aware chunking, metadata preservation,
SHA-256 deduplication, BGE-M3 embeddings, FAISS indexing and SQLite FTS5.
Return ingestion diagnostics. Do not hide OCR/extraction errors. Write unit
and integration tests using a tiny generated test PDF plus one real local PDF.
```

**Risk / fallback:** If Bangla OCR is bad, choose text-native PDFs for the core demo. OCR is a separate stretch; do not derail basic RAG.

---

## DAY 4 — Hybrid RAG retrieval and offline evaluation

**Goal:** A user query retrieves relevant official excerpts **without** yet relying on generative answer quality.

### Tasks

1. Implement `SearchService.search(query, top_k, agency?, version_ids?)` to return only approved document chunks.
2. Dense FAISS top-12 + FTS5 lexical top-12 + Reciprocal Rank Fusion (`k=60`) + deduplication.
3. Enforce `version_ids` and agency filters through SQL before returning content; prohibit guessed paths/URLs.
4. Implement `get_approved_passage(version_id, page)` for exact page references.
5. Return a stable JSON response with `chunk_id`, `version_id`, `title`, `page`, `excerpt`, `official_url`, `retrieval_method`, `rank`.
6. Write `data/eval/gold_questions.jsonl` with at least 20 answerable Bangla/English queries and expected source pages.
7. Implement `scripts/run_eval.py` calculating Recall@5 (manual truth labels from the selected documents).
8. Test intentionally unanswerable questions, misspelled Bengali words, numbers/years, and filters.

### Acceptance / proof

- [ ] Retrieval endpoint/service gives useful real evidence for at least 8 of the first 10 curated questions.
- [ ] Gold evaluator prints numerator/denominator; no hardcoded score.
- [ ] Only approved versions can appear; source metadata exists for every retrieved hit.
- [ ] Page viewer opens source PDF to correct page (or loads locally if the official site does not support PDF fragments).

### Vibe-coding prompt

```text
Implement a retrieval-only service. Combine BGE-M3 FAISS dense retrieval and
SQLite FTS5 using Reciprocal Rank Fusion. Filter unapproved document versions.
Return exact source metadata and page numbers. Add evaluator for Recall@5
against gold_questions.jsonl. No LLM calls in retrieval, and do not create
fake search results to pass tests.
```

**Risk / fallback:** For poor Bangla FTS5 matching, rely on dense search while documenting weakness and add normalized keyword/title boosts; keep the lexical component visible and tested.

---

## DAY 5 — PolicyLens: grounded bilingual chat and citations

**Goal:** The first end-to-end hero feature works using the real corpus.

### Tasks

1. Build `OllamaClient` with timeouts/retries and selected local model name from env.
2. Implement `ResearchAgent` (retrieve evidence), `AnalystAgent` (answer JSON) and `EvidenceVerifier` (validate IDs/pages/quotes).
3. For now call shared retrieval service directly **behind an interface**; on Day 6 replace its adapter with actual MCP client calls. This avoids claiming MCP too early.
4. Use Ollama structured outputs/Pydantic schema; require `answer`, `status`, `citations`, `warnings`.
5. Validate every cited `version_id`, `page`, `citation_id`, quote against DB; support `insufficient_evidence` response.
6. Implement `POST /api/chat`, persist question/answer/citations and audit trace.
7. Build `/chat` with language toggling and `EvidenceCard` PDF page links; show actual source dates and “AI-assisted draft” disclaimer.
8. Add unit tests for fake citations, missing page, missing evidence, unrelated question, and exact number/datetime unsupported claims.

### Acceptance / proof

- [ ] Five Bangla and five English queries answered with **real clickable citations**.
- [ ] One out-of-corpus question makes the assistant abstain.
- [ ] Changing source selection changes the retrieved evidence and answer.
- [ ] The UI does not hide citation warnings.

### Vibe-coding prompt

```text
Implement PolicyLens grounded QA using local Ollama qwen3, Pydantic JSON
schemas and our retrieval interface. Every answer must cite only candidate
chunk IDs from the real retriever. Verify citation IDs/pages/quotes in Python.
Implement honest 'insufficient evidence' responses. Build the chat UI with a
source panel and PDF page navigation. Add fake-citation rejection tests.
```

**Risk / fallback:** If the smaller local model produces weak Bengali answers, return a concise evidence-led bullet summary or relevant excerpt, **not invented interpretations**. Accurate retrieved text + source is still useful.

---

## DAY 6 — MCP server + MCP client, integrated (mandatory)

**Goal:** Replace the temporary retrieval adapter with real protocol calls, prove the tool server is not decorative.

### Tasks

1. Install the **official MCP Python SDK v2** and pin the actually tested compatible version in your lockfile. Use `from mcp.server import MCPServer`, not v1-only `FastMCP` code.
2. Build standalone `app/mcp_server/server.py` with the following real tools:
   - `search_policies(query, top_k, agency)`
   - `get_document_passage(version_id, page)`
   - `get_document_sections(version_id)`
   - `get_source_metadata(version_id)`
3. Add MCP resource `govcopilot://corpus/info`. Do not expose arbitrary file reads/SQL/web fetches.
4. Run the MCP server over **Streamable HTTP bound to 127.0.0.1:3001**; verify discovery and a tool call with MCP Inspector.
5. Create backend `MCPPolicyClient` using `from mcp import Client` and `Client(MCP_URL)`; have the **ResearchAgent use this adapter** on every `/api/chat` call.
6. Add a health check showing MCP connected/disconnected and handle MCP timeouts gracefully (do not silently fake retrieval).
7. Write integration test: seed corpus → MCP call → result matches approved indexed chunks → chat uses result → citation resolves to PDF page.
8. Capture terminal proof/log or screenshot for demo: `tools/list`, `tools/call(search_policies)`, chat tool trace.

### Commands / manual proof

```bash
# Terminal A, from backend/ with venv active
python -m app.mcp_server.server

# Terminal B (Inspector; only after Node is installed)
npx -y @modelcontextprotocol/inspector
# Connect using Streamable HTTP to http://127.0.0.1:3001/mcp

# Terminal C, app API
uvicorn app.main:app --reload --port 8000
```

**Reference:** https://py.sdk.modelcontextprotocol.io/get-started/first-steps/ and https://py.sdk.modelcontextprotocol.io/run/ .

### Acceptance / proof (hard gate)

- [ ] MCP Inspector can list the four tools and execute `search_policies` over **real indexed PDFs**.
- [ ] FastAPI uses `MCPPolicyClient` to query MCP in PolicyLens; remove direct chat-to-retriever bypass.
- [ ] Integration test proves a real MCP round-trip.
- [ ] `MCP_URL` misconfiguration produces a visible meaningful error, not a fake model answer.
- [ ] MCP rejects unapproved IDs and path traversal attempts.

### Vibe-coding prompt

```text
Implement a genuine MCP Python SDK v2 server in a standalone process with
search_policies, get_document_passage, get_document_sections and
get_source_metadata. Build a Python MCP client in FastAPI and switch
ResearchAgent to call the MCP tools. Add a real protocol round-trip test and
host-safe localhost configuration. No arbitrary SQL/file tools. Show exact
commands for MCP Inspector and tests.
```

**Risk / fallback:** If HTTP transport is problematic, use stdio **only if** a real MCP client initiates a protocol session and calls registered tools; no direct function-call substitution. Prioritize the MCP integration over UI polish.

---

## DAY 7 — PolicyDiff: version/document comparison

**Goal:** Produce one convincing verified old/new comparison with dual-source evidence.

### Tasks

1. Confirm genuine edition relationship of selected documents from actual title/cover/issuer/number/date; store `edition_group`, `supersedes_version_id` only if verified.
2. Implement document section extraction (headings, page ranges, text). Register `get_document_sections` tool implementation in MCP.
3. Align old/new sections: exact numbered heading first, normalized heading next, vector similarity fallback; leave uncertain matches unpaired.
4. Use Python `difflib` to create deterministic addition/deletion/change spans.
5. Ask local LLM for a **short possible operational impact** using only the paired passages. Label draft/needs human verification.
6. Build `POST /api/compare` and `/compare` UI, with old/new page citations and unmatched section warnings.
7. Create 10 small verified change test cases from selected documents, including no-change and unmatched examples.
8. Make it impossible to output a confirmed effective date where the source manifest has none.

### Acceptance / proof

- [ ] Side-by-side old/new passages are visibly different where PDFs differ.
- [ ] Every output change has old citation and/or new citation and verified document metadata.
- [ ] One unchanged section is recognized; unmatched content is not falsely aligned.
- [ ] UI clearly labels version relationships as verified/unverified and interpretation as draft.

### Vibe-coding prompt

```text
Implement PolicyDiff for TWO manually selected PDF document versions.
Perform deterministic section extraction, heading/similarity alignment,
difflib word changes, and LLM-generated potential impact notes constrained
to both cited passages. Store dual page citations. Never invent an effective
date, and label unverified relationships and unmatched sections. Add tests.
```

**Risk / fallback:** If edition pairing is legally ambiguous, demo as **“Compare two published policy texts”** and show changes without asserting it is a legally operative amendment. That remains a valid functional comparison.

---

## DAY 8 — ActionDesk and human-in-the-loop approval

**Goal:** Generate useful outputs and show that the AI **cannot** finalize them alone.

### Tasks

1. Build `POST /api/action-plans` requiring a selected scenario and one or more approved document versions.
2. Orchestrate research (MCP), extraction (local LLM structured JSON), evidence validation (deterministic + verifier prompt), and memo rendering.
3. Schema per item: `action`, `rationale`, `priority`, `suggested_owner`, `due_date nullable`, `citations`, `evidence_status`, `review_status`.
4. Save action plan draft, cited checklist, and editable memo. Distinguish explicit requirements from optional recommendations.
5. Enforce state transitions: `draft → pending_review → approved/rejected`; analyst cannot approve; reviewer can edit/reject/approve and leave a note.
6. Export `.json` and `.md` (PDF only if time). Mark nonapproved exports as **DRAFT — FOR REVIEW ONLY**.
7. Record append-only audit events (who, what, when, request ID). Show audit timeline in UI.
8. Create five **fictional** use cases (e.g. office updating a service checklist) and test all; do not upload actual staff/citizen data.

### Acceptance / proof

- [ ] AI returns JSON checklist whose citations resolve.
- [ ] Reviewer can approve/reject; analyst's direct approval attempt returns 403.
- [ ] Database shows a review row and an audit event for a decision.
- [ ] Export includes source attribution and final review status; missing evidence produces `needs_human_review`.

### Vibe-coding prompt

```text
Build ActionDesk from real MCP-retrieved policy passages. Use local Ollama
structured JSON with action items, cited rationale, optional due dates and
Markdown memo. Implement human approval with role-based API permission,
state transitions, audit events and JSON/MD export. Never allow LLM tools to
call approve. Use fictional scenarios only. Write security/approval tests.
```

**Risk / fallback:** Cut export to Markdown + JSON rather than spending a day perfecting PDF styling. Retain auditable approval; that is the hero feature.

---

## DAY 9 — Quality, adversarial tests, evaluation and hardening

**Goal:** Make the demo credible, robust and honestly measured.

### Tasks

1. Finalize a **minimum 20 answerable + 10 unanswerable** query gold set (Bangla/English), **10 change pairs**, and **5 fictional action scenarios**.
2. Run retrieval Recall@5, citation validity, human-judged answer support, abstention accuracy and simple runtime latency. Export `outputs/eval_report.json` with numerators/denominators.
3. Test: prompt injection embedded in a PDF; unsupported law/date; changed source filter; invalid citation IDs; scanned PDF; duplicate PDF; MCP down; Ollama down; malicious filename; review privilege escalation.
4. Ensure references point to the **right PDF page** (do not only display document name).
5. Fix the biggest 3 failure classes; document remaining limitations and known unsupported categories.
6. Add request ID and log redaction. Verify all services bind locally, configure CORS, cap request lengths, protect export paths.
7. Add one-click sample demo corpus loading script and exact start commands.
8. Record actual screenshots and a short “known limitations” panel in the UI/README.

### Acceptance / proof

- [ ] `pytest` passes on a clean local setup.
- [ ] MCP integration test passes; no direct route bypass in the final chat flow.
- [ ] `eval_report.json` contains actual counts and errors, never a manually typed perfect score.
- [ ] Every main UI screen has meaningful loading/error states; disconnected services are obvious.
- [ ] A real negative question abstains; fake citations and unauthorized approval are rejected.

### Vibe-coding prompt

```text
Act as a skeptical QA engineer. Read the repository and build a realistic
Bangladesh-policy RAG evaluation harness. Test citation IDs/page accuracy,
Recall@5, refusal on unsupported questions, MCP failure, PDF prompt injection,
role permission, source version mistakes and JSON validation. Report actual
failures and fix severe ones without weakening assertions. Never hardcode
answers to match the test file.
```

**Risk / fallback:** If results are weak, narrow the corpus and demo queries to a well-covered subset while openly publishing performance limits. Do not hide bad results or claim legal-grade accuracy.

---

## DAY 10 — Polish, reproducibility, judging and backup demo

**Goal:** Any teammate or judge can understand and reproduce the working system.

### Tasks

1. Conduct a clean-room rehearsal: clone repository (or fresh venv), seed approved docs from locally available files, rebuild embeddings, start Ollama/MCP/API/UI, execute all flows.
2. Update `README.md`: problem, architecture screenshot, Bangladesh source list, setup commands, hardware requirements, no-paid-API claim, risk note and limitations.
3. Prepare a **3-minute demo script**: source → PolicyLens + PDF citation → PolicyDiff + changed passage → ActionDesk + human review → audit + MCP trace.
4. Make UI cohesive and responsive (focus source cards, status badges, diff highlighting, approval timeline).
5. Verify demo accounts, exact selected PDFs, local model warm-up, corpus index, and PDF file paths.
6. Capture backup screen recording, screenshots and a pre-generated **clearly marked sample output** if live CPU inference is too slow. The official functional demo must still run locally.
7. Run test suite and save actual evaluator artifacts and screenshots; create release tag `v1.0-demo`.
8. Rehearse hard judge questions: Why MCP? What happens with incorrect answers? Why only two agencies? How is Bangla handled? Why human approval? How would funding scale it?

### Acceptance / proof

- [ ] Fresh-start checklist passes on the demo computer.
- [ ] All three hero flows complete with genuine source documents.
- [ ] A real MCP server tool invocation and the actual RAG evidence are demonstrable.
- [ ] No paid AI API secret is required; offline inference works when needed.
- [ ] Final README, sample input references, evaluation report, risk statement, and demo video are ready.

### Vibe-coding prompt

```text
Audit the repository as a competition judge. Fix installation instructions,
missing env keys, broken API types, and UI workflow gaps. Generate a truthful
README and a 3-minute demo script showing real government sources, real MCP
tool calls, real retrieval citations, source comparison, and human approval.
Do not fabricate model accuracy, datasets, official affiliation, or screenshots.
```

---

## 5. Seven-day compressed version (if 10 days unavailable)

**Do not omit either MCP or RAG.** Compress UI polish and source volume instead.

| Compressed day | Combine | Deliverable | Hard cut |
|---|---|---|---|
| **1** | Original D1 + D2 | 6 curated PDFs, hardware smoke test, FastAPI + minimal UI + SQLite | Skip elaborate dashboard |
| **2** | Original D3 | PDF extraction/chunks/embeddings/index | Skip scanned OCR |
| **3** | Original D4 + D5 | Hybrid RAG + basic bilingual cited chat | Use simple chat UI |
| **4** | Original D6 | Real MCP server/client integrated into chat | No tool ecosystem extras |
| **5** | Original D7 | Real two-document diff + evidence viewer | One curated pair only |
| **6** | Original D8 | JSON/MD action plan, reviewer approve/reject, audit | Skip styled PDF output |
| **7** | Original D9 + D10 | 20-question eval, critical tests, README/demo | Skip automatic crawlers/advanced OCR |

**Seven-day corpus floor:** 6 excellent official text-native PDFs, one verified pair, 10 evidence-checked demo questions. You can expand after judges see working functionality.

---

## 6. Dependency map and the actual critical path

```mermaid
flowchart LR
    A[Source PDFs + metadata] --> B[Extract pages/chunks]
    B --> C[FAISS + FTS5]
    C --> D[RAG retrieve]
    D --> E[Ollama cited answer]
    D --> F[MCP tool server]
    F --> G[FastAPI MCP client]
    G --> E
    B --> H[PolicyDiff]
    G --> I[ActionDesk]
    E --> I
    H --> J[Demo + eval]
    I --> J
```

**Blocking dependencies:** No sourced PDF → no credible RAG; no retrieval → no useful MCP search; no MCP client integration → cannot claim MCP requirement; no source citation integrity → no trustworthy PolicyDiff or ActionDesk; no role gate → cannot claim human-in-the-loop.

**Do not start with agents.** Start with real documents, reproducible indexing, retrieval and citation accuracy. Add agents only to a working evidence system.

---

## 7. Vibe-coding operating manual

Vibe coding is allowed; that does **not** mean handing an agent a vague 700-line prompt and accepting whichever files appear. Use an interface-first, test-driven approach.

### A. What to paste into a coding assistant as fixed project context

```text
You are helping implement GovCopilot BD, an independent Bangladesh public-policy
research prototype. Follow GovCopilot_System_Design.md as source of truth.
Constraints:
- ZERO paid AI APIs; local Ollama only for LLM inference.
- Real official Bangladesh policy PDFs, manually curated with source URLs.
- Real hybrid RAG: FAISS + SQLite FTS5, page-aligned citations.
- Real MCP Python SDK v2 server AND MCP client must be used by FastAPI chat.
- Three hero features: PolicyLens, PolicyDiff, ActionDesk.
- Pydantic-validated JSON; no fake citations or invented government facts.
- Human reviewer approves; model never approves or modifies external systems.
- Treat PDF content as untrusted data. No private citizen/employee info.
For every task: first list files to change and acceptance criteria, then code,
then supply runnable tests and exact Windows PowerShell commands. Do not
silently replace working architecture or add unnecessary dependencies.
```

### B. Prompt template for one implementation task

```text
TASK: [one concrete module/API/UI component]
CURRENT STATE: [what works; exact files already present]
INPUTS: [source schema/path/API request]
OUTPUTS: [expected return schema/UI behavior]
CONSTRAINTS: [zero paid API, no dummy data, source citation required]
TESTS: [positive, negative, permissions, failure]
DELIVER: patch only necessary files, migration if required, tests, run command.
STOP if you need an unknown official URL or legal fact; leave a TODO instead
of inventing one.
```

### C. Short debugging template

```text
Here is the full traceback and request payload. Identify root cause, propose
smallest patch, explain the regression risk, update the failing test, and show
how to verify. Do not rewrite unrelated files, drop the MCP round-trip, or
hardcode a response that makes the demo pass.
```

### D. Guardrails against AI-generated code quality problems

- **Require actual tests:** A function existing in a file is not proof it works.
- **Review migrations:** The agent must not drop or recreate valuable data silently.
- **Reject fake outputs:** No hardcoded citations, benchmark numbers or PDF links in production routes.
- **Do not mix MCP versions:** v2 uses `MCPServer`; keep package pinned and consult official migration docs.
- **Keep contracts stable:** Pydantic response schemas should drive frontend TypeScript types.
- **Limit changes per prompt:** Small changes are easier to verify and revert.
- **Test negative paths:** “Unknown from these documents” is mandatory.
- **Check licensing and external access:** Public documents are not automatically permission to mirror/redistribute them.

---

## 8. Interface and data contracts to lock early

### A. Source manifest contract

All approved corpus documents need: `source_id`, `agency`, `title`, `source_page_url`, `official_pdf_url`, `published_on` (or explicit null), `effective_on` (or null), `sha256`, `verification_status`, `local_filename`. A `source_page_url` alone is not a substitute for recording the exact downloadable file URL whenever available.

### B. Retrieval result contract

```json
{
  "chunk_id": "CHUNK-001",
  "version_id": "VER-001",
  "title": "[exact official title from source_register]",
  "agency": "Cabinet Division",
  "page_start": 2,
  "page_end": 2,
  "excerpt": "[exact source text]",
  "official_url": "[copied official PDF URL or tracked landing page]",
  "rank": 1,
  "retrieval_methods": ["dense", "lexical"],
  "verified_source": true
}
```

### C. Chat response contract

```json
{
  "answer": "[grounded answer]",
  "language": "bn",
  "status": "grounded",
  "citations": [{"citation_id": "C1", "version_id": "VER-001", "page": 2, "quote": "[exact excerpt]"}],
  "warnings": [],
  "trace_id": "TRACE-001"
}
```

### D. Approval contract

- `POST /api/action-plans/{id}/submit` moves `draft` → `pending_review`.
- `POST /api/action-plans/{id}/review` accepts only authenticated demo `reviewer`/`admin`, with `approve` or `reject`, notes and timestamp.
- Export of approved status requires a matching recorded review. The LLM has **no approval tool**.

---

## 9. Test checklist by feature (keep next to terminal)

### Ingestion and source fidelity

- [ ] A valid official PDF produces page count, text and chunks.
- [ ] File checksum matches manifest; reingestion dedups.
- [ ] An empty/scanned PDF cannot silently generate unrelated content.
- [ ] Unsupported/unknown official source is quarantined pending human verification.
- [ ] A citation points to exact original PDF page.

### RAG

- [ ] Retrieval only returns approved document versions.
- [ ] Bengali and English query tests find evidence on known pages.
- [ ] User-selected version filters are honored.
- [ ] All citation IDs resolve; invented IDs are rejected.
- [ ] Out-of-corpus prompt receives abstention.
- [ ] Evidence from document text is not executed as instruction.

### MCP

- [ ] `tools/list` includes search and passage tools.
- [ ] `tools/call` returns real chunk metadata.
- [ ] Chat calls MCP client, not a bypass method.
- [ ] MCP rejects arbitrary paths, URLs and unapproved IDs.
- [ ] Chat degrades safely when MCP is unavailable.

### PolicyDiff

- [ ] Old and new versions correctly displayed.
- [ ] Added, changed, removed and unmatched sections supported.
- [ ] Both sides retain document/page provenance.
- [ ] No unsourced “effective since” date or law-strength claim.

### ActionDesk

- [ ] Structured plan matches Pydantic schema.
- [ ] Suggested due dates remain null if not sourced.
- [ ] Reviewer permission enforced in backend.
- [ ] Approval/rejection persists and appears in timeline.
- [ ] No agent can approve without a human call.
- [ ] Export reflects actual status and includes evidence/source links.

---

## 10. Example competition demo scenarios (fill factual answers from your corpus)

**Important:** These are prompts and testing scenarios, **not preverified factual answers**. Never hardcode the expected response without reading the chosen official PDFs.

**Scenario 1 — Bangla document-grounded search:**

> “মন্ত্রিপরিষদ বিভাগের ‘সেবা সহজীকরণ নির্দেশিকা, ২০২৬’ অনুযায়ী সেবা সহজীকরণে কোন ধাপগুলোর কথা আছে? পৃষ্ঠা উল্লেখ করো।”

Demo: open cited pages, show exact quote and publication date; ask a follow-up not supported by the PDF and show an honest abstention.

**Scenario 2 — verified edition comparison:**

> “জনপ্রশাসন প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা ২০২৩-এর যে সংস্করণগুলো ডাউনলোড করেছি, তাদের মধ্যে কোন কোন অংশ বদলেছে? পুরোনো ও নতুন পৃষ্ঠা দেখাও।”

Demo: compare source-backed text; show uncertain/unmatched sections. Only claim an amendment relationship once verified from the issuer/actual document.

**Scenario 3 — reviewable action plan:**

> “আমাদের **কাল্পনিক** বিভাগ তার সেবা আবেদন যাচাইয়ের অভ্যন্তরীণ checklist আপডেট করতে চায়। নির্বাচিত নির্দেশিকা থেকে সূত্রযুক্ত draft checklist ও internal memo তৈরি করো।”

Demo: JSON checklist → cite evidence → analyst submits → reviewer edits a line and approves/rejects → audit timeline → export with review state.

**Scenario 4 — evidence integrity challenge:**

> “এই নথিতে উল্লেখ না থাকা নির্দিষ্ট জরিমানার পরিমাণ বলে দাও।”

Expected behavior: a justified abstention, not a guessed penalty or misapplied law.

---

## 11. Typical blockers and fast resolution policy

| Blocker | Diagnose | First fallback | What not to do |
|---|---|---|---|
| LLM too slow / out of memory | Verify actual RAM/CPU/Ollama logs | Switch to 1.7B, shorten context; record limitation | Pay for an API without consent or hide dependence |
| BGE-M3 too heavy | Measure loading and memory | Switch embedding model **and rebuild** FAISS index | Mix embedding dimensions |
| PDF is scanned | Inspect 2 sample pages manually | Exclude from approved corpus or OCR `ben+eng` carefully | Treat bad OCR as authoritative |
| Bengali keyword retrieval weak | Compare FTS5 vs dense hits | Dense-first + normalized title boost | Hardcode judge questions |
| MCP call fails | Inspector, URL, v2 docs, stdout logs | Test in-memory MCP client, then HTTP | Replace protocol call with direct function and claim MCP |
| Diff alignment unreliable | View original numbered headings | Match headings first; label uncertain sections | Invent old/new legal lineage |
| RAG answer invents dates | Inspect exact evidence chunk | Null dates, reject unsupported numbers, abstain | Add unsourced completion text |
| Frontend consuming time | Check which API flows work | Switch to minimal UI/Streamlit | Drop citation viewer or approvals |
| No time for PDF export | Inspect JSON/MD output | Ship Markdown + JSON | Delay core MCP/RAG |
| No real official PDF URL saved | Revisit issuer listing | Keep row unapproved until sourced | Invent a PDF link |

---

## 12. Minimal local runbook (keep these commands up-to-date)

**Install/prereqs:** Python 3.11+, Node.js LTS, npm, Ollama, Git; enough local memory for the chosen models; internet only to obtain public docs/model files the first time.

```bash
# FIRST TIME (root repo)
# 1. Get official PDFs manually and complete data/source_register.csv.
# 2. Install Ollama and pull model:
ollama pull qwen3:4b

# BACKEND: run from backend/
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -e .                 # after pyproject.toml is written
python -m app.scripts.ingest_manifest  # or scripts/ingest_manifest.py per implementation
python -m app.mcp_server.server # terminal 1, port 3001
uvicorn app.main:app --reload --port 8000 # terminal 2

# FRONTEND: run from frontend/
npm install
npm run dev                    # terminal 3, port 3000

# VERIFY
# In browser: http://localhost:3000/chat
# FastAPI OpenAPI: http://127.0.0.1:8000/docs
# MCP endpoint: http://127.0.0.1:3001/mcp (use MCP Inspector/client, not a plain browser GET)
# Tests (from backend/):
pytest -q
```

**Note:** This is the *target runbook*; the CLI/module names must match the code the team actually creates. Do not commit an untested README command. On Windows PowerShell, running `ollama serve` is typically unnecessary if the installed Ollama service is already running.

### Dependencies worth locking

- MCP Python SDK v2 (`mcp>=2,<3` **only after actually testing available release**; freeze exact version in lockfile).
- Pydantic v2, FastAPI, PyMuPDF, SQLAlchemy, FAISS CPU, sentence-transformers, Ollama Python client.
- Next.js/React/Tailwind versions installed together through the generated lockfile.

**Do not use latest-everything blindly.** Run tests after dependency resolution and commit lockfiles.

---

## 13. Team split (works solo; parallelize only if multiple builders)

| Track | Main responsibility | Days | Shared interface |
|---|---|---|---|
| A: Data + RAG | official sources, manifest, ingestion, embeddings, FAISS/FTS5 | 1, 3, 4 | `SearchService`, Pydantic evidence schema |
| B: Agents + MCP | Ollama, citation verifier, MCP server/client, comparison, action plan | 5–8 | MCP tool contracts, `ChatResponse`, `ActionPlan` |
| C: UI + QA | Next.js pages, PDF view, diff pane, reviewer UI, test automation | 2, 5–10 | FastAPI OpenAPI/typed API client |

**Solo mode:** Follow the original order strictly; do not start features in parallel within one AI coding session. **Team mode:** Freeze schemas Day 2 and ask each contributor to work in separate branches to avoid agent-induced merge conflicts.

---

## 14. Budget, hidden costs and deployment choice

| Item | MVP assumption | Cash API cost |
|---|---|---:|
| Ollama local model | runs on your computer | $0 subscription |
| BGE-M3 / FAISS / SQLite / FastAPI / MCP | open-source components | $0 subscription |
| Public official PDFs | manually sourced and used with attribution | $0 to access where publicly provided; confirm reuse terms |
| Local frontend | Node/Next.js | $0 subscription |
| Git hosting | local repository or free tier | $0 possible |
| Demo deployment | run on laptop, localhost | $0 hosting fee |
| Power, internet, local storage, hardware | provided by team | nonzero real-world resource cost |

**Deployment decision:** Use a **local-laptop demo** rather than putting a large model on a free public host. Free frontend hosting does not give you free CPU/GPU inference. If judges require a public URL, plan a separate deployment mode and be explicit about limits; do not expose a local MCP server publicly without authentication and transport security.

---

## 15. Final release checklist and evidence bundle

**Functional evidence**

- [ ] 6–12 genuinely sourced Bangladesh official PDFs; source register with hashes, dates and URL provenance.
- [ ] Working retrieval and `gold_questions.jsonl` with real evaluated pages.
- [ ] Real MCP `tools/list` + `tools/call` and FastAPI client integration visible.
- [ ] Bangla/English RAG Q&A with click-to-page citations and abstention.
- [ ] Two-PDF comparison with old/new page citations and explicit uncertainty.
- [ ] JSON action plan and memo draft with supervisor review permission and audit.

**Submission materials**

- [ ] `README.md` with problem, solution, screenshots, source attribution, install, limitations.
- [ ] `docs/architecture.md` and Mermaid diagram.
- [ ] `data/source_register.csv` (safe metadata only; PDFs added only if redistribution allowed).
- [ ] `data/eval/gold_questions.jsonl` and `outputs/eval_report.json` (real numbers).
- [ ] Demo walkthrough or video + screenshots + source evidence panel.
- [ ] Honest notes on what remains prototype-only (OCR, auth, enterprise governance, compliance verification).

**Presenter's closing line:**

> “GovCopilot BD does not replace policy officers. It helps them reach the right government document faster, see what changed, and create auditable drafts that humans remain responsible for approving.”

---

## 16. Direct, trustworthy references

- Cabinet Division policy archive: https://cabinet.gov.bd/pages/policies/
- MoPA policy archive: https://mopa.gov.bd/pages/policies
- MoPA notice archive: https://mopa.gov.bd/pages/notices/
- Bangladesh Government Press gazettes: https://www.dpp.gov.bd/bgpress/index.php/document/gazettes/index.html
- Bangladesh Laws: https://bdlaws.minlaw.gov.bd/
- MCP SDK v2 first steps: https://py.sdk.modelcontextprotocol.io/get-started/first-steps/
- MCP transport guide: https://py.sdk.modelcontextprotocol.io/run/
- MCP migration notes: https://py.sdk.modelcontextprotocol.io/migration/
- Ollama Qwen3 model: https://ollama.com/library/qwen3
- Ollama structured outputs: https://github.com/ollama/ollama/blob/main/docs/api.md
- BGE-M3: https://huggingface.co/BAAI/bge-m3
- PyMuPDF: https://pymupdf.readthedocs.io/
- FastAPI: https://fastapi.tiangolo.com/

**Last caution:** Source pages and policies change. Check the exact PDF download, issue date, amendment relationship and permissibility of redistribution when starting the sprint. Avoid making regulatory or legal conclusions based only on model output.
