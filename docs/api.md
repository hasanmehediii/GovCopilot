# API baseline

The gateway listens on http://127.0.0.1:8000. Interactive contracts:
http://127.0.0.1:8000/docs. The frontend proxies `/api/*` to this gateway.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /health | Process liveness; does not require models or database |
| GET | /api/health | Database, MCP/corpus, Ollama/models, optional Redis status |
| GET | /api/ready | 503 until database, MCP, and required local models are ready |
| GET | /api/mcp/tools | Actual SDK tool discovery |
| GET | /api/documents | Indexed source metadata through MCP |
| GET | /api/documents/{id} | Public indexed metadata, PDF/review hashes and page coverage |
| GET | /api/documents/{id}/pages/{page} | Indexed excerpts for one original PDF page through MCP |
| GET | /api/documents/{id}/pdf | Bounded stored PDF; path and indexed SHA-256 verified |
| GET | /api/search?q=...&document_id=... | Retrieved passages, optional document filter, provenance and retrieval mode |
| POST | /api/ask | LangGraph -> MCP retrieval -> Ollama -> citation validation |
| POST | /api/pii/redact | Synthetic-text development regex preview |
| GET | /api/audit/verify | Verify the persisted development hash chain |
| GET | /api/acquisition/jobs?limit=20 | Feature state, recent jobs and active count |
| POST | /api/acquisition/jobs | Queue bounded discovery/download; no network work in this handler |
| GET | /api/acquisition/jobs/{id} | Durable stage, attempts, sanitized error and result |
| POST | /api/acquisition/jobs/{id}/cancel | Cancel queued jobs only |

Ask body: `{"question":"...","language":"bn","top_k":5,"document_id":null}`.
`document_id` is optional; an ID scopes retrieval throughout API/graph/MCP.
Whitespace-only questions and malformed document IDs return 422.
Statuses: `grounded`, `not_found`, `model_unavailable`, `invalid_citations`.
A missing MCP/database returns 503. Missing answer model retains retrieved evidence.
A grounded response requires known chunk IDs and quotes present in those chunks
after canonical Unicode and whitespace normalization;
this validates citation integrity, not legal correctness or full claim entailment.

Errors use `{"error":{"message":"...","trace_id":"..."}}`; validation errors
also contain field locations. Every response includes an `X-Trace-Id`.
No auth endpoints or officer-approval endpoints are implemented.

Q&A responses include a `trace` array with retrieval/answer action, duration in ms,
result count and status. No private model reasoning is exposed. Document responses
do not expose local filenames. A missing indexed document/page returns 404; a missing,
changed, oversized or outside-root source snapshot returns 409 with the normal error
envelope. PDF bytes have `private, no-store` and `nosniff` headers. Page excerpts are
not a full ordered page transcription; use the verified PDF for original layout.

MCP endpoint: `http://127.0.0.1:3001/mcp`.
Tools: `system_status`, `search_laws`, `get_passage`, `list_documents`,
`get_document_metadata`, `get_document_page`, `detect_pii`, `redact_text`,
`verify_audit_chain`. New metadata/page tools return `{"document":null}` or
`{"page":null}` for absent records; local paths/URLs are never tool inputs.
Operator acquisition tools are `request_source_acquisition`, `list_source_acquisitions`,
`get_source_acquisition` and `cancel_source_acquisition`. They are gated by
`ENABLE_ACQUISITION_JOBS` and are not added to the Q&A graph. Supported official URLs
are explicit acquisition inputs; arbitrary local paths and general URL fetching are unsupported.
Resource: `passage://{chunk_id}`. Prompt: `legal_answer`.
Stdio: `node scripts/python.mjs -m services.mcp_server.server --stdio`.

The code uses the official [MCP SDK v2 interface](https://py.sdk.modelcontextprotocol.io/get-started/first-steps/),
with both structured output and JSON text result support.

See the [verified Q&A runbook](guideline/verified-qa.md) for corpus readiness and
version-pinned API evaluation commands.
See the [acquisition runbook](guideline/acquisition-jobs.md) for job contracts, error
codes, worker setup and the default-off operator boundary.
See [API examples](guideline/api-examples.md) for real request, response and error bodies
for every endpoint, and the [backend setup checklist](guideline/backend-setup-checklist.md)
for setup, migration, worker and verification steps.
The [backend contract](guideline/backend-contract.md) lists the fields evaluation relies on
and which MCP tools the Q&A workflow may call.
