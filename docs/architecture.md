# GovCopilot architecture

The [system design](GovCopilot_System_Design.md) describes the service boundaries and versioned storage.

```mermaid
flowchart LR
    Web[Next.js :3000] -->|same-origin /api proxy| API[FastAPI :8000]
    API --> Graph[LangGraph Q&A]
    Graph --> Client[MCP SDK client]
    Client -->|Streamable HTTP| MCP[MCP server :3001]
    MCP --> RAG[Hybrid retrieval]
    RAG --> DB[(PostgreSQL + pgvector)]
    RAG --> Emb[Ollama embeddings]
    Graph --> Gen[Generation + citation validation]
    Gen --> Ollama[Ollama :11434]
    Gen --> Groq[Optional hosted provider]
    MCP --> PII[Regex PII preview]
    MCP --> Audit[Metadata hash chain]
    Audit --> DB
    PDF[Verified PDF manifest] --> Ingest[Page extraction + chunking]
    Ingest --> DB
```

The development fallback uses SQLite, lexical token overlap, and optional cosine
similarity for small corpora. PostgreSQL uses indexed full-text search and pgvector;
RRF combines dense and lexical rankings. Queries do not bypass MCP. The gateway also handles session checks, document grants and version review. Indexed document/page metadata comes
through MCP; the API verifies a shared local PDF against that indexed hash before
serving it. Ingestion is an offline CLI.

`services/common` owns shared settings, contracts, database connections, and
models so API, MCP, and ingestion load the same environment and schema.
Alembic migrations live in `apps/api/alembic`. No startup code recreates tables.

The [access contract](guideline/access-contract.md) covers sessions and document permissions. Optional
local OCR exports run in the tools container; complete reviewed artifacts can be
indexed when their pinned hashes and PDF page coverage match. Human review remains required.
Redis is optional; the acquisition worker uses a durable SQL queue and a shared data lock.

The independent Docker `tools` profile runs bounded official-source collection and
page-text extraction without starting the application or models. It saves publisher
HTML/text snapshots, PDFs, extraction diagnostics and a separate pending-review CSV.
Only explicitly reviewed rows in `data/source_register.csv` are eligible for indexing.
The `test` profile runs backend checks against isolated synthetic fixtures.
See the [collection runbook](guideline/source-pipeline.md).

The Q&A workspace supports document-scoped questions, explicit citations, a local
source-page viewer and action timings. The evaluation CLI drives the same API/MCP
path and locks source/review hashes, embedding models and page coverage. It reports
retrieval/citation/abstention metrics, not automatic semantic/legal correctness.
See the [verified Q&A runbook](guideline/verified-qa.md).

Opt-in acquisition requests go API → MCP → SQL queue. A separate collector worker
performs network/extraction/OCR work outside request handlers and records job stages.
The supported collector CLI and worker share an OS lock to serialize candidate CSV
writes. Output stays pending human review. Publishing a version and activating a dense index are separate decisions.
See the [acquisition runbook](guideline/acquisition-jobs.md).
