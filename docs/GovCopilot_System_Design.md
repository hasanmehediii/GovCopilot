# GovCopilot (Codename: **Dhara / ধারা**) — System Design

> Target design, not a completed-feature list. Current implementation decisions are
> in [the implementation guide](guideline/README.md); actual progress is in [status](status/README.md).

> Decision support and workflow automation for Bangladeshi public servants.
> **Document RAG + agentic workflows + MCP tools, fully auditable, 100% free and open source.**

| Item | Value |
|---|---|
| Target users | Government officers (designated RTI officers, legal cells, upazila/district offices, municipal staff) |
| Core promise | Faster, **auditable** service delivery: every answer cites its legal source, every action is logged |
| Languages | Bangla (primary), English |
| Cost constraint | Zero paid services. Local LLM via Ollama, self-hosted Postgres, Docker Compose |
| Build window | 7-10 days (see `GovCopilot_Execution_Plan.md`) |

---

## 1. Problem and Vision

Public servants deal with long, scattered legal texts (Acts, Rules, Gazettes, circulars), repetitive citizen requests (RTI applications, certificate and permit queries) and strict accountability. Today:

1. Finding the right section of an Act takes time and depends on individual memory.
2. Bureaucratic Bangla/legal English is hard for citizens to understand.
3. Public record releases risk leaking PII (NID, phone, address).
4. There is no trail of *why* a decision was made.

**GovCopilot** is an assistant that retrieves the exact legal text, drafts the response, protects personal data, and records every step in a tamper-evident audit log. The officer always makes the final decision. The system supports, it does not decide.

### Design principles

1. **Cite or stay silent.** No answer without a retrievable source section. If retrieval confidence is low, say "not found".
2. **Human in the loop.** Every drafted output needs officer approval before it is marked final.
3. **Auditable by default.** Every query, retrieval, tool call, model output and approval is logged with a hash chain.
4. **Privacy first.** PII is redacted before any output leaves the vault. Models run locally, so no data leaves the machine.
5. **Free and open source only.** Every component can be pulled from GitHub, PyPI, npm or Ollama.
6. **Production-grade shape, demo-grade scope.** Real architecture (services, migrations, RBAC, tests), but a narrow feature set.

---

## 2. Hero Features (the three things judges will remember)

### Hero 1 — Cited Legal Compliance Check ("Ask the Law")

*Officer asks:* "Can a private party build a 4-storey building near a river bank without approval?"
*System:* retrieves relevant sections, shows exact clauses side-by-side with Bangla explanation, gives a **compliance verdict card** (Likely compliant / Needs approval / Not found), and lists the related Acts.

- Hybrid retrieval (vector + keyword) over Act → Chapter → Section structure
- Answer must contain `[Act, Section]` citations that link to the original text
- "Confidence" and "Conflict warning" if two retrieved provisions disagree
- This is the base for the "RAG-based legal compliance" prompt from the brief

### Hero 2 — RTI Request Workflow with PII Vault (agentic)

A LangGraph agent processes a Right to Information (তথ্য অধিকার আইন, ২০০৯) request end to end:

```
Receive request → Classify (what info, which office) → Legal check (is it exempt under the Act?)
→ Locate documents → PII redaction (vault) → Draft response letter (Bangla) → Officer approval
→ Deadline tracker + audit trail
```

- Auto-detects PII in Bangla and English: NID (10/13/17 digits), mobile numbers, emails, bank/account numbers, addresses, names (NER)
- Side-by-side original vs redacted preview, officer can accept or reject each redaction
- Deadline engine (statutory time limits) with overdue alerts
- Combines the "secure vault" and "auditable workflow" prompts

### Hero 3 — Plain-Language Multilingual Summarizer ("সহজ ভাষা")

Upload or select a circular, gazette or Act section. Get:

- 3-line summary in simple Bangla
- "What does this mean for a citizen?" checklist (who is eligible, documents needed, deadlines)
- English version, and optional audio-friendly text
- Citation highlights mapped back to the original sentences

> Optional hero 4 (only if time remains): **Amendment Impact Finder**: given a proposed change, list existing sections that could conflict. Reuses the same retrieval engine.

---

## 3. High-Level Architecture

```mermaid
flowchart LR
    subgraph Client
        W[Next.js Web App<br/>Bangla/English UI]
    end

    subgraph Backend
        API[FastAPI Gateway<br/>Auth, RBAC, REST/SSE]
        AG[LangGraph Agent Service<br/>RTI workflow, Compliance agent]
        MCP[MCP Server<br/>law / pii / rti / audit tools]
        RAG[RAG Engine<br/>hybrid search + rerank + cite]
        PII[PII Vault<br/>Presidio + BD recognizers]
        AUD[Audit Service<br/>hash-chained log]
    end

    subgraph Models
        OLL[Ollama<br/>Qwen2.5 / Llama3.1 / Gemma]
        EMB[bge-m3 Embeddings]
        RR[bge-reranker-v2-m3]
    end

    subgraph Data
        PG[(PostgreSQL + pgvector)]
        FS[(MinIO / local files<br/>raw PDFs, redacted docs)]
        RD[(Redis<br/>cache, queues)]
    end

    subgraph Ingestion
        CR[Crawler/Scraper]
        OCR[OCR + Bijoy→Unicode]
        CH[Legal-aware Chunker]
    end

    W --> API
    API --> AG
    AG <-->|MCP client| MCP
    MCP --> RAG
    MCP --> PII
    MCP --> AUD
    RAG --> PG
    RAG --> EMB
    RAG --> RR
    AG --> OLL
    PII --> PG
    AUD --> PG
    API --> RD
    CR --> OCR --> CH --> PG
    CR --> FS
```

**Key idea:** the agent never touches the database or files directly. It only calls **MCP tools**. This gives a clean permission boundary, a single audit choke point, and a reusable tool layer that any MCP-compatible client (Claude Desktop, Cursor, your own UI) can also use.

---

## 4. Tech Stack (all free / open source)

| Layer | Choice | Why |
|---|---|---|
| Frontend | **Next.js 14+ (App Router), TypeScript, Tailwind, shadcn/ui** | Fast to build, good Bangla font support (Noto Sans Bengali) |
| API | **FastAPI** (Python 3.11+), Pydantic v2, SQLAlchemy 2 + Alembic | Async, typed, auto OpenAPI |
| Agent orchestration | **LangGraph** | Stateful, resumable, human-in-the-loop interrupts |
| RAG | Custom pipeline on **LlamaIndex/LangChain utilities** (optional) | Keep control over legal chunking and citations |
| MCP | Official **`mcp` Python SDK (FastMCP)** + `langchain-mcp-adapters` | Standard tool protocol |
| LLM (local) | **Ollama**: `qwen2.5:7b-instruct` (default), `llama3.1:8b`, `gemma3` | Good multilingual ability, runs quantized on a laptop |
| Embeddings | **BAAI/bge-m3** (via Ollama or sentence-transformers) | Strong multilingual, includes Bangla, 1024-dim |
| Reranker | **BAAI/bge-reranker-v2-m3** (sentence-transformers CrossEncoder) | Large precision gain for legal text |
| Vector + keyword DB | **PostgreSQL 16 + pgvector + tsvector** | One DB for everything, simple ops |
| Cache / queue | **Redis** + **Celery** or **ARQ** (or FastAPI BackgroundTasks for MVP) | Ingestion jobs |
| File store | **MinIO** (S3-compatible) or local volume | Raw and redacted docs |
| OCR | **Tesseract** (`ben+eng`), **PyMuPDF**, optional **EasyOCR** | Scanned Gazettes |
| Legacy font fix | Bijoy/SutonnyMJ → Unicode converter (open-source Python port) | Many govt PDFs are not Unicode |
| PII | **Microsoft Presidio** + custom Bangladeshi recognizers + regex + optional **BanglaBERT NER** | Rule + ML hybrid |
| Auth | **FastAPI + JWT**, RBAC in DB (or **Keycloak** if time) | Roles: officer, reviewer, admin |
| Observability | **structlog**, **Prometheus + Grafana** (optional), **Langfuse** (self-hosted, optional) | Traces for RAG quality |
| Eval | **Ragas** or custom pytest suite with golden Q&A | Show measurable accuracy |
| Packaging | **Docker Compose** | One-command demo |
| CI | **GitHub Actions** | Lint, tests |

> **Hardware note:** 7B-8B models at Q4 need ~6-8 GB RAM/VRAM. If the laptop is weak, use `qwen2.5:3b` or `gemma3:4b` for the demo and keep the 7B for the final recording. Optional free-tier cloud (Colab/Kaggle) can host Ollama through a tunnel, but keep the default path fully local so it respects the "open source, self-hosted" rule.

---

## 5. Repository / Folder Architecture

```
govcopilot/
├── README.md
├── docker-compose.yml
├── .env.example
├── Makefile
├── docs/
│   ├── architecture.md
│   ├── api.md
│   ├── pii-policy.md
│   ├── eval-report.md
│   └── demo-script.md
│
├── apps/
│   ├── web/                         # Next.js frontend
│   │   ├── app/
│   │   │   ├── (auth)/login/
│   │   │   ├── dashboard/
│   │   │   ├── ask/                 # Hero 1: legal Q&A + compliance card
│   │   │   ├── rti/                 # Hero 2: RTI inbox, detail, approval
│   │   │   ├── simplify/            # Hero 3: plain-language summarizer
│   │   │   ├── audit/               # audit log explorer
│   │   │   └── admin/
│   │   ├── components/              # CitationCard, RedactionViewer, Timeline...
│   │   ├── lib/                     # api client, i18n (bn/en)
│   │   └── public/fonts/            # Noto Sans Bengali
│   │
│   └── api/                         # FastAPI service
│       ├── app/
│       │   ├── main.py
│       │   ├── core/                # config, security, logging, deps
│       │   ├── models/              # SQLAlchemy models
│       │   ├── schemas/             # Pydantic schemas
│       │   ├── routers/             # auth, ask, rti, simplify, audit, admin
│       │   ├── services/            # business logic
│       │   └── agents/              # LangGraph graphs
│       │       ├── compliance_graph.py
│       │       ├── rti_graph.py
│       │       └── simplify_graph.py
│       ├── alembic/                 # migrations
│       └── tests/
│
├── services/
│   ├── mcp_server/                  # MCP server (FastMCP)
│   │   ├── server.py
│   │   ├── tools/
│   │   │   ├── law_tools.py         # search_laws, get_section, list_related
│   │   │   ├── pii_tools.py         # detect_pii, redact_text, redact_pdf
│   │   │   ├── rti_tools.py         # classify_request, compute_deadline, draft_letter
│   │   │   └── audit_tools.py       # log_event, verify_chain
│   │   ├── resources/               # law://{act}/{section}
│   │   └── prompts/                 # reusable prompt templates
│   │
│   ├── rag/                         # RAG library (used by MCP tools)
│   │   ├── retriever.py             # hybrid + RRF
│   │   ├── reranker.py
│   │   ├── generator.py             # prompt builder + citation enforcement
│   │   ├── guardrails.py            # "no source → no answer"
│   │   └── eval/
│   │
│   ├── ingestion/                   # offline pipeline
│   │   ├── crawl_bdlaws.py
│   │   ├── crawl_gazette.py
│   │   ├── ocr_pipeline.py
│   │   ├── bijoy_to_unicode.py
│   │   ├── legal_chunker.py
│   │   ├── embed_and_index.py
│   │   └── seed_sample_requests.py
│   │
│   └── pii/                         # PII vault library
│       ├── recognizers_bd.py        # NID, BD phone, TIN, bKash etc.
│       ├── analyzer.py
│       └── anonymizer.py
│
├── data/
│   ├── raw/                         # downloaded HTML/PDF (git-ignored)
│   ├── processed/                   # cleaned JSONL
│   ├── golden/                      # evaluation Q&A sets
│   └── synthetic/                   # fake RTI requests with fake PII
│
├── infra/
│   ├── postgres/init.sql
│   ├── nginx/
│   └── grafana/
│
└── eval/
    ├── golden_qa.jsonl
    ├── run_eval.py
    └── results/
```

---

### Official source register

| Priority | Institution/source | Official entry URL | What to take | Why |
|---|---|---|---|---|
| P0 | Cabinet Division — Policies | https://cabinet.gov.bd/pages/policies/ | Selected service-delivery/administrative guidelines (e.g. `সেবা সহজীকরণ নির্দেশিকা, ২০২৬`) | Primary policy corpus |
| P0 | MoPA — Policies | https://mopa.gov.bd/pages/policies | Selected personnel administration/training policies (including 2023 and amended 2026 items where available) | Primary comparable corpus |
| P1 | MoPA — Notices | https://mopa.gov.bd/pages/notices/ | Curated notices with official metadata | Extra real-world formats; cite carefully |
| P1 | Bangladesh Government Press — Gazettes | https://www.dpp.gov.bd/bgpress/index.php/document/gazettes/index.html | A few manually inspected gazette PDFs relevant to selected policies | Supplementary provenance, NOT automatic supersession |
| P2 | Bangladesh Laws | https://bdlaws.minlaw.gov.bd/ | Relevant enacted texts, only when needed for context | Authoritative reference with legal review caveat |
| P2 | Finance Division — Laws | https://mof.gov.bd/pages/laws | Optional administrative-financial policy | Future expansion, do not dilute MVP |

**Suggested actual corpus strategy (not invented file titles):**

1. On Day 1, start with **4–6 Cabinet Division policies** from the archive, including the 2026 service simplification guide **if downloadable/readable**.
2. Add **4–6 MoPA policies** from the archive, deliberately including a possible old/new pair such as `জনপ্রশাসন প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা, ২০২৩` and the listed `২০২৩ (সংশোধিত)` publication (2026). A human must verify their edition relationship from text and metadata.
3. Prefer digitally selectable-text PDFs; reserve 1–2 scanned pages for OCR testing.
4. Expand only **after** Q&A, diff, and review workflow run end-to-end.

### Source manifest template (`data/source_register.csv`)

```csv
source_id,agency,title,source_page_url,official_pdf_url,document_number,published_on,effective_on,edition_group,edition_label,downloaded_on,license_status,verification_status,local_filename,sha256,notes
CAB-001,Cabinet Division,"[exact original title]",https://cabinet.gov.bd/pages/policies/,,,[YYYY-MM-DD],,service-simplification,2026,[YYYY-MM-DD],to-review,needs-human-check,document_001.pdf,,"Copy exact PDF URL after manual download"
MOPA-001,MoPA,"[exact original title]",https://mopa.gov.bd/pages/policies,,,[YYYY-MM-DD],,training-policy,2023,[YYYY-MM-DD],to-review,needs-human-check,document_002.pdf,,"Check whether the amendment pair is genuine"
```

**Document selection acceptance checklist:** Official `.gov.bd` (or verified government) publisher; source landing URL; accessible document; title/number/date captured as printed; no hidden private data; semantic text extractable or OCR feasible; at least two versions for one demonstrable pair.

**Licensing/ownership:** Publicly visible is not automatically open-licensed. Keep original source attribution; use locally for prototype with source links; ask permission before bulk mirroring/distribution. Never label your generated corpus an official government dataset.


## 6. Data Sources and Datasets

### 6.1 Primary legal corpus (Bangladesh)

| Source | What it gives | Format | Notes |
|---|---|---|---|
| **bdlaws.minlaw.gov.bd** (Bangladesh Code) | Acts, Ordinances, Rules, by volume; Bangla and English | HTML | Best structured source: Act → Chapter → Section. Crawl politely (rate limit, cache) |
| **Bangladesh Gazette (dpp.gov.bd)** | Notifications, SROs, circulars | PDF (often scanned or legacy font) | Needs OCR / Bijoy conversion |
| **Ministry / department websites** | Circulars, citizen charters, service rules | PDF/HTML | Pick 2-3 ministries only |
| **Information Commission Bangladesh (infocom.gov.bd)** | RTI Act, RTI Rules/Regulations, forms, guidance | PDF/HTML | Core for Hero 2 |
| **Bangladesh National Portal / a2i service catalogue** | Citizen service descriptions, required documents | HTML | Good for Hero 3 summaries |
| **data.gov.bd (Open Data portal)** | Misc. public datasets | CSV/XLSX | Check availability per dataset |

> Always re-check each site's terms and robots.txt. Cache locally and crawl at low rate. If a site is down during the demo, the local copy must still work.

### 6.2 Recommended MVP corpus (keep it small and clean)

- **Right to Information Act 2009** + RTI Rules and regulations (Hero 2)
- **Building Construction Act 1952** (ইমারত নির্মাণ আইন) and **Bangladesh National Building Code** references (Hero 1 infrastructure example)
- **Digital Security / Cyber Security Act replacement** and **Data protection related provisions**, only if relevant and in force. *Verify current status on bdlaws before ingesting.*
- **Penal Code 1860**, **Code of Civil Procedure** (just a few frequently referenced Acts for retrieval variety)
- **Local Government (City Corporation / Pourashava / Union Parishad) Acts**
- 10-20 recent circulars from one or two ministries

Target: **20-60 Acts, ~5k-20k chunks.** Enough to look real, small enough to index in minutes.

### 6.3 Supporting datasets / models

| Resource | Use |
|---|---|
| Hugging Face: `BAAI/bge-m3`, `BAAI/bge-reranker-v2-m3` | Embeddings, reranking |
| Hugging Face: `csebuetnlp/banglabert` (and related BUET CSE NLP models/datasets, e.g. XL-Sum Bangla) | Bangla NER/classification experiments, summarization eval data |
| OSCAR / IndicCorp Bangla | Optional language modelling context, not required for MVP |
| Tesseract `ben` traineddata | Bangla OCR |
| **Synthetic RTI dataset (you generate)** | 100-200 fake RTI requests with fake NID/phones, for PII and workflow testing. Generate with the local LLM + Faker |
| **Golden QA set (you write)** | 50-100 question → expected section pairs for evaluation |

### 6.4 International reference (optional, for the "global" pitch)

GovInfo API, EU Open Data Portal, Regulations.gov, Open States and UN Digital Library from the brief can be mentioned as **future adapters**. The ingestion layer uses a `SourceAdapter` interface so a new jurisdiction can be plugged in later. Implement only the Bangladesh adapter for the MVP.

---

## 7. RAG Pipeline (detailed)

### 7.1 Ingestion (offline)

```
Crawl / download
   → detect type (HTML | text PDF | scanned PDF)
   → text extraction (BeautifulSoup | PyMuPDF | Tesseract ben+eng)
   → legacy font check → Bijoy→Unicode conversion if needed
   → normalize (Unicode NFC, Bangla digits ↔ ASCII digits mapping, strip headers/footers)
   → structure parse (Act / Chapter / Section / Sub-section / Clause)
   → legal-aware chunking
   → metadata enrichment
   → embed (bge-m3) + tsvector
   → upsert into Postgres
```

**Legal-aware chunking rules**

1. One chunk = one **section** (ধারা) by default, including its sub-sections.
2. If a section is longer than ~800 tokens, split on sub-section boundaries, and prepend a breadcrumb: `Act Name > Chapter > Section N > (sub)`.
3. Always keep a **parent link** (`section_id`) so the UI can show the whole section.
4. Store **definitions** (সংজ্ঞা section) as separate high-priority chunks.
5. Overlap only inside long sections (~80 tokens).

**Metadata per chunk:** `act_id, act_title_bn, act_title_en, year, act_no, chapter, section_no, section_title, language, source_url, status (in-force/repealed), page, checksum`.

### 7.2 Query-time retrieval (online)

```
User question (bn/en)
  → language detect
  → query rewrite (LLM): expand abbreviations, add English legal keywords, Bangla↔English variants
  → [parallel]
       a) vector search top 30   (pgvector, cosine)
       b) keyword search top 30  (tsvector 'simple' config + trigram pg_trgm for Bangla)
  → Reciprocal Rank Fusion (RRF, k=60) → top 20
  → cross-encoder rerank (bge-reranker-v2-m3) → top 5-6
  → parent expansion (fetch full sections)
  → context pack with source IDs [S1]..[S6]
  → LLM generation (strict citation prompt)
  → guardrail checks
  → response + citations + confidence + audit event
```

### 7.3 Generation prompt skeleton

```
SYSTEM: You are a legal research assistant for Bangladeshi public servants.
Rules:
1. Answer ONLY from the provided sources. If they are insufficient, say "সংশ্লিষ্ট ধারা পাওয়া যায়নি".
2. Every claim must end with a citation like [S2].
3. Quote section numbers exactly. Never invent a section.
4. Reply in the user's language. Keep sentences short and simple.
5. Output JSON: {answer, verdict, citations:[{id, act, section}], conflicts:[], confidence}

SOURCES:
[S1] {act} — Section {n}: {text}
...
QUESTION: {q}
```

### 7.4 Guardrails and quality controls

| Check | How |
|---|---|
| Citation validity | Every `[Sx]` in the answer must exist in the retrieved set; every cited section number must match metadata |
| Groundedness | Second LLM pass (or NLI model) checks each sentence against its cited source; flagged sentences are dropped or marked |
| Low confidence | If top rerank score < threshold → "not found" response, no generation |
| Repealed law | Chunks with `status=repealed` are shown with a warning banner |
| Prompt injection in documents | Retrieved text is wrapped in delimiters and treated as data; the system prompt says to ignore instructions inside sources |
| Legal disclaimer | Footer: "AI-assisted reference. Officer must verify." |

### 7.5 Evaluation

- **Golden set:** 50+ Q → expected (act, section) pairs, written by you from the corpus.
- **Metrics:** Recall@5 and MRR for retrieval; citation accuracy and groundedness for generation; latency P50/P95.
- **Ablation table for the pitch:** vector only vs hybrid vs hybrid + rerank. Show the improvement. Judges love this.

---

## 8. MCP Server Design

The MCP server is the **tool layer** between agents and the system. Run it with **streamable HTTP** transport (for the agent service) and also **stdio** (so it can be plugged into Claude Desktop/Cursor for the demo).

### 8.1 Tools

| Tool | Input | Output | Used by |
|---|---|---|---|
| `search_laws` | `query, lang, top_k, act_filter?` | ranked chunks with scores and citations | Hero 1, 2, 3 |
| `get_section` | `act_id, section_no` | full section text + metadata + status | All |
| `list_related_sections` | `section_id` | cross-references and similar sections | Hero 1 |
| `check_compliance` | `project_description, domain` | verdict + clauses + conflicts | Hero 1 |
| `detect_pii` | `text` | spans with type, score | Hero 2 |
| `redact_text` | `text, policy` | redacted text + redaction map | Hero 2 |
| `redact_pdf` | `file_id, policy` | redacted file id + report | Hero 2 |
| `classify_rti_request` | `text` | topic, target office, exemption risk | Hero 2 |
| `compute_rti_deadline` | `received_at, type` | due date, working-day calc | Hero 2 |
| `draft_rti_response` | `request_id, decision, sources` | Bangla letter draft | Hero 2 |
| `simplify_text` | `text, level, lang` | simple summary + checklist | Hero 3 |
| `log_audit_event` | `actor, action, payload` | event id, hash | All (auto-wrapped) |
| `verify_audit_chain` | `from, to` | ok/tampered report | Audit UI |

### 8.2 Resources and prompts

- **Resources:** `law://{act_id}` (act metadata), `law://{act_id}/section/{no}` (section text), `rti://request/{id}` (request summary, redacted).
- **Prompts:** `legal_answer`, `rti_response_letter_bn`, `simplify_bn`, `compliance_card`. Versioned in `services/mcp_server/prompts/`.

### 8.3 Skeleton

```python
# services/mcp_server/server.py
from mcp.server.fastmcp import FastMCP
from services.rag.retriever import hybrid_search
from services.pii.analyzer import detect, redact
from services.mcp_server.audit import audited

mcp = FastMCP("govcopilot")

@mcp.tool()
@audited("search_laws")           # decorator writes the audit event automatically
async def search_laws(query: str, lang: str = "bn", top_k: int = 5, act_filter: str | None = None):
    """Hybrid search over Bangladeshi laws. Returns chunks with citations."""
    return await hybrid_search(query, lang=lang, top_k=top_k, act_filter=act_filter)

@mcp.tool()
@audited("redact_text")
async def redact_text(text: str, policy: str = "rti_default"):
    """Detect and mask PII. Returns redacted text and a map of redactions."""
    return redact(text, policy)

@mcp.resource("law://{act_id}/section/{section_no}")
async def section_resource(act_id: str, section_no: str) -> str:
    ...

if __name__ == "__main__":
    mcp.run(transport="streamable-http")   # or "stdio"
```

### 8.4 Security on MCP

- Tool-level permissions: the caller's role (JWT forwarded as a header) decides which tools are available (`redact_pdf` only for officers, `verify_audit_chain` only for reviewers/admins).
- All tool I/O passes through the `@audited` decorator → single audit choke point.
- Input size limits and timeouts; no arbitrary file path access (use file IDs only).

---

## 9. Agent Workflows (LangGraph)

### 9.1 RTI graph

```mermaid
stateDiagram-v2
    [*] --> Intake
    Intake --> Classify
    Classify --> LegalCheck: tool search_laws, get_section
    LegalCheck --> Exempt: exemption applies
    LegalCheck --> Locate: not exempt
    Exempt --> DraftRefusal
    Locate --> Redact: tool detect_pii, redact_*
    Redact --> DraftResponse: tool draft_rti_response
    DraftRefusal --> OfficerReview
    DraftResponse --> OfficerReview: interrupt (human approval)
    OfficerReview --> DraftResponse: changes requested
    OfficerReview --> Finalize: approved
    Finalize --> [*]: log_audit_event + deadline closed
```

State object: `{request_id, text, category, cited_sections[], documents[], redactions[], draft, status, approvals[], deadline}`. Checkpointed in Postgres (LangGraph PostgresSaver) so the officer can approve hours later.

### 9.2 Compliance graph (Hero 1)

`Understand project → extract facts (type, location, height, use) → generate sub-queries per rule area → search_laws (parallel) → rerank → check each requirement → build verdict card → groundedness check → respond`.

### 9.3 Simplify graph (Hero 3)

`Fetch text → segment → summarize (bn) → extract eligibility/documents/deadlines → validate against source → translate/variant → output with sentence-level citations`.

---

## 10. Database Design (PostgreSQL 16 + pgvector)

### 10.1 ER overview

```mermaid
erDiagram
    users ||--o{ audit_events : performs
    users }o--|| roles : has
    departments ||--o{ users : employs
    acts ||--o{ sections : contains
    sections ||--o{ chunks : split_into
    rti_requests ||--o{ rti_documents : attaches
    rti_requests ||--o{ rti_events : timeline
    rti_documents ||--o{ redactions : has
    rti_requests ||--o{ audit_events : traced_by
    queries ||--o{ query_citations : cites
    chunks ||--o{ query_citations : referenced
```

### 10.2 Schema (core tables)

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Identity and access
CREATE TABLE roles (
  id SMALLSERIAL PRIMARY KEY,
  name TEXT UNIQUE NOT NULL            -- officer | reviewer | admin
);

CREATE TABLE departments (
  id SERIAL PRIMARY KEY,
  name_bn TEXT NOT NULL,
  name_en TEXT,
  type TEXT                            -- ministry | directorate | city_corp | upazila
);

CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email CITEXT UNIQUE NOT NULL,
  full_name TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  role_id SMALLINT REFERENCES roles(id),
  department_id INT REFERENCES departments(id),
  is_active BOOLEAN DEFAULT TRUE,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Legal corpus
CREATE TABLE acts (
  id SERIAL PRIMARY KEY,
  title_bn TEXT, title_en TEXT,
  act_no TEXT, year INT,
  type TEXT,                           -- act | ordinance | rule | circular
  status TEXT DEFAULT 'in_force',      -- in_force | repealed | amended
  source_url TEXT, source_checksum TEXT,
  ingested_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE sections (
  id BIGSERIAL PRIMARY KEY,
  act_id INT REFERENCES acts(id) ON DELETE CASCADE,
  chapter TEXT,
  section_no TEXT NOT NULL,
  title TEXT,
  body TEXT NOT NULL,
  lang TEXT DEFAULT 'bn',
  UNIQUE (act_id, section_no, lang)
);

CREATE TABLE chunks (
  id BIGSERIAL PRIMARY KEY,
  section_id BIGINT REFERENCES sections(id) ON DELETE CASCADE,
  act_id INT REFERENCES acts(id),
  chunk_index INT,
  breadcrumb TEXT,                     -- "Act > Chapter > Section 5 > (2)"
  content TEXT NOT NULL,
  token_count INT,
  embedding VECTOR(1024),              -- bge-m3
  tsv TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
  meta JSONB DEFAULT '{}'
);
CREATE INDEX chunks_vec_idx  ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX chunks_tsv_idx  ON chunks USING gin (tsv);
CREATE INDEX chunks_trgm_idx ON chunks USING gin (content gin_trgm_ops);

-- Q&A history
CREATE TABLE queries (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES users(id),
  kind TEXT,                           -- ask | simplify | compliance
  question TEXT,
  answer JSONB,
  verdict TEXT, confidence REAL,
  latency_ms INT, model TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE query_citations (
  query_id UUID REFERENCES queries(id) ON DELETE CASCADE,
  chunk_id BIGINT REFERENCES chunks(id),
  rank INT, score REAL,
  PRIMARY KEY (query_id, chunk_id)
);

-- RTI workflow
CREATE TABLE rti_requests (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  reference_no TEXT UNIQUE,            -- RTI-2026-000123
  department_id INT REFERENCES departments(id),
  applicant_name_enc BYTEA,            -- encrypted (pgcrypto)
  applicant_contact_enc BYTEA,
  request_text TEXT NOT NULL,
  category TEXT,
  status TEXT DEFAULT 'received',      -- received|classified|drafted|in_review|approved|rejected|closed
  received_at TIMESTAMPTZ DEFAULT now(),
  due_at TIMESTAMPTZ,
  assigned_to UUID REFERENCES users(id),
  graph_thread_id TEXT,                -- LangGraph checkpoint thread
  decision TEXT,                       -- provide | partial | refuse
  exemption_section_id BIGINT REFERENCES sections(id)
);

CREATE TABLE rti_documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  request_id UUID REFERENCES rti_requests(id) ON DELETE CASCADE,
  original_path TEXT, redacted_path TEXT,
  mime TEXT, page_count INT,
  sha256_original TEXT, sha256_redacted TEXT
);

CREATE TABLE redactions (
  id BIGSERIAL PRIMARY KEY,
  document_id UUID REFERENCES rti_documents(id) ON DELETE CASCADE,
  page INT, start_char INT, end_char INT,
  entity_type TEXT,                    -- NID | PHONE | EMAIL | ADDRESS | PERSON | ACCOUNT
  score REAL,
  action TEXT DEFAULT 'mask',          -- mask | hash | keep
  reviewed_by UUID REFERENCES users(id),
  review_status TEXT DEFAULT 'pending' -- pending | accepted | rejected
);

CREATE TABLE rti_events (
  id BIGSERIAL PRIMARY KEY,
  request_id UUID REFERENCES rti_requests(id) ON DELETE CASCADE,
  actor_id UUID, event TEXT, detail JSONB,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Tamper-evident audit log (hash chain)
CREATE TABLE audit_events (
  id BIGSERIAL PRIMARY KEY,
  ts TIMESTAMPTZ DEFAULT now(),
  actor_id UUID, actor_role TEXT,
  action TEXT NOT NULL,                -- tool name or API action
  entity_type TEXT, entity_id TEXT,
  payload JSONB,                       -- inputs/outputs (PII-redacted)
  prev_hash TEXT,
  hash TEXT NOT NULL                   -- sha256(prev_hash || canonical_json(payload) || ts)
);
-- Prevent edits
REVOKE UPDATE, DELETE ON audit_events FROM PUBLIC;

-- Evaluation and feedback
CREATE TABLE feedback (
  id BIGSERIAL PRIMARY KEY,
  query_id UUID REFERENCES queries(id),
  user_id UUID REFERENCES users(id),
  rating SMALLINT, comment TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE eval_cases (
  id SERIAL PRIMARY KEY,
  question TEXT, expected_act TEXT, expected_section TEXT, lang TEXT
);
```

### 10.3 Hybrid search SQL (RRF)

```sql
WITH vec AS (
  SELECT id, ROW_NUMBER() OVER (ORDER BY embedding <=> :qvec) AS r
  FROM chunks WHERE (:act_id IS NULL OR act_id = :act_id)
  ORDER BY embedding <=> :qvec LIMIT 30
), kw AS (
  SELECT id, ROW_NUMBER() OVER (ORDER BY ts_rank_cd(tsv, plainto_tsquery('simple', :q)) DESC) AS r
  FROM chunks WHERE tsv @@ plainto_tsquery('simple', :q)
  ORDER BY ts_rank_cd(tsv, plainto_tsquery('simple', :q)) DESC LIMIT 30
)
SELECT c.id, c.content, c.breadcrumb,
       COALESCE(1.0/(60+vec.r),0) + COALESCE(1.0/(60+kw.r),0) AS rrf
FROM chunks c
LEFT JOIN vec ON vec.id = c.id
LEFT JOIN kw  ON kw.id  = c.id
WHERE vec.id IS NOT NULL OR kw.id IS NOT NULL
ORDER BY rrf DESC LIMIT 20;
```

> Note: `CITEXT` needs `CREATE EXTENSION citext;`.

---

## 11. PII Vault Design

**Pipeline:** text/PDF → layout-aware text with coordinates (PyMuPDF) → Presidio analyzers → merge/resolve overlaps → human review → anonymize → regenerate redacted PDF (black boxes drawn on the original; underlying text removed, not just covered).

**Bangladesh-specific recognizers** (`services/pii/recognizers_bd.py`):

| Entity | Pattern / method |
|---|---|
| NID | 10, 13 or 17 digits; handle Bangla digits (০-৯) by normalizing first; context words "জাতীয় পরিচয়পত্র", "NID" boost score |
| Mobile | `(\+?88)?01[3-9]\d{8}` after digit normalization |
| Email | Presidio built-in |
| Bank / bKash / Nagad | Context-word + digit-run rules |
| TIN / Passport / Birth reg. | Length and context rules |
| Address | Keyword rules (গ্রাম, ডাকঘর, থানা, জেলা, বাড়ি/রোড) plus optional BanglaBERT NER |
| Person names | BanglaBERT NER (optional) or spaCy multilingual; fall back to rules like "জনাব/বেগম/মোঃ ..." |

**Policies:** `rti_default` (mask everything), `court_record` (keep names, mask IDs), `custom`. Each redaction stores type, score, reviewer and decision for audit.

**Evaluation:** precision/recall on your synthetic set. Aim for recall > 0.9 on NID/phone (structured), and show honest numbers for names/addresses.

---

## 12. Audit and Security

### 12.1 Tamper-evident log

```python
def append_event(actor, action, payload):
    prev = last_hash() or "GENESIS"
    body = canonical_json({"actor": actor, "action": action, "payload": payload, "ts": now()})
    h = sha256((prev + body).encode()).hexdigest()
    insert(audit_events, prev_hash=prev, hash=h, ...)
```

`verify_audit_chain` recomputes hashes sequentially; any edit breaks the chain and the UI shows the first broken record. Optionally publish the latest hash daily (e.g., commit to a public GitHub gist) as an external anchor.

### 12.2 Other controls

- RBAC (officer / reviewer / admin) enforced in API and MCP
- Passwords with Argon2; JWT short-lived + refresh
- Applicant identity fields encrypted at rest (pgcrypto / app-level Fernet)
- Prompts and outputs logged **after** PII redaction
- Rate limiting (slowapi), input size limits, CORS allow-list
- No external API calls from the backend (fully offline-capable demo)
- Secrets via `.env`, never committed

---

## 13. API Surface (FastAPI)

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/login` | JWT login |
| POST | `/ask` | Hero 1: question → answer + citations (SSE streaming) |
| POST | `/compliance/check` | Hero 1: project description → verdict card |
| GET | `/laws/{act_id}/sections/{no}` | Source viewer |
| POST | `/rti` | Create RTI request |
| GET | `/rti?status=` | Inbox |
| GET | `/rti/{id}` | Detail + timeline |
| POST | `/rti/{id}/run` | Start/resume LangGraph |
| POST | `/rti/{id}/approve` | Officer approval (resumes graph) |
| POST | `/rti/{id}/documents` | Upload doc for redaction |
| PATCH | `/redactions/{id}` | Accept/reject redaction |
| POST | `/simplify` | Hero 3 |
| GET | `/audit?entity=&from=&to=` | Audit explorer |
| GET | `/audit/verify` | Chain verification |
| GET | `/health` | Liveness |

---

## 14. UI / UX Outline

1. **Dashboard:** open RTI count, overdue, recent queries, audit status badge ("চেইন ঠিক আছে ✓").
2. **Ask the Law:** chat-like box, answer on the left, **source panel on the right** with highlighted section text. Language toggle bn/en.
3. **RTI Inbox → Detail:** timeline stepper (Received → Classified → Legal check → Redacted → Drafted → Approved), side-by-side original/redacted viewer, "Approve / Request changes" buttons.
4. **Simplify:** paste text or pick an Act section → simple Bangla card + checklist.
5. **Audit Explorer:** filterable table, "Verify chain" button, per-event JSON drawer.

Use Noto Sans Bengali, large readable text, high-contrast, mobile-friendly (many officers use phones).

---

## 15. Deployment (Docker Compose)

```yaml
services:
  db:        { image: pgvector/pgvector:pg16, volumes: [pgdata:/var/lib/postgresql/data] }
  redis:     { image: redis:7 }
  minio:     { image: minio/minio, command: server /data }
  ollama:    { image: ollama/ollama, volumes: [ollama:/root/.ollama] }   # GPU optional
  api:       { build: ./apps/api, depends_on: [db, redis, ollama, mcp] }
  mcp:       { build: ./services/mcp_server, depends_on: [db, ollama] }
  web:       { build: ./apps/web, depends_on: [api] }
  worker:    { build: ./apps/api, command: arq app.worker.Settings }
volumes: { pgdata: {}, ollama: {} }
```

`make up` → services start, `make ingest` → loads corpus, `make seed` → demo users + synthetic RTI requests, `make eval` → prints metrics.

---

## 16. Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Poor Bangla LLM output | Wrong or awkward answers | Strong retrieval, quote source text verbatim, reason in English internally, show citations always |
| Bijoy/scanned PDFs | Garbled text | Prefer bdlaws HTML; limit PDFs to a few clean ones; OCR only as bonus |
| Hallucinated sections | Loss of trust | Citation validator + "not found" path |
| Laptop too slow | Bad demo | Smaller model for dev, cache frequent answers, pre-warm Ollama, record backup video |
| Legal accuracy | Misuse | Disclaimers, human approval, "reference tool" positioning |
| Scope creep | Unfinished project | Hero 1 + 2 mandatory, Hero 3 small, everything else = roadmap slide |
| Site changes / downtime | Ingestion breaks | Cache raw HTML; ship a pre-built `corpus.jsonl` |

---

## 17. Future Roadmap (for the pitch deck)

- More adapters: Gazette auto-sync, GovInfo / EU Open Data / UN Digital Library (international mode)
- Legislative drafter with conflict detection (amendment impact graph)
- Permit workload forecaster (when open permit data exists) using Prophet/statsmodels
- Voice input/output in Bangla (Whisper + Piper TTS), offline for upazila offices
- Integration with a2i / National Portal; on-prem deployment for ministries
- Role-based dashboards for Information Commission oversight

---

## 18. Demo Script (3-4 minutes)

1. **Problem (20s):** "An officer gets an RTI request about a construction approval."
2. **Hero 2:** Open request → agent classifies → shows cited RTI Act section → uploads a document with fake NID/phone → vault redacts → officer toggles one redaction → Bangla response letter drafted → approve.
3. **Hero 1:** Ask a compliance question → verdict card → click citation → source text highlights.
4. **Hero 3:** Paste a circular → plain Bangla summary + checklist.
5. **Audit:** Open the audit explorer → show every step → click **Verify chain** → green. Then tamper with a row in SQL → verify again → red. (Strong "wow" moment.)
6. **Close:** Free/open-source stack, runs offline, extensible to any jurisdiction.

---

## 19. Naming

**Product:** GovCopilot. **Codename / Bangla brand:** **ধারা (Dhara)**. *Law section, and flow.*
**Tagline:** *"প্রতিটি উত্তরে প্রমাণ, প্রতিটি ধাপে স্বচ্ছতা"* ("Proof in every answer, transparency in every step")
Alternatives: LawLens BD, Shoccho, Nitibondhu, Shebasetu.

---

## 20. Definition of Done (MVP)

- [ ] ≥ 20 Acts ingested with section-level structure
- [ ] Hybrid search + rerank working, with Recall@5 measured on ≥ 50 golden questions
- [ ] MCP server exposes ≥ 8 tools, used by the LangGraph agent and demonstrated in a second client
- [ ] RTI workflow end to end with human approval and deadline tracking
- [ ] PII vault with BD recognizers and review UI
- [ ] Hash-chained audit log + verify button
- [ ] Docker Compose one-command run, README, demo video
