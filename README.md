# GovCopilot · Dhara / ধারা

Start with the [current implementation guide](docs/guideline/README.md),
[branch/commit workflow](docs/guideline/development-workflow.md), and
[project status/backlog](docs/status/README.md). Historical plans contain alternative
stacks; the implementation guide records the current choices.

A runnable local development baseline for the architecture in
[the system design](docs/GovCopilot_System_Design.md).
For the first officer pilot, use the [Bangla scope and acceptance checklist](docs/product/pilot-scope-bn.md),
[demo runbook](docs/demo-script.md), and `npm.cmd run demo:check` before rehearsal.
For document review, source viewing and measurable Q&A, follow the
[verified Q&A runbook (বাংলা)](docs/guideline/verified-qa.md).
For queued official-source discovery/download and optional OCR, see the
[background collection runbook (বাংলা)](docs/guideline/acquisition-jobs.md).

## Start on Windows

Node.js 20.9+ and [uv](https://docs.astral.sh/uv/) are required.
uv manages Python 3.11 in this workspace; you do not need the Windows Store
Python launcher. Docker Desktop is optional for the minimal development mode.

```powershell
cd D:\GovCopilot
npm.cmd ci
npm.cmd run setup
npm.cmd run dev
```

Setup preserves an existing `.env`, installs the locked Python dependencies in
`.venv`, and applies Alembic migrations. Use `npm.cmd` if PowerShell blocks
`npm.ps1`. Alternatively: `.\scripts\run.ps1 -Setup`.

- Frontend: http://127.0.0.1:3000
- Backend docs: http://127.0.0.1:8000/docs
- API liveness: http://127.0.0.1:8000/health
- Dependency status: http://127.0.0.1:8000/api/health
- MCP: http://127.0.0.1:3001/mcp (use an MCP client, not a browser GET)

`npm run dev` starts all three processes. Ctrl+C stops them.
Run individual services with `npm run dev:web`, `npm run dev:api`, or
`npm run dev:mcp`.

## Enable PostgreSQL, Redis, and local AI

Start Docker Desktop, then:

```powershell
npm.cmd run infra:up
npm.cmd run models:pull
```

The model pull downloads Qwen2.5 3B and BGE-M3, several GB in total.
The Ollama container supports CPU execution; GPU acceleration is not required.
If native Ollama is already running on port 11434, use it instead of starting
the Ollama container and run `ollama pull qwen2.5:3b` and `ollama pull bge-m3`.

For the system-design database, set the following in the root `.env`:

```dotenv
DATABASE_URL=postgresql+psycopg://govcopilot:<POSTGRES_PASSWORD>@127.0.0.1:5432/govcopilot
ENABLE_EMBEDDINGS=true
```

Use the `POSTGRES_PASSWORD` value from the same `.env` (`npm run setup` generates it).

Stop the development processes, run `npm run db:migrate`, and restart
`npm run dev`. Re-run ingestion after enabling embeddings. The schema uses
1024-dimensional BGE-M3 vectors; changing the model requires rebuilding the index.

The default `.env.example` uses SQLite and lexical retrieval so the basic
frontend/API/MCP stack starts without Docker or downloaded models. SQLite is a
small-corpus development fallback. PostgreSQL uses pgvector cosine search and
indexed `tsvector` keyword retrieval, combined through reciprocal rank fusion.

## Add real source documents

For bounded official-source discovery/download and page-text reports entirely in
Docker, follow the [collection/extraction runbook](docs/guideline/source-pipeline.md).
The collector writes a separate pending-review register; it never approves sources.

No official PDFs, invented legal facts, or sample legal answers are bundled.

1. Put manually inspected public PDF files inside `data/raw/`.
2. Complete `data/source_register.csv` using the original title, agency, exact
   HTTPS official `.gov.bd` landing URL, exact PDF URL, relative filename, and SHA-256.
   Publisher-linked PDFs on the narrowly allowed government object-storage prefixes
   are also supported; see the collection runbook.
3. Set `verification_status` to `verified` or `approved` only after human review.
   Other rows are skipped. Give each edition a separate source ID.
4. Run `npm.cmd run ingest`.

To calculate a checksum:

```powershell
Get-FileHash -LiteralPath .\data\raw\document.pdf -Algorithm SHA256
```

Ingestion checks paths and checksums, extracts selectable PDF text page by page,
chunks without crossing pages, optionally embeds through Ollama, and saves to
the configured database. Empty/scanned PDFs require OCR work before ingestion.
Re-ingesting unchanged content is idempotent. Source PDFs and local data are ignored.

## What works

- Next.js 16 App Router, React 19, TypeScript, Tailwind 4, ESLint, a shadcn-compatible
  component setup, and locally packaged Noto Sans Bengali.
- All planned frontend routes, live dependency cards, Q&A with source excerpts,
  a regex PII preview, and audit-chain verification.
- Document-scoped Q&A, validated citation cards, retrieval/answer timings and a
  PDF page viewer that verifies the stored source hash before serving it.
- Read-only corpus readiness and version-pinned API evaluation commands:
  `npm run corpus:status`, `npm run eval:snapshot`, `npm run eval:retrieval`,
  `npm run eval:answers`. Real-corpus quality still requires reviewed labels and runs.
- Default-off durable source-acquisition jobs, a Bengali `/sources` workspace,
  bounded retries/recovery, queued cancellation and optional OCR through a separate worker.
- FastAPI with validated contracts, CORS allowlist, request trace IDs, error
  envelopes, liveness/readiness endpoints, and OpenAPI.
- Official MCP SDK 2.3.0 server and client over Streamable HTTP, plus stdio mode.
- A LangGraph Q&A workflow that retrieves through MCP before local Ollama generation.
- Page citations validated against retrieved IDs and exact quotes. An empty corpus
  produces an explicit abstention without calling a model.
- SQLAlchemy, Alembic migrations, PostgreSQL/pgvector and SQLite development support.
- PDF ingestion, optional local Bengali/English OCR exports, Ollama embeddings,
  RRF retrieval, and metadata-only audit logs.
- Redis connectivity and optional ML dependencies prepared for later work.

## Scope still to implement

JWT/RBAC, complete RTI intake/approvals/deadline rules, legal compliance verdicts,
summarization, legal heading alignment, Bijoy conversion, scheduled crawlers,
PDF redaction, production PII recognition, durable agent checkpoints, additional background workflows,
and production deployment hardening remain future work. Their requirements are
retained in the design documents; empty implementation placeholders were removed.

The redaction preview recognizes email, BD mobile numbers, and NID/TIN/passport
candidates, including spaced/hyphenated numbers, Bangla/fullwidth digits and embedded
zero-width characters. Spans refer to the original text. It does not establish ID
validity or detect all names/addresses; human review is required.
The development audit chain has no external trust anchor. These local services
bind to localhost and are intended for synthetic/public development inputs.

Redis is optional. The opt-in acquisition worker uses the shared SQL database and data
volume; it never approves or indexes downloaded sources. Run migration `0003` before enabling it.
Cross-encoder reranking and Presidio are optional:
`uv sync --locked --extra ml`. This can download large dependencies and models;
the baseline does not enable them automatically.

## Checks

```powershell
npm.cmd test
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
# With the three local services running:
npm.cmd run smoke
```

Tests use isolated temporary databases and synthetic fixtures. They cover real HTTP
MCP round trips, the API-to-MCP path, no-source abstention, citation rejection,
Bangla/English retrieval, checksum/idempotence, PII masking, and audit tampering.
Lockfiles are `package-lock.json` and `uv.lock`.

## Full Docker mode

Collection/extraction tools can run independently, without starting models or the DB:

```powershell
docker compose --profile tools build tools
docker compose --profile tools run --rm --no-deps tools python -m services.ingestion.acquire discover --site cabinet --max-pages 3
docker compose --profile test build test
docker compose --profile test run --rm --no-deps test
```

Stop local development processes first to free ports 3000, 3001, and 8000.

```powershell
docker compose --profile app up --build -d
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull bge-m3
docker compose --profile app logs -f api mcp web
```

The migration service runs before API/MCP. Container services use PostgreSQL,
Redis, and Ollama via internal DNS; the host SQLite database is separate.
Run ingestion in this mode with:
`docker compose --profile app run --rm migrate python -m services.ingestion.embed_and_index`.
Set `ENABLE_EMBEDDINGS=true` in `.env` before recreating app containers for dense retrieval.

`docker compose --profile app down` stops the stack without deleting data volumes.
Ports are published only on localhost. Compose credentials are development-only.

See [architecture](docs/architecture.md), [API notes](docs/api.md), and
[the original plans](docs/GovCopilot_Execution_Plan.md). The repository retains
the system design's `apps/web`, `apps/api`, and shared `services/` structure;
the alternative frontend/backend layout in the later plan is not mixed in.
