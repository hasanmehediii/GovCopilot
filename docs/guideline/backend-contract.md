# Backend contract for retrieval, evaluation and the Q&A workflow

Status: **Draft, waiting for Sojib's (Clear20-22) confirmation.** Date: 2026-11-06.
Owner: Akram (backend). Consumers: `eval/run.py`, `eval/golden_qa.jsonl`, the web UI
and the Q&A workflow in `apps/api/app/agents/`.

This page records what already exists in `dev`; it adds no new endpoints. Tests in
`apps/api/tests/test_backend_contract.py` fail when a field or tool rule below changes.

## Endpoints the evaluation uses

| Endpoint | Inputs | Output used |
| --- | --- | --- |
| `GET /api/documents` | none | `{"documents": [DocumentSummary]}` |
| `GET /api/search` | `q`, `top_k` (1–10, default 5), optional `document_id` | `SearchResult` |
| `POST /api/ask` | `AskRequest`: `question`, `language` (`bn`/`en`), `top_k`, optional `document_id` | `AskResponse` |

Models live in `services/common/contracts.py`; the eval imports them directly.
Request/response examples: [API examples](api-examples.md).

- **Document filter.** With `document_id`, every returned evidence item has that
  `document_id`; an unknown ID returns no evidence, not an error. `document_id` matches
  `^[A-Za-z0-9_-]{1,128}$`.
- **Source version.** `DocumentSummary` carries `pdf_sha256`, `reviewed_text_sha256`,
  `embedding_model` and `indexed_pages`. The eval builds its corpus lock from these
  four fields, so any re-ingestion or approval change is visible to it.
- **Answer status.** `AskResponse.status` is one of `grounded`, `not_found`,
  `model_unavailable`, `invalid_citations`. The eval treats each one differently, so a
  new status needs an eval change in the same PR.
- **Evidence and citations.** `Evidence`: `chunk_id`, `document_id`, `title`, `agency`,
  `page`, `text`, `official_url`, `score`, `retrieval_methods`. `Citation`: `chunk_id`,
  `title`, `page`, `quote`, `official_url`. `trace`: `action`, `duration_ms`,
  `result_count`, `status`.
- **Evidence location (additive, `postgres-simple-rrf-v3`).** `pdf_sha256` and
  `reviewed_text_sha256` name the exact document version. `section` is the numbered or
  appendix heading the passage sits under, carried over from earlier chunks or pages
  when the passage starts mid-section; `null` when the document has none. `quote` is a
  verbatim substring of `text` that best matches the question, kept together with a
  following "তবে"/"provided"-style exception; `null` when nothing matches.
- **Amended clauses.** `applicability` is `no_mapping`, `unresolved`, `superseded`,
  `amended` (a clause was inserted into the section) or `amending`. `editions` lists the
  other side of each recorded amendment (`relation`, `document_id`, `title`, `section`,
  `page`, `chunk_id`, `change`, `review_status`, `effective_on`). Only an `approved` (or `verified`) row of
  `data/amendment_map.csv` yields `superseded`/`amended`/`amending`; any other recorded
  relation, or one recorded against a different PDF version, is `unresolved`, and
  `SearchResult` then carries diagnostic `edition_unresolved` and a warning. `no_mapping`
  makes no claim that a clause is in force.
- **Both editions.** Without `document_id`, the other edition is returned right after the
  clause it pairs with (`retrieval_methods: ["edition_link"]`), so `evidence` can exceed
  `top_k` by those partners. With `document_id`, it is linked in `editions` but not
  returned. A partner outside the caller's document scope is neither returned nor named
  (diagnostic `edition_partner_restricted`). `versions.edition_map_sha256` identifies the
  map in use.
- **Errors.** Non-2xx responses use `{"error":{"message","trace_id"}}` plus the
  `X-Trace-Id` header. `503` means MCP, the database or the workflow is unavailable.

## MCP tool access

Every MCP tool is in exactly one group (`apps/api/app/agents/tool_policy.py`). A new
tool that is not classified fails the tests.

| Group | Tools | Who calls them |
| --- | --- | --- |
| Q&A workflow | `search_laws`, `get_passage`, `list_documents` | The Q&A graph, through `call_qa_tool`. Matches the allowlist in [agent-design.md](agent-design.md#tool-access-and-security) |
| Gateway only | `get_document_metadata`, `get_document_page`, `detect_pii`, `redact_text` | API routes on a user's direct request (document viewer, PII preview). Never chosen by the model |
| Operator only | `system_status`, `verify_audit_chain`, `request_source_acquisition`, `list_source_acquisitions`, `get_source_acquisition`, `cancel_source_acquisition` | Health checks, audit verification and source collection |

`call_qa_tool` raises `ToolNotAllowed` before contacting MCP for any tool outside the Q&A
group. All Q&A tools are read-only. Write, PII and audit tools stay out of the workflow.

## Changing the contract

- **Adding** an optional field or a new tool group entry: allowed. Update this page and
  the tool group in the same PR.
- **Renaming or removing** a field, changing a limit or an answer status: agree with
  Sojib first, update `eval/` and this page in the same PR, and tell Farhan if the UI
  reads it.
- Moving a tool into the Q&A group needs Sojib's and Akram's agreement, because it
  changes what a prompt-injected document could trigger.

## Open questions for Sojib

1. Does the evaluation need anything else from the API, for example the source
   register version or a per-evidence `embedding_model`?
2. The bounded agent will add trace actions (`search`, `read_passage`, `abstain`).
   Extending `TraceStep.action` is additive; is a free-form `detail` field needed too?
3. The agent design pins MCP tool schemas at startup. Should that check reuse
   `QA_TOOLS` from `tool_policy.py` as its list?
4. Is `list_documents` still needed by the agent, or can the Q&A group be
   `search_laws` and `get_passage` only?
