# GovCopilot / Dhara — project context for coding agents

This file is project documentation requested by the owner. The filename is
`AGENT.md` (singular); consult applicable `AGENTS.md` files separately for agent
instructions. Do not treat this document as evidence of government approval.

## Purpose and actual scope

Bangladesh public servants search a curated corpus of public policies and inspect
page-level evidence. PolicyLens is implemented. Government-grade case processing,
identity/RBAC, policy applicability decisions and approval workflows are roadmap
work, not shipped capabilities. See
[the production roadmap](docs/product/government-production-roadmap-bn.md).

## Architecture

```text
Next.js web -> same-origin /api rewrite -> FastAPI gateway
  -> LangGraph retrieve_via_mcp -> MCP SDK client -> private MCP server
  -> PostgreSQL full-text + optional versioned pgvector search / optional reranker
  -> bounded Groq or Ollama generation -> citation/number/claim validation
  -> answer, evidence, citations, diagnostic codes, trace and version identifiers

Approved register + hash-pinned PDF/reviewed text -> ingestion -> document chunks
Background SQL jobs -> separate acquisition/OCR worker -> pending review
```

The model does not browse the web for each question or train on the corpus.
Questions and excerpts go to Groq when `ANSWER_PROVIDER=groq`; do not describe
this deployment as offline or suitable for restricted records.

## Ownership of code

| Path | Responsibility |
| --- | --- |
| `apps/web` | Next.js UI, API transport, source viewer, locale and host/CSP checks |
| `apps/api/app` | FastAPI boundary, routes, LangGraph and MCP client |
| `services/common` | Settings, database engine, SQLAlchemy models and public contracts |
| `services/rag` | Search, embeddings, reranking, answer validation and diagnostics |
| `services/mcp_server` | Registered tools and metadata-only audit chain |
| `services/ingestion` | Source policy, review checks, chunking, indexing and SQL jobs |
| `services/ops` | Corpus restore, backup and demo service startup |
| `eval` | Versioned datasets, corpus locks, evaluations and review/release gates |
| `apps/api/alembic` | Schema migrations; never replace with ad hoc production SQL |

## Storage and hosting

Neon supplies Postgres. SQLAlchemy uses Psycopg 3 and preserves TLS connection
options. Document metadata and chunk text live in SQL; PDF bytes currently live
under `data/raw`. PDF viewing validates the stored path and SHA-256.

Render Free runs API and loopback-only MCP through `services.ops.hosted_demo`.
It sleeps and has ephemeral files; saved audit seeds do not make the latest
anchor updates durable across restarts. Vercel needs `WEB_UI_ONLY=false` and
`API_URL` at build time, then a redeploy. The database and model credentials
belong on the Python backend, never in `NEXT_PUBLIC_*` values.

## Development commands (repository root; PowerShell)

```powershell
npm.cmd ci
npm.cmd run setup
npm.cmd run db:migrate
npm.cmd run corpus:restore -- --download
npm.cmd run ingest
npm.cmd run dev
npm.cmd test
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
npm.cmd run test --workspace @govcopilot/web
```

Use `node scripts/python.mjs` to select the repository virtual environment.
Consult `package.json` and [the Phase 1 runbook](docs/guideline/phase1-runbook.md)
for benchmark/index commands. `eval/datasets/phase1-v3` holds candidate bilingual
labels and pending review; `eval/reports` holds actual measured comparisons.
Do not run concurrent Next.js builds against the same `.next` directory.

## Change boundaries and verification

- Preserve the four public answer statuses and existing required contract fields.
  New diagnostics/provenance fields are additive. Keep failure messages free of
  query text, model output, credentials and provider response bodies.
- No evidence means `not_found` without generation. Retrieval outages are service
  failures. Invalid citations never become a successful answer merely to pass a demo.
- Repair is opt-in, at most one additional model call, within the original time
  budget, and must repeat every grounding check against the same evidence.
- Build a separate embedding index for a model/revision/dimension change; validate
  the corpus and atomically activate it. Do not mix vector spaces or silently
  promote a candidate configuration based on an unreviewed benchmark.
- Never invent human review, government endorsement, benchmark results, or source
  approval. Candidate labels and provisional splits require recorded review.
- Test with isolated SQLite databases or isolated Postgres schemas. Do not migrate,
  purge or reindex the live Neon corpus as an incidental test. Preserve `.env`.
- Existing audit events exclude raw questions/PII. Keep independent anchor checks;
  never silently reset an existing chain to make verification succeed.
- Read `apps/web/AGENTS.md` and relevant installed Next.js guides before web edits.
  Follow the existing repository style and lockfiles. No unnecessary service rewrite.

## Evidence and acceptance

Unit tests, API/MCP integration, live model calls, retrieval benchmarks and human
answer review establish different facts. Report their scope separately. A valid
quote proves quote provenance, not the complete legal correctness of an answer.
Engineering completion does not imply the roadmap's human-reviewed release gate
has been achieved. Record missing model assets, permissions and reviewer sign-off.
