<h1 align="center">
  <img src="./docs/govcopilot.png" width="180" alt="GovCopilot logo"><br>
  GovCopilot
</h1>

<p align="center">
  <strong><em>Find policy answers. Follow the evidence.</em></strong>
</p>

<p align="center">
  Ask questions about official policies, circulars, and government publications in Bangla or English. Inspect the supporting passages and open the original PDF page. Current focus: <b>PolicyLens</b>, with page-level evidence, explicit abstention, and an auditable retrieval workflow.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/API-v0.1.0-blue?style=flat-square" alt="API v0.1.0">
  <img src="https://img.shields.io/badge/languages-BN%20%2B%20EN-F42A41?style=flat-square" alt="Bangla and English">
  <img src="https://img.shields.io/badge/citations-page--level-success?style=flat-square" alt="Page-level citations">
  <img src="https://img.shields.io/badge/audit-hash--chain-informational?style=flat-square" alt="Hash-chain audit">
  <img src="https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=nextdotjs" alt="Next.js 16">
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL with pgvector">
  <img src="https://img.shields.io/badge/LangGraph-workflow-1C3C3C?style=flat-square&logo=langchain&logoColor=white" alt="LangGraph">
  <img src="https://img.shields.io/badge/MCP-tools-8A2BE2?style=flat-square" alt="Model Context Protocol">
  <img src="https://img.shields.io/badge/Ollama-local%20AI-000000?style=flat-square&logo=ollama&logoColor=white" alt="Ollama">
  <img src="https://img.shields.io/badge/Groq-optional-F55036?style=flat-square" alt="Optional Groq">
  <img src="https://img.shields.io/badge/OCR-BN%20%2B%20EN-orange?style=flat-square" alt="Bangla and English OCR">
</p>

<p align="center">
  <a href="#run-locally"><b>Quick start</b></a> &nbsp;·&nbsp;
  <a href="#features">Features</a> &nbsp;·&nbsp;
  <a href="#architecture">Architecture</a> &nbsp;·&nbsp;
  <a href="docs/demo-script.md">Demo</a> &nbsp;·&nbsp;
  <a href="#checks-and-evaluation">Testing</a> &nbsp;·&nbsp;
  <a href="#future-updates">Roadmap</a>
</p>

<!-- Uncomment once docs/screenshot.png exists (best capture: /ask with an answer, evidence cards and a highlighted quote)
<p align="center">
  <img src="./docs/screenshot.png" width="100%" alt="GovCopilot cited answer with evidence cards">
</p>
-->

<table width="100%" align="center">
  <tr>
    <td align="center" width="33%">
      <h3>📄 Cited answers</h3>
      Page-level evidence<br>Open the original PDF page
    </td>
    <td align="center" width="33%">
      <h3>🛡️ Honest abstention</h3>
      <code>not_found</code> instead of guessing<br>Citations validated against sources
    </td>
    <td align="center" width="33%">
      <h3>🔍 Auditable workflow</h3>
      LangGraph + MCP round trip<br>Hash-chained audit events
    </td>
  </tr>
</table>

<br>

> [!NOTE]
> **Status: active development, version `0.1.0`.** Cited Q&A, acquisition, extraction, OCR tooling, evaluation, and development PII/audit previews are implemented. Authentication, full RTI workflows, PolicyDiff, and ActionDesk approvals are planned.

> [!WARNING]
> Citation checks establish evidence integrity, not legal correctness. Officers must still review the answer and its source before making a decision.

GovCopilot helps officers find answers in official policies, circulars, and other government publications, inspect the supporting passages, and open the original PDF page. Its current focus is **PolicyLens**: Bangla/English document Q&A with page-level evidence, explicit abstention, and an auditable retrieval workflow.

The application combines a Next.js interface, FastAPI gateway, LangGraph workflow, Model Context Protocol (MCP) server and client, hybrid retrieval, and local Ollama models. Generation and embeddings run locally, so the default stack requires no paid AI API. A hosted Groq answer provider is also available for online demos. Source discovery and initial dependency/model downloads require network access. Once provisioned, Q&A over indexed local documents can run offline.

<details>
<summary><b>📚 Table of contents</b></summary>

- [Features](#features)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [RAG and document pipeline](#rag-and-document-pipeline)
- [Repository structure](#repository-structure)
- [Requirements](#requirements)
- [Run locally](#run-locally)
- [Enable local AI and hybrid retrieval](#enable-local-ai-and-hybrid-retrieval)
- [Prepare and index source documents](#prepare-and-index-source-documents)
- [Source collection and OCR](#source-collection-and-ocr)
- [Run with Docker Compose](#run-with-docker-compose)
- [Deploy the demo with Neon, Groq and Render](#deploy-the-demo-with-neon-groq-and-render)
- [Configuration](#configuration)
- [API and MCP interface](#api-and-mcp-interface)
- [Checks and evaluation](#checks-and-evaluation)
- [Security and limitations](#security-and-limitations)
- [Future updates](#future-updates)
- [Development and documentation](#development-and-documentation)
- [License](#license)

</details>

---

## Features

<table width="100%">
  <tr>
    <td valign="top" width="50%">

### 🔎 Evidence-based policy Q&A

- Ask questions and request answers in Bangla or English, across the corpus or within a selected document.
- Retrieve passages through an actual MCP client/server round trip inside a LangGraph workflow.
- Combine PostgreSQL full-text retrieval and optional BGE-M3 vector search using Reciprocal Rank Fusion (RRF).
- Generate structured answers locally with Qwen2.5 through Ollama.
- Validate citation IDs, source quotes, minimum quote length, Unicode/whitespace normalization, and heuristic checks for unsupported numbers and claims.
- Return explicit `not_found`, `model_unavailable`, or `invalid_citations` outcomes when an answer cannot be supported. Empty retrieval skips generation.
- Display evidence cards, highlighted quotes, page references, trace IDs, and retrieval/answer timings. Open the stored PDF after checking its path and SHA-256 against the indexed document.

   </td>
    <td valign="top" width="50%">

### 📥 Collection, extraction, and review

- Bounded official-source discovery for Cabinet Division and Ministry of Public Administration (MoPA), with publisher-linked PDF downloads and provenance.
- Separate candidate collection from source approval and indexing.
- PyMuPDF extraction and chunking that preserves original page numbers.
- Bengali/English Tesseract OCR exports with script detection, text-quality warnings, word confidence, table-aware extraction, and heuristic stamp/signature diagnostics. Bengali legal-text normalization retains raw OCR text for review.
- Hash-pinned extraction artifacts with source-PDF and page-coverage validation.
- Idempotent re-ingestion, metadata updates, and index reconciliation when sources are withdrawn or de-approved.
- Opt-in, durable SQL acquisition jobs with retries, restart recovery, deduplication, queued-job cancellation, and a `/sources` workspace.

   </td>
  </tr>
</table>

### 🖥️ Interface and diagnostics

- Bangla-first UI, an English toggle, and locally packaged Noto Sans Bengali. Some source-management/viewer text remains Bangla-only.
- Dashboard and dependency status for the database, MCP, Ollama/models, and Redis.
- Regex PII preview for email, Bangladesh mobile numbers, and NID, TIN, and passport candidates, including normalized digit/separator variants.
- Metadata-only audit events, hash-chain verification, and a latest-event anchor stored separately from the database.
- Corpus readiness, version-pinned evaluation, read-only demo preflight, locked dependencies, migrations, Docker profiles, tests, and GitHub Actions checks.

> [!NOTE]
> The `/simplify` and `/login` routes are informational placeholders. The `/rti` route provides the text-masking preview. Summarization, authentication, and RTI case management are not implemented by those pages.

## Technology stack

| Layer | Technologies | Purpose |
| --- | --- | --- |
| **Web** | Next.js 16 App Router, React 19, TypeScript, Tailwind CSS 4 | Bilingual workspace and same-origin API proxy |
| **UI** | Radix Slot, Lucide, shadcn-compatible components, Noto Sans Bengali | Controls, icons, and Bengali typography |
| **API** | Python 3.11, FastAPI, Pydantic Settings, HTTPX, Uvicorn, structlog | Validated async gateway, settings, and structured logging |
| **Orchestration** | LangGraph | Explicit retrieval → generation/validation workflow |
| **Tool protocol** | Official Python MCP SDK v2 | Streamable HTTP and stdio tools, resource, and prompt |
| **Local generation** | Ollama, `qwen2.5:3b` | Structured answers from retrieved evidence |
| **Embeddings** | Ollama, `bge-m3`, 1024 dimensions | Optional multilingual dense retrieval |
| **Retrieval** | PostgreSQL full-text search, pgvector cosine search, RRF | Hybrid ranking; SQLite lexical development fallback |
| **Persistence** | SQLAlchemy 2, Alembic, Psycopg | Shared models, database access, and migrations |
| **PDF/OCR** | PyMuPDF, Tesseract with `ben` and `eng` data | Extraction, rendering, tables, and local OCR |
| **Background work** | SQL queue and Python worker | Durable collection/extraction outside request handlers |
| **Optional components** | Redis, Sentence Transformers, Presidio packages | Redis connectivity and further ML integration |
| **Tooling** | npm workspaces, uv, pytest, Ruff, ESLint, TypeScript, Node test runner | Reproducible dependencies and verification |
| **Runtime/CI** | Docker Compose, GitHub Actions | Local services and automated checks |

An optional `BAAI/bge-reranker-v2-m3` cross-encoder helper exists; the current Q&A graph does not call it. Install optional ML/Presidio packages with `uv sync --locked --extra ml`; this can download large dependencies. Installing the extra does not enable reranking automatically, and the active PII preview remains regex-based. Redis is optional and does not back the acquisition queue.

## Architecture

```mermaid
flowchart TB
    User["Officer / reviewer"] --> Web["Next.js web · :3000"]
    Web -->|"same-origin /api proxy"| API["FastAPI gateway · :8000"]
    API --> Graph["LangGraph Q&A workflow"]
    Graph --> Client["MCP SDK client"]
    API -->|"documents, PII, audit, acquisition"| Client
    Client -->|"Streamable HTTP"| MCP["MCP server · :3001/mcp"]
    MCP --> Retrieval["Keyword + optional vector search · RRF"]
    Retrieval --> DB[("PostgreSQL + pgvector / SQLite fallback")]
    Retrieval -->|"query embeddings when enabled"| Ollama["Local Ollama · :11434"]
    MCP -->|"retrieved passages"| Graph
    Graph --> Generator["Generate answer + validate citations"]
    Generator -->|"Qwen2.5"| Ollama
    Generator -->|"answer, evidence, citations, timings"| API
    MCP --> Utilities["PII preview + audit tools"]
    Utilities --> DB
    MCP --> Queue["Opt-in acquisition jobs"]
    Queue --> DB
    Worker["Separate acquisition worker"] -->|"claim / update jobs"| DB
    Official["Official pages + linked PDFs"] --> Worker
    Worker --> Pending["Downloaded PDFs + pending reports"]
    Pending --> Review["Human source / text review"]
    Review --> Manifest["Approved register + pinned artifacts"]
    Manifest --> Ingest["Extraction + page chunks + optional embeddings"]
    Ingest --> DB
    Ingest -->|"BGE-M3 when enabled"| Ollama
```

The API delegates tool operations to MCP. The Q&A graph has two stages: `retrieve_via_mcp` and `answer_with_citations`. It is a bounded workflow; autonomous multi-agent planning and durable agent checkpoints remain future work.

API, MCP, ingestion, and worker share settings/models from `services/common`. They must use the same database and source-data directory for consistent versions. Alembic manages schema changes. The API serves PDF bytes from the shared directory after verifying metadata received through MCP. Redis is an optional diagnostic dependency; the SQL database stores the acquisition queue.

## RAG and document pipeline

**Retrieval-Augmented Generation (RAG)** supplies the model with source passages for each question instead of relying on model memory for policy facts.

| Step | Stage | What happens |
| :---: | --- | --- |
| **1** | **Acquire and register** | Record the official landing page, linked PDF, source ID, edition metadata, and SHA-256. |
| **2** | **Extract and review** | Use native text or OCR; inspect Bengali glyphs, reading order, tables, warnings, and page coverage. Collection/OCR does not approve a source. |
| **3** | **Chunk and index** | Split within each PDF page into approximately 1,600-character chunks with 200-character overlap. Store provenance and optional 1024-dimensional BGE-M3 embeddings. |
| **4** | **Retrieve via MCP** | LangGraph calls `search_laws`. PostgreSQL combines indexed keyword and cosine rankings with RRF. SQLite uses token overlap and optional in-process cosine scoring for small corpora. Embedding failure falls back to lexical retrieval with a warning. |
| **5** | **Generate** | Pass excerpts and the question to Ollama with a structured answer/citation schema and instructions to answer only from evidence. |
| **6** | **Validate and display** | Reject unknown citations, unsupported quotes, and heuristic grounding failures; otherwise return evidence, citations, and timings. |

The extraction code also includes optional two-pass OCR voting, adaptive image preprocessing, and region-routing utilities. These are not all enabled by the default CLI. Multi-engine OCR, vision-model voting, Bijoy conversion, and benchmark scripts under `eval/results/experiments/` are research workflows with additional dependencies; they are not required by the standard application.

## Repository structure

```text
GovCopilot/
├── apps/
│   ├── web/                 # Next.js pages, components, proxy, web tests
│   └── api/
│       ├── app/             # FastAPI routes, LangGraph workflow, MCP client
│       ├── alembic/         # Migrations
│       └── tests/           # Backend/integration regression tests
├── services/
│   ├── common/              # Settings, contracts, models, source verification
│   ├── ingestion/           # Collection, OCR, indexing, jobs, worker
│   ├── mcp_server/          # Tools, resource, prompt, audit implementation
│   ├── rag/                 # Embeddings, retrieval, generation, guardrails
│   └── pii/                 # Bangladesh-oriented recognizers and masking
├── data/
│   ├── source_register.csv  # Provenance, approval status, PDF/text hashes
│   ├── reviewed/            # Tracked hash-pinned extraction JSON files
│   ├── raw/                 # Original PDFs; ignored by Git
│   ├── processed/           # Local collection/extraction output; ignored
│   └── local/               # Runtime database, locks, audit anchor; ignored
├── eval/                    # Golden questions, evaluator, research scripts
├── docs/                    # Architecture, runbooks, product scope, roadmap
├── infra/postgres/          # PostgreSQL initialization
├── scripts/                 # Setup, Python launcher, smoke checks
├── .github/workflows/       # CI
├── .env.example             # Configuration template
├── docker-compose.yml       # Infrastructure/app/acquisition/tools/test profiles
├── run.py                   # One-command start of the whole local stack
├── package.json             # Root commands and npm workspace
├── pyproject.toml           # Python package/dependencies
├── package-lock.json        # Locked Node dependencies
├── uv.lock                  # Locked Python dependencies
└── LICENSE                  # DU_Prompt&Pray Team License
```

## Requirements

| Requirement | When needed |
| --- | --- |
| Git | Clone/update the repository |
| Node.js **20.9+** and npm | Frontend and root development commands |
| [uv](https://docs.astral.sh/uv/) | Locked Python installation and Python management |
| Python **3.11** | Workspace default; package metadata permits 3.11–3.13 |
| Docker Engine/Desktop with Compose v2 | Containerized infrastructure, app, OCR/tools, tests |
| Ollama with `qwen2.5:3b` | Generate answers from retrieved evidence |
| Ollama with `bge-m3` | Dense embeddings/hybrid retrieval |
| Tesseract with Bengali (`ben`) and English (`eng`) data | Native OCR; included in tools/worker images |
| Original registered PDFs | Source ingestion and original-page viewing |

Docker and models are optional for starting the minimal SQLite/lexical web/API/MCP stack. Answer generation requires Ollama; dense retrieval also needs the embedding model and an embedded index. CPU inference is supported; GPU acceleration is optional. Allow several GB for model downloads plus space/memory for Docker, documents, and OCR. Hardware needs vary with corpus and workload; the repository does not establish a production hardware minimum.

## Run locally

Run commands from the repository root.

<details open>
<summary><b>🪟 Windows (PowerShell)</b></summary>

```powershell
git clone https://github.com/hasanmehediii/GovCopilot.git
cd GovCopilot
npm.cmd ci
npm.cmd run setup
npm.cmd run dev
```

</details>

<details open>
<summary><b>🍎🐧 macOS / Linux</b></summary>

```sh
git clone https://github.com/hasanmehediii/GovCopilot.git
cd GovCopilot
npm ci
npm run setup
npm run dev
```

</details>

Setup creates `.env` from the example when absent, preserves existing settings, generates missing PostgreSQL/Redis passwords, installs locked Python dependencies in `.venv`, and applies migrations. uv manages Python 3.11; the Windows Store Python launcher is not required. Use `npm.cmd` if PowerShell blocks `npm.ps1`.

`dev` starts web, API, and MCP together; **Ctrl+C** stops them. Convenience launchers are `./scripts/run.sh --setup` and `.\scripts\run.ps1 -Setup`.

> [!TIP]
> **One command for everything:** `python run.py` (Python 3.10+, standard library only) runs first-time setup when needed, applies migrations, starts PostgreSQL in Docker when `DATABASE_URL` points to it, starts Ollama (a running instance, a native install, or the Docker service, starting Docker Desktop if needed) and pulls the answer model if missing, then launches web, API, MCP and, when `ENABLE_ACQUISITION_JOBS=true`, the acquisition worker. It waits until everything answers and prints the URLs and status; **Ctrl+C** stops everything it started (including uvicorn's reload child on Windows).

```powershell
python run.py            # everything
python run.py --open     # also open the browser when ready
python run.py --restart  # Windows: stop old GovCopilot processes holding 3000/3001/8000
python run.py --help     # --no-ollama, --no-worker, --stop-ollama, --setup
```

| Service | Local address |
| --- | --- |
| 🌐 Web application | http://127.0.0.1:3000 |
| 📖 Project documentation: system design, architecture and features | http://127.0.0.1:3000/docs |
| 💬 Policy Q&A | http://127.0.0.1:3000/ask |
| 📥 Source acquisition workspace | http://127.0.0.1:3000/sources |
| 🧪 Developer API reference (Swagger) | http://127.0.0.1:8000/docs |
| ❤️ Process liveness | http://127.0.0.1:8000/health |
| 🩺 Dependency diagnostics | http://127.0.0.1:8000/api/health |
| ✅ Readiness | http://127.0.0.1:8000/api/ready |
| 🔌 MCP Streamable HTTP endpoint | http://127.0.0.1:3001/mcp |

Use an MCP client for `/mcp`; a browser GET is not a connectivity test. The minimal stack can start with degraded model status. `/api/ready` returns 503 until the database, MCP, and required models are ready. Check the corpus separately with `npm.cmd run corpus:status`.

Run services separately with `npm.cmd run dev:web`, `npm.cmd run dev:api`, or `npm.cmd run dev:mcp`.

## Enable local AI and hybrid retrieval

After setup, start Docker Desktop/Engine:

```powershell
npm.cmd run infra:up
npm.cmd run models:pull
```

This starts PostgreSQL/pgvector, Redis, and Ollama, then downloads `qwen2.5:3b` and `bge-m3`. Downloads can take time and consume several GB. If native Ollama already uses port 11434, start only `db`/`redis` with `docker compose up -d db redis`, keep native Ollama running, and pull the models there:

```sh
ollama pull qwen2.5:3b
ollama pull bge-m3
```

Stop development processes and edit the root `.env`, substituting passwords generated there by setup:

```dotenv
DATABASE_URL=postgresql+psycopg://govcopilot:<POSTGRES_PASSWORD>@127.0.0.1:5432/govcopilot
ENABLE_EMBEDDINGS=true
REDIS_URL=redis://:<REDIS_PASSWORD>@127.0.0.1:6379/0
```

```powershell
npm.cmd run db:migrate
npm.cmd run dev
```

Prepare PDFs and run ingestion as below. Switching databases does not copy the old corpus. Pin `EMBEDDING_MODEL_REVISION` to the actual Ollama model digest, run `npm run index:build`, then explicitly `npm run index:activate -- --index-id ID`. The active profile must match the configured backend, revision, dimensions and preprocessing. Each changed profile builds a separate vector space; old vectors are retained. See the [Phase 1 runbook](docs/guideline/phase1-runbook.md). Ollama generation also works with SQLite lexical retrieval while `ENABLE_EMBEDDINGS=false`.

## Prepare and index source documents

The repository includes source metadata, golden questions, and hash-pinned extraction JSON files. **Original government PDFs are excluded from Git.** A fresh clone needs its PDFs restored before ingestion or original-page viewing. Review notes include AI-assisted extraction checks and identify remaining domain/legal review; an `approved` register value alone does not prove that review.

1. **Existing sources:** for existing rows in `data/source_register.csv`, obtain PDFs from the recorded official URLs, save them in `data/raw/` using the exact `local_filename`, and verify SHA-256. Preserve pinned extraction JSON files unless deliberately correcting and reviewing them.
2. **New sources:** record a unique `source_id`, original title, agency, official HTTPS landing page, exact linked PDF URL, local filename, and SHA-256. Supported government object-storage URLs must be linked by an allowed publisher page. Give each distinct edition a new ID.
3. **Review:** inspect provenance, original PDF, and extracted text. Set `verification_status` to `verified` or `approved` only after the required human review. Other statuses are skipped.
4. **Pin reviewed text:** for OCR/corrected text, pin `reviewed_text_file` (relative to `data/`) and `reviewed_text_sha256`. Its report must match the PDF hash/filename and cover every page. Partial/preview artifacts cannot be indexed.
5. **Index and check readiness:**

   ```powershell
   npm.cmd run ingest
   npm.cmd run corpus:status
   ```

Calculate a checksum with:

```powershell
Get-FileHash -LiteralPath .\data\raw\document.pdf -Algorithm SHA256
```

Ingestion validates paths and hashes. Scanned/damaged native text needs a reviewed extraction artifact; `ingest` does not automatically run OCR. Re-ingestion also reconciles removals/de-approvals, so keep the register complete for the corpus you intend to retain. See the [verified Q&A runbook](docs/guideline/verified-qa.md).

## Source collection and OCR

<details>
<summary><b>🧰 Standalone tools</b></summary>

<br>

Collection/extraction can run without the app, database, or models:

```powershell
docker compose --profile tools build tools
docker compose --profile tools run --rm --no-deps tools python -m services.ingestion.acquire discover --site cabinet --max-pages 3
```

Use `--site mopa` for MoPA. Discovery records candidates and publisher snapshots; downloads require the exact landing-page/PDF pair. See the [source pipeline runbook](docs/guideline/source-pipeline.md) for download commands, source restrictions, limits, and review steps.

For a PDF in `data/raw/`, replace `document.pdf` below with its actual filename:

```powershell
docker compose --profile tools run --rm --no-deps tools python -m services.ingestion.ocr_pipeline /app/data/raw/document.pdf --language bn --ocr auto --workers 4 --output-dir /app/data/processed
```

OCR modes are `off`, `auto`, and `always`. Outputs include JSON, page JSONL, and readable text. OCR output normally exits with code **2** to signal required review; the report is still written. Full reports need review and hash pinning before ingestion. Native execution uses `node scripts/python.mjs -m services.ingestion.ocr_pipeline` with the same flags and requires Tesseract plus `ben`/`eng` language data.

</details>

<details>
<summary><b>⚙️ Background acquisition</b></summary>

<br>

After migrations, set `ENABLE_ACQUISITION_JOBS=true` in `.env`, restart API/MCP, and run a separate worker terminal:

```powershell
npm.cmd run acquisition:worker
```

Use `/sources` to queue discovery/downloads and inspect progress. For one iteration, use `npm.cmd run acquisition:once`. API, MCP, and worker must share the database and data directory. The worker never approves or indexes sources. Native worker OCR requires Tesseract. For a containerized app and OCR-capable worker:

```powershell
docker compose --profile app --profile acquisition up --build -d
docker compose --profile acquisition logs -f acquisition-worker
```

> [!IMPORTANT]
> Keep collection in one runtime at a time. A persistent runtime fence prevents Windows-native and Docker/Linux collectors from writing the same directory under incompatible OS locks. Follow the [acquisition runbook](docs/guideline/acquisition-jobs.md) before switching runtime.

</details>

## Run with Docker Compose

<details>
<summary><b>🐳 Show Docker Compose instructions</b></summary>

<br>

Run local setup first to generate `.env` and credentials. Stop host development processes to free ports 3000, 3001, and 8000; free 11434 if native Ollama is running. For dense retrieval, provision and activate a compatible versioned index, then set `ENABLE_EMBEDDINGS=true` before starting. Pass the pinned embedding profile to both Python services; see the [Phase 1 runbook](docs/guideline/phase1-runbook.md).

```powershell
docker compose --profile app up --build -d
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull bge-m3
docker compose --profile app logs -f api mcp web
```

Compose uses PostgreSQL and internal service addresses for API/MCP/Ollama/Redis. Migrations complete before API/MCP start. Its database is separate from the host's default SQLite database; `./data` is shared with Python containers. Restore PDFs, then index in this runtime:

```powershell
docker compose --profile app run --rm migrate python -m services.ingestion.embed_and_index
```

Regular API/MCP images exclude Tesseract; use tools/worker images for OCR and then index reviewed output. Stop the stack while retaining database/model volumes:

```powershell
docker compose --profile app down
```

Include `--profile acquisition` in the shutdown command if that profile is running. Published ports bind to localhost. Editing `POSTGRES_PASSWORD` does not update an existing database volume's password; follow the [backend setup checklist](docs/guideline/backend-setup-checklist.md).

</details>

## Deploy the demo with Neon, Groq and Render

<details>
<summary><b>☁️ Show hosted demo deployment steps</b></summary>

<br>

The demo uses the existing Vercel frontend, a Render Python service running FastAPI and a private MCP server, Neon Postgres, and Groq for answer generation. Ollama remains the default for local development. Hosted answers use the same evidence retrieval and citation validation as local answers. `ENABLE_EMBEDDINGS=false` uses PostgreSQL keyword retrieval without a local model dependency.

1. **Push** these changes to the Git branch Render will deploy. Keep `.env` out of Git.
2. **Create the Render service.** In Render, choose **New > Blueprint**, connect this repository, and select that branch. Use the root `render.yaml`; do not set the root directory to `apps/api`. The Blueprint selects the **Free** service plan and attaches no persistent disk. If creating the service manually, choose **Web Service > Python > Free**.
3. **Supply secrets.** Provide `DATABASE_URL` (the Neon pooled URL with `sslmode=require`), `GROQ_API_KEY` and `AUDIT_ANCHOR_SEED` from the gitignored `.env.render` file when prompted. The seed copies the saved local audit anchor into the service when its anchor file is absent. It never overwrites an existing anchor. The Blueprint configures the other demo settings. If `.env.render` is unavailable, use your two backend credentials and base64 encode the existing audit-anchor file for the seed. Use `e30=` (an empty anchor map) only for a new database with no audit events. `GROQ_MODEL` is configurable; confirm the selected model in Groq's live catalog.
4. **Startup.** On startup, `services.ops.hosted_demo` runs Alembic against the direct Neon endpoint, restores approved PDFs only when their SHA-256 matches the register, and indexes the reviewed corpus. `DIRECT_DATABASE_URL` can override the direct migration URL. The service starts the API on Render's `PORT` and MCP on loopback. Source PDFs are restored after filesystem resets. Acquisition remains disabled.
5. **Check readiness.** Open `https://YOUR-SERVICE.onrender.com/api/ready`. It must return HTTP 200 with database, MCP and the answer provider ready. Redis is optional. The legacy health field `dependencies.ollama` identifies Groq with `provider: "groq"`.
6. **Configure Vercel.** In the Vercel project's environment settings, set `WEB_UI_ONLY=false`, `API_URL=https://YOUR-SERVICE.onrender.com` (without `/api`) and `API_DOCS_URL=https://YOUR-SERVICE.onrender.com/docs`. Rebuild/redeploy Vercel; the API rewrite destination is fixed at build time. Database and Groq secrets belong only on the Python backend.
7. **Verify end to end.** Check the deployed frontend's `/api/ready` and `/api/documents`, ask a Bangla question about an indexed policy, inspect its citation and open the stored PDF. An unrelated question must return `not_found`.

> [!WARNING]
> Render Free sleeps after 15 minutes without inbound traffic. Allow time for the service to wake, restore the PDFs and finish startup before presenting; open `/api/ready` beforehand and wait for HTTP 200. This is hosted demo access, not guaranteed always-on hosting. Neon retains the indexed documents, passages and audit events, but Render's local PDF cache and latest audit-anchor updates are lost on restarts, redeploys and spin-down. The saved anchor seed is restored; latest-tail deletion detection across those resets is not durable on this free setup. Use persistent external anchor storage or a paid disk before relying on that audit guarantee. See [Render Free limitations](https://render.com/docs/free).

The existing authentication and workflow placeholders remain unfinished. This deployment is a public-document demo, not an authenticated government service. Neon Realtime is not used by the current request/response Q&A workflow. Enabling it requires Neon account authorization and separate live-query integration; a Postgres connection string alone cannot provision that service.

For a final-round model served through Ollama, set `ANSWER_PROVIDER=ollama`, `OLLAMA_BASE_URL` to its reachable inference endpoint and `OLLAMA_MODEL` to the deployed model name. Re-enable BGE-M3 only when that embedding endpoint is available and reindex if the embedding model or dimensions change.

</details>

## Configuration

See `.env.example` for baseline values. Setup preserves existing `.env` settings; review new options when updating. Never commit `.env` or passwords.

<details>
<summary><b>🔧 Show all configuration variables</b></summary>

<br>

| Variable | Default / purpose |
| --- | --- |
| `DATABASE_URL` | `sqlite:///data/local/govcopilot.db`; use PostgreSQL for pgvector/full-text search |
| `DATABASE_CONNECT_TIMEOUT_SECONDS` | `10`; allows time for a remote database connection |
| `ANSWER_PROVIDER` | `ollama` (local) or `groq` (hosted demo) |
| `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_TIMEOUT_SECONDS` | Backend-only key; `qwen/qwen3.8-27b`; `45` seconds |
| `MCP_URL` | `http://127.0.0.1:3001/mcp` |
| `MCP_HOST`, `MCP_PORT` | `127.0.0.1`, `3001` for host development |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | `http://127.0.0.1:11434`, `qwen2.5:3b` |
| `OLLAMA_TIMEOUT_SECONDS` | `160`; bounded model-request timeout |
| `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` | `bge-m3`, `1024` |
| `ENABLE_EMBEDDINGS` | `false`; opt in after pulling the model |
| `EMBEDDING_BACKEND`, `EMBEDDING_MODEL_REVISION` | `ollama` or `sentence_transformers`; pin the artifact revision before building a versioned index |
| `ENABLE_RERANKER`, `RERANKER_REVISION` | Disabled by default; explicitly provision a pinned candidate before comparison |
| `ANSWER_REPAIR_ENABLED`, `ANSWER_TIME_BUDGET_SECONDS` | Optional one repair inside the original generation budget |
| `REDIS_URL` | Optional connection; include the generated password for Docker Redis |
| `POSTGRES_PASSWORD`, `REDIS_PASSWORD` | Generated when absent/empty; required by Compose infrastructure |
| `CORS_ORIGINS` | JSON list of allowed local web origins |
| `API_ALLOWED_HOSTS`, `MCP_ALLOWED_HOSTS` | Trusted hosts; MCP also rejects browser origins |
| `API_MAX_BODY_BYTES`, `ASK_MAX_CONCURRENT` | `262144` (256 KiB), `2` in-flight questions per API process |
| `ENABLE_ACQUISITION_JOBS` | `false`; opt-in source acquisition |
| `ACQUISITION_MAX_PENDING`, `ACQUISITION_MAX_DAILY` | `100` pending, `500` admissions per 24 hours |
| `AUDIT_ANCHOR_FILE` | `data/local/audit-anchor.json`; latest-event anchor outside the database |
| `API_URL` | Next.js proxy destination; host default `http://127.0.0.1:8000`, Compose `http://api:8000` |

</details>

Python settings live in `services/common/config.py`. `API_URL` belongs to the Next.js process/build environment; set it there when overriding outside Compose.

## API and MCP interface

### HTTP API

| Method | Endpoint | Purpose |
| :---: | --- | --- |
| `GET` | `/health` | Process liveness |
| `GET` | `/api/health`, `/api/ready` | Dependencies and readiness |
| `GET` | `/api/mcp/tools` | MCP tool discovery |
| `GET` | `/api/documents` | Indexed sources |
| `GET` | `/api/documents/{id}` | Metadata, hashes, page coverage |
| `GET` | `/api/documents/{id}/pages/{page}` | Indexed excerpts from an original page |
| `GET` | `/api/documents/{id}/pdf` | Stored, hash-verified PDF |
| `GET` | `/api/search?q=...` | Retrieval; optional `top_k` and `document_id` |
| `POST` | `/api/ask` | Cited Q&A |
| `POST` | `/api/pii/redact` | Regex masking preview |
| `GET` | `/api/audit/verify` | Audit-chain/anchor verification |
| `GET` / `POST` | `/api/acquisition/jobs` | List/request jobs |
| `GET` | `/api/acquisition/jobs/{id}` | Job progress/result |
| `POST` | `/api/acquisition/jobs/{id}/cancel` | Cancel a queued job |

Example body for `POST http://127.0.0.1:8000/api/ask` (also available in the API's Swagger reference at `http://127.0.0.1:8000/docs`):

```json
{
  "question": "What does the indexed training policy say about eligibility?",
  "language": "en",
  "top_k": 5,
  "document_id": null
}
```

Use `"bn"` for Bangla answers. Responses contain `status`, `answer`, `evidence`, `citations`, `warnings`, `trace`, and `trace_id`. Errors use an `error` object with a message and trace ID; responses carry `X-Trace-Id`.

### MCP server

| Group | Registered tools |
| --- | --- |
| **Status/retrieval** | `system_status`, `search_laws`, `get_passage`, `list_documents` |
| **Source evidence** | `get_document_metadata`, `get_document_page` |
| **PII/audit** | `detect_pii`, `redact_text`, `verify_audit_chain` |
| **Acquisition** | `request_source_acquisition`, `list_source_acquisitions`, `get_source_acquisition`, `cancel_source_acquisition` |

MCP also exposes `passage://{chunk_id}` and the `legal_answer` prompt. Acquisition tools are feature-gated and excluded from the Q&A graph's tool policy. Tools use bounded document/source inputs rather than arbitrary filesystem access or general-purpose URL fetching.

Default transport is **Streamable HTTP** at `http://127.0.0.1:3001/mcp`. For a client that launches a stdio subprocess, run from the repository root:

```sh
node scripts/python.mjs -m services.mcp_server.server --stdio
```

See [API details](docs/api.md) and [API examples](docs/guideline/api-examples.md).

## Checks and evaluation

After dependency installation:

```powershell
npm.cmd test
npm.cmd run test --workspace @govcopilot/web
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
npm.cmd run test:server --workspace @govcopilot/web
```

Root `npm test` runs Python tests; web regressions run separately. Server tests require the production build. Backend checks use isolated databases and synthetic fixtures to cover MCP round trips, guardrails, ingestion, OCR, acquisition/recovery, PII, and audit tampering. Some platform, OCR-data, PostgreSQL, and cross-runtime tests require extra setup and may skip with a reason. CI checks Python 3.11/3.13, real PostgreSQL integration and OCR, frontend lint/typecheck/regressions/production server tests, release automation, workflow syntax, Compose configuration, and all Docker targets. Successful CI for a merged `dev` -> `main` PR publishes sequential `GovCopilot V1`, `V2`, etc. releases and versioned API/web/OCR images to GHCR. See [releases, published-image setup and recovery](docs/guideline/releases.md).

Docker backend checks:

```powershell
docker compose --profile test build test
docker compose --profile test run --rm --no-deps test
```

With services running and the intended corpus indexed:

```powershell
npm.cmd run smoke
npm.cmd run corpus:status
npm.cmd run demo:check
npm.cmd run eval:snapshot
npm.cmd run eval:retrieval
npm.cmd run eval:answers
```

Evaluation uses `eval/golden_qa.jsonl` and a corpus lock containing PDF hashes, extraction hashes, embedding configuration, and page coverage. It rejects stale versions and writes reports under `eval/results/`. Metrics include expected-page recall, citation integrity, abstention, failures, and latency. They do not establish semantic/legal correctness. Recreate the snapshot and rerun after corpus changes; review answers with a domain reviewer.

See the [evaluation report](docs/eval-report.md), [demo runbook](docs/demo-script.md), and [pilot acceptance checklist](docs/product/pilot-scope-bn.md). Historical metrics apply only to their recorded model, corpus, and review conditions.

## Security and limitations

> [!CAUTION]
> This is a localhost development/pilot stack. Authentication, RBAC, per-document authorization, and officer approvals are not implemented.

- Host/CORS checks, web security headers, request limits, bounded extraction, non-root Python containers, and generated database/Redis passwords provide development safeguards. Production deployment and operational controls remain.
- Document/model inputs are untrusted. Quote matching and lexical grounding heuristics do not prove legal correctness, entailment, or complete coverage.
- PII masking is a synthetic-text regex preview. It does not validate IDs, detect all sensitive entities, redact PDFs, or provide a secure vault.
- Audit events omit submitted text and extracted PII. The local latest-event file detects some database-only tampering; it is not an independent trust anchor.
- OCR, layout, stamp/signature, and script diagnostics are heuristic and need review. AI-assisted extraction review does not constitute domain/legal approval.
- CPU generation can be slow. Missing/timed-out models preserve retrieved evidence with an explicit unavailable status.

Keep credentials, private documents, and generated databases out of commits. See the [PII policy](docs/pii-policy.md) and [implementation guide](docs/guideline/README.md).

## Future updates

The [ordered roadmap](docs/status/roadmap.md) is the working backlog. These are planned priorities rather than release-date commitments.

| Priority | Update | Intended outcome |
| :---: | --- | --- |
| 🟢 Near term | Domain-reviewed corpus and end-to-end acceptance | Reproducible PDF → index → MCP → local answer verification and officer feedback |
| 🟢 Near term | Retrieval and Bengali OCR quality | Broader reviewed labels, better reading order/layout, evaluated reranking, measured answer quality |
| 🟢 Near term | Evidence-linked summaries | Reviewable Bangla/English simplified drafts with references |
| 🟢 Near term | Authentication/authorization | Identity, role/resource permissions, controlled document access |
| 🟡 Next | PolicyDiff | Compare verified editions with changes and both page references |
| 🟡 Next | ActionDesk | Cited checklists/memos, durable review state, human approvals, audit |
| 🟡 Next | Production operations | HTTPS, secrets, monitoring, backup/restore, load tests, deployment hardening |
| 🟡 Next | More sources and refresh workflows | Publisher adapters, pagination fixtures, scheduled collection, version changes |
| 🔵 Later | PII vault and full RTI workflow | Secure storage, PDF redaction, reviewer approval, sourced deadline rules |
| 🔵 Later | Durable agent workflows | Persistent checkpoints and bounded additional tool-driven workflows |
| 🟣 Research | Workload prediction | Appropriate historical data and staffing-review baselines |
| 🟣 Research | Legislative drafting support | Evidence-linked review-only drafts and conflict research with legal oversight |

## Development and documentation

Start feature/fix branches from `dev`, verify changes, and merge reviewed work back into `dev`. Release milestones merge into `main`. Follow the [development workflow](docs/guideline/development-workflow.md), retain the `apps/web`, `apps/api`, and shared `services/` structure, and preserve both lockfiles.

| Document | Purpose |
| --- | --- |
| [Implementation guide](docs/guideline/README.md) | Current stack, scope, and delivery decisions |
| [Architecture](docs/architecture.md) | Service boundaries and data flow |
| [Backend setup checklist](docs/guideline/backend-setup-checklist.md) | Migrations, credentials, worker, troubleshooting |
| [Source pipeline](docs/guideline/source-pipeline.md) | Collection, extraction, and review |
| [Verified Q&A](docs/guideline/verified-qa.md) | Corpus readiness, viewer, evaluation |
| [Acquisition jobs](docs/guideline/acquisition-jobs.md) | Retries, errors, runtime switching |
| [API examples](docs/guideline/api-examples.md) | Request/response and error contracts |
| [Current status](docs/status/README.md) | Evidence and outstanding limits |
| [Pilot scope](docs/product/pilot-scope-bn.md) | First officer task and acceptance criteria |
| [User validation](docs/product/user-validation-bn.md) | Pilot observations and feedback form |
| [Demo runbook](docs/demo-script.md) | Preflight and demonstration |
| [System design](docs/GovCopilot_System_Design.md) | Original architecture and longer-term vision |

Historical plans contain alternative stacks and features that are not all implemented. Use code, lockfiles, the implementation guide, and verification records to assess the running system.

## License

Copyright © 2026 **DU_Prompt&Pray Team**. All rights reserved.

The [DU_Prompt&Pray Team License](LICENSE) requires prior written team permission for use, modification, and redistribution. Public repository access does not grant those permissions.

Third-party libraries, models, and government publications remain subject to their own licenses and applicable terms. This project's license grants no rights to those materials and implies no government endorsement.

<br>

<p align="center">
  <sub>Built by the <b>DU_Prompt&amp;Pray Team</b> · Bangla-first, evidence-first.</sub>
</p>
