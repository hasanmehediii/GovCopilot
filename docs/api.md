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
| GET | /api/search?q=... | Retrieved passages, provenance, retrieval mode |
| POST | /api/ask | LangGraph -> MCP retrieval -> Ollama -> citation validation |
| POST | /api/pii/redact | Synthetic-text development regex preview |
| GET | /api/audit/verify | Verify the persisted development hash chain |

Ask body: `{"question":"...","language":"bn","top_k":5}`.
Statuses: `grounded`, `not_found`, `model_unavailable`, `invalid_citations`.
A missing MCP/database returns 503. Missing answer model retains retrieved evidence.
A grounded response requires known chunk IDs and quotes present in those chunks;
this validates citation integrity, not legal correctness or full claim entailment.

Errors use `{"error":{"message":"...","trace_id":"..."}}`; validation errors
also contain field locations. Every response includes an `X-Trace-Id`.
No auth endpoints or officer-approval endpoints are implemented.

MCP endpoint: `http://127.0.0.1:3001/mcp`.
Tools: `system_status`, `search_laws`, `get_passage`, `list_documents`,
`detect_pii`, `redact_text`, `verify_audit_chain`.
Resource: `passage://{chunk_id}`. Prompt: `legal_answer`.
Stdio: `node scripts/python.mjs -m services.mcp_server.server --stdio`.

The code uses the official [MCP SDK v2 interface](https://py.sdk.modelcontextprotocol.io/get-started/first-steps/),
with both structured output and JSON text result support.
