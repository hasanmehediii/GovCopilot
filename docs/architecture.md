# Development architecture

The folder layout follows section 5 of [the system design](GovCopilot_System_Design.md).

```mermaid
flowchart LR
    Web[Next.js :3000] -->|same-origin /api proxy| API[FastAPI :8000]
    API --> Graph[LangGraph Q&A]
    Graph --> Client[MCP SDK client]
    Client -->|Streamable HTTP| MCP[MCP server :3001]
    MCP --> RAG[Hybrid retrieval]
    RAG --> DB[(PostgreSQL + pgvector)]
    RAG --> Emb[Ollama embeddings]
    Graph --> Gen[Local generation + citation validation]
    Gen --> Ollama[Ollama :11434]
    MCP --> PII[Regex PII preview]
    MCP --> Audit[Metadata hash chain]
    Audit --> DB
    PDF[Verified PDF manifest] --> Ingest[Page extraction + chunking]
    Ingest --> DB
```

The development fallback uses SQLite, lexical token overlap, and optional cosine
similarity for small corpora. PostgreSQL uses indexed full-text search and pgvector;
RRF combines dense and lexical rankings. Queries do not bypass MCP. The gateway
only touches the database for health checks. Ingestion is an offline CLI.

`services/common` owns shared settings, contracts, database connections, and
models so API, MCP, and ingestion load the same environment and schema.
Alembic migrations live in `apps/api/alembic`. No startup code recreates tables.

The baseline exposes only implemented tools. RTI approval graphs, summarization,
legal heading alignment and production authorization remain future work. Optional
local OCR exports run in the tools container; ingesting reviewed OCR artifacts is
still a separate pending task.
Redis is reachable but not required by a background worker yet.

The independent Docker `tools` profile runs bounded official-source collection and
page-text extraction without starting the application or models. It saves publisher
HTML/text snapshots, PDFs, extraction diagnostics and a separate pending-review CSV.
Only explicitly reviewed rows in `data/source_register.csv` are eligible for indexing.
The `test` profile runs backend checks against isolated synthetic fixtures.
See the [collection runbook](guideline/source-pipeline.md).
