# API request, response and error examples

Updated: 2026-11-05 (Asia/Dhaka). Owner: Akram (backend). For: frontend work (`apps/web`).

Every example below is a **real response** captured on branch `fix/acquisition-review`
(based on `dev` `d9390de` plus PR #10). The API and MCP server ran against a temporary
SQLite database with one **synthetic** two-page PDF (`SYN-001`, `example.gov.bd` URLs,
not an official document). Embeddings were off and Ollama was not running. Long hashes
and IDs are shortened with `…`. Shapes marked *from code* could not be produced without
a local model or a running worker; they come from `services/common/contracts.py`,
`services/rag/generator.py` and `services/ingestion/worker.py`.

[`docs/api.md`](../api.md) lists every endpoint. The live OpenAPI schema is at
http://127.0.0.1:8000/docs. Before changing any request or response shape, backend (Akram),
AI (Sojib) and frontend (Farhan) agree on updated examples here first.

## Conventions

- The browser calls `/api/...` on the Next.js origin; `next.config.ts` forwards it to FastAPI.
- Every response has an `X-Trace-Id` header. Show it with errors so a bug report can be
  matched to the server log.
- Error envelope for every 4xx/5xx:

  ```json
  {"error": {"message": "Indexed document not found.", "trace_id": "b258ac01-…"}}
  ```

- 422 validation errors add `fields`, one entry per problem:

  ```json
  {
    "error": {
      "message": "Invalid request.",
      "trace_id": "42f5043c-…",
      "fields": [
        {"location": ["body", "question"], "message": "Value error, Question must not be blank."},
        {"location": ["body", "language"], "message": "Input should be 'bn' or 'en'"}
      ]
    }
  }
  ```

- `GET /api/ready` 503 also keeps a string `message`, naming what isn't ready, and adds
  the full health object as `error.health` (fixed in #17; before that, `message` was
  the object itself):

  ```json
  {"error": {"message": "Not ready: ollama.", "trace_id": "fe60f609-…", "health": {"status": "degraded", "...": "same as /api/health"}}}
  ```
- Requests the API refuses before any route runs (#25, #27), all with the same envelope:

  | Status | When | `message` |
  | --- | --- | --- |
  | 400 | `Host` is not in `API_ALLOWED_HOSTS` (default `127.0.0.1`, `localhost`, `[::1]`, `api`) | `Unknown host.` |
  | 403 | A browser sends `Sec-Fetch-Site` other than `same-origin` or `none`, i.e. another website (`cross-site`) or another localhost port (`same-site`) (#52) | `Cross-site requests are not allowed.` |
  | 413 | The body is larger than `API_MAX_BODY_BYTES` (default 256 KB) | `Request body is too large.` |

  The web app's own `/api` calls are same-origin and pass; scripts send no `Sec-Fetch-Site` and
  pass. Open the app as `127.0.0.1` or `localhost`; another host name needs `API_ALLOWED_HOSTS`
  in `.env` (in Docker keep `"api"` in the list).
- The read-only docs pages (`/docs`, `/redoc`, `/openapi.json`) are exempt from the
  `Sec-Fetch-Site` rule so the web app's "API docs" link opens (#60).
- A blank `q` on `/api/search` is a 422 validation error, not 503 (#60).
- Every API response also carries `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Content-Security-Policy: frame-ancestors 'none'` and `Referrer-Policy: no-referrer` (#52).
- Acquisition job timestamps (`created_at`, `updated_at`, `run_after`, `started_at`,
  `finished_at`) are **Unix seconds as floats**. Use `new Date(value * 1000)`.

## Status codes at a glance

| Endpoint | Success | Errors |
| --- | --- | --- |
| `GET /health` | 200 | none (process liveness only) |
| `GET /api/health` | 200 even when degraded | none |
| `GET /api/ready` | 200 | 503 with `error.health` |
| `GET /api/documents` | 200 | 503 MCP down |
| `GET /api/documents/{id}` | 200 | 404, 503 |
| `GET /api/documents/{id}/pages/{page}` | 200 | 404, 422 (page outside 1–1000), 503 |
| `GET /api/documents/{id}/pdf` | 200 `application/pdf` | 404, 409 snapshot missing/changed/invalid, 503 |
| `GET /api/search` | 200 | 422, 503 |
| `POST /api/ask` | 200 for all four answer statuses | 422, 429 too many questions in progress, 503 |
| `POST /api/pii/redact` | 200 | 422, 503 |
| `GET /api/audit/verify` | 200 (also when the chain is broken) | 503 |
| `GET /api/acquisition/jobs` | 200 | 422, 503 |
| `POST /api/acquisition/jobs` | 201 new job, 200 existing job | 409, 422, 429 (`queue_full`, `daily_limit`), 503 |
| `GET /api/acquisition/jobs/{id}` | 200 | 404, 503 |
| `POST /api/acquisition/jobs/{id}/cancel` | 200 (repeat cancel also 200) | 404, 409 job not queued, 503 |

## Health

`dependencies.database` is `ready` only when the schema is at the latest migration; otherwise it
is `migration_required` with `revision` and `expected` (run `npm run db:migrate`), and
`/api/ready` returns 503 (#60). The MCP entry reports the same for its own database.

`GET /api/health`. `status` is `ready` only when database, MCP and Ollama are all ready;
otherwise `degraded`. Redis is optional.

```json
{
  "status": "degraded",
  "service": "GovCopilot API",
  "version": "0.1.0",
  "dependencies": {
    "database": {"status": "ready", "driver": "sqlite"},
    "mcp": {
      "status": "ready",
      "database": "ready",
      "documents": 1,
      "chunks": 2,
      "retrieval": "lexical",
      "configuration": {
        "answer_model": "qwen2.5:3b",
        "embedding_model": "bge-m3",
        "embeddings_enabled": false,
        "embedding_dimensions": 1024
      }
    },
    "ollama": {"status": "unavailable", "detail": "Start Ollama and pull the configured models."},
    "redis": {"status": "unavailable", "required": false, "detail": "Optional for this baseline."}
  }
}
```

`dependencies.mcp` when MCP is not running (`reachable` is new in PR #10):

```json
{"status": "unavailable", "reachable": false, "detail": "Start the MCP server on port 3001."}
```

When MCP is running but its database query fails:

```json
{
  "status": "unavailable",
  "reachable": true,
  "detail": "MCP server is running, but its database query failed. Check the database."
}
```

`ollama` when the server runs but a model is missing: `{"status": "missing_models",
"models": [...], "missing": ["bge-m3"], "embedding_enabled": true}`.

## Documents and source viewer

`GET /api/documents`:

```json
{
  "documents": [
    {
      "id": "SYN-001",
      "title": "Synthetic Leave Guide (example only)",
      "agency": "Synthetic Example Agency",
      "official_url": "https://example.gov.bd/files/synthetic-leave-guide.pdf",
      "pdf_sha256": "e2d825a4…",
      "reviewed_text_sha256": null,
      "embedding_model": null,
      "indexed_pages": [1, 2]
    }
  ]
}
```

`GET /api/documents/SYN-001` returns the same object without the `documents` wrapper.
Unknown ID: 404 `"Indexed document not found."`

`GET /api/documents/SYN-001/pages/1`:

```json
{
  "document": {"id": "SYN-001", "title": "Synthetic Leave Guide (example only)", "...": "same fields as above"},
  "page": 1,
  "passages": [
    {
      "chunk_id": "17d9730e…",
      "text": "SYNTHETIC EXAMPLE - not an official document.\nLeave applications must be submitted to the section officer\nat least seven working days before the leave starts."
    }
  ]
}
```

A page with no indexed text: 404 `"Indexed source page not found."` Passages are indexed
excerpts, not a full page transcription; show the PDF for the original layout.

`GET /api/documents/SYN-001/pdf` returns the PDF bytes with these headers:

```text
content-type: application/pdf
content-disposition: inline; filename="source.pdf"
cache-control: private, no-store
x-content-type-options: nosniff
```

If the stored PDF changed after indexing (or is missing, too large or outside `data/raw`),
the response is 409:

```json
{"error": {"message": "Source snapshot changed since indexing. Review it again.", "trace_id": "603a88fe-…"}}
```

## Search

`GET /api/search?q=leave%20register&top_k=2`. Optional `document_id=SYN-001` limits the
search to one document. `q` is 1–4000 characters; `top_k` is 1–10.

```json
{
  "evidence": [
    {
      "chunk_id": "04e0ecf7…",
      "document_id": "SYN-001",
      "title": "Synthetic Leave Guide (example only)",
      "agency": "Synthetic Example Agency",
      "page": 2,
      "text": "SYNTHETIC EXAMPLE - not an official document.\nThe approving officer records the decision in the leave register\nand informs the applicant in writing.",
      "official_url": "https://example.gov.bd/files/synthetic-leave-guide.pdf",
      "score": 0.01639344262295082,
      "retrieval_methods": ["lexical"]
    }
  ],
  "mode": "lexical",
  "warnings": []
}
```

`mode` is `hybrid` when embeddings are on. If the embedding model fails, `mode` falls back
to `lexical` and `warnings` contains `"Embeddings unavailable; using lexical retrieval."`

## Ask

`POST /api/ask`:

```json
{"question": "How many days before leave must the application be submitted?", "language": "en", "top_k": 2, "document_id": null}
```

`language` is `bn` (default) or `en`; `top_k` 1–10 (default 5); `document_id` optional.
Every answer returns **200**. Use `status` to choose the UI state. When
`ASK_MAX_CONCURRENT` questions (default 2) are already being answered, the API returns
**429** `Too many questions in progress. Try again shortly.` (#27):

| `status` | Meaning | Show |
| --- | --- | --- |
| `grounded` | Model answered; every citation quote was found in a retrieved passage | Answer + citations |
| `not_found` | No passage matched (model not called, `evidence` empty), or passages were found but the model said they do not answer the question (`evidence` filled, no citations) | "Not found in the sources"; show `evidence` when present, never as an answer |
| `model_unavailable` | Passages found, local model unreachable | Evidence only, with the warning text |
| `invalid_citations` | Model output failed citation validation | Evidence only; don't show the answer as sourced |

A 503 is different: the **service** failed (MCP or database). Show it as an outage with
the trace ID, not as "not found".

`model_unavailable` (real):

```json
{
  "answer": "Local answer model unavailable. Retrieved source excerpts are shown below.",
  "status": "model_unavailable",
  "language": "en",
  "citations": [],
  "evidence": [
    {"chunk_id": "17d9730e…", "document_id": "SYN-001", "page": 1, "...": "same fields as search evidence"}
  ],
  "warnings": [],
  "trace_id": "97d51fcd-…",
  "trace": [
    {"action": "retrieve_via_mcp", "duration_ms": 11, "result_count": 2, "status": "lexical"},
    {"action": "answer_with_citations", "duration_ms": 2027, "result_count": 0, "status": "model_unavailable"}
  ]
}
```

`not_found` (real, `language: "bn"`):

```json
{
  "answer": "এই সংগ্রহে প্রাসঙ্গিক তথ্য পাওয়া যায়নি।",
  "status": "not_found",
  "language": "bn",
  "citations": [],
  "evidence": [],
  "warnings": [],
  "trace_id": "5da8a1bb-…",
  "trace": [
    {"action": "retrieve_via_mcp", "duration_ms": 24, "result_count": 0, "status": "lexical"},
    {"action": "answer_with_citations", "duration_ms": 0, "result_count": 0, "status": "not_found"}
  ]
}
```

With `language: "en"` the `not_found` answer is `"No relevant evidence was found in the
indexed documents."`

`grounded` (*from code*; the answer text and quote come from the model):

```json
{
  "answer": "…",
  "status": "grounded",
  "language": "en",
  "citations": [
    {
      "chunk_id": "17d9730e…",
      "title": "Synthetic Leave Guide (example only)",
      "page": 1,
      "quote": "at least seven working days before the leave starts",
      "official_url": "https://example.gov.bd/files/synthetic-leave-guide.pdf"
    }
  ],
  "evidence": ["…"],
  "warnings": [],
  "trace_id": "…",
  "trace": [
    {"action": "retrieve_via_mcp", "duration_ms": 0, "result_count": 2, "status": "lexical"},
    {"action": "answer_with_citations", "duration_ms": 0, "result_count": 1, "status": "grounded"}
  ]
}
```

`invalid_citations` (*from code*) has the same shape as `model_unavailable`, with the answer
`"The generated answer failed citation validation. Review the source excerpts."`

Errors: a blank question or an unsupported language gives 422 (see Conventions). MCP down:

```json
{"error": {"message": "Question workflow unavailable. Check MCP and database readiness.", "trace_id": "a17ad215-…"}}
```

## PII preview

`POST /api/pii/redact` with `{"text": "Synthetic: call 01712345678 or mail test@example.test"}`
(1–20000 characters; use synthetic text only):

```json
{
  "text": "Synthetic: call [BD_PHONE] or mail [EMAIL]",
  "spans": [
    {"start": 16, "end": 27, "entity": "BD_PHONE"},
    {"start": 36, "end": 53, "entity": "EMAIL"}
  ],
  "warning": "Regex preview only; human review required."
}
```

`spans` offsets refer to the original text (Python Unicode code-point indices).
Entities: `EMAIL`, `BD_PHONE`, `BD_NID_CANDIDATE`, `BD_TIN_CANDIDATE`,
`BD_PASSPORT_CANDIDATE`. Numeric candidates support horizontal spaces/hyphens,
Bangla/fullwidth digits and embedded zero-width formatting characters. NID candidates
have 10/13/17 digits, TIN candidates 12, and passport candidates 1–2 Latin letters plus
7 digits. Format recognition does not establish validity; human review remains required.

## Audit chain

`GET /api/audit/verify`:

```json
{"valid": true, "checked": 10, "head": "55be410c…", "anchored": true}
```

A broken chain is still 200: `{"valid": false, "checked": 1, "failed_event": 3}`, where
`checked` is the number of events verified before the failure (fixed in PR #10).

Since #26 the newest event is also recorded outside the database (`AUDIT_ANCHOR_FILE`,
default `data/local/audit-anchor.json`). `anchored` is false until the first event after
the upgrade. Extra failure results:

| `reason` | Meaning |
| --- | --- |
| `anchored_event_missing` | The newest recorded event is gone: recent events were deleted |
| `anchor_mismatch` | The recorded event was rewritten |
| `anchor_unreadable` | The anchor file is damaged; `checked` is 0 |
| `anchor_missing` | Events exist but no anchor records them: the anchor was deleted, or the database predates #26 (#50) |

Every anchor entry records the chain's first-event hash, so the same database written through
different `DATABASE_URL` spellings is checked across all of them. A missing anchor is never
re-created silently; after a reviewed reset run `npm run audit:reset-anchor` (refuses a broken
chain). `npm run audit:verify` prints the same result as this endpoint.

## Acquisition jobs

These endpoints need `ENABLE_ACQUISITION_JOBS=true` and a running worker to make progress.
The `/sources` page uses them.

`GET /api/acquisition/jobs?limit=5` (limit 1–100):

```json
{"ok": true, "enabled": true, "jobs": [], "active_count": 0, "max_pending": 100}
```

When the feature is off, the list still returns 200 with `"enabled": false` and no jobs;
every other acquisition endpoint returns 503 `acquisition_disabled`.

`POST /api/acquisition/jobs`, discovery:

```json
{"kind": "discover", "site": "cabinet", "max_pages": 1, "idempotency_key": "farhan-example-001"}
```

Response 201:

```json
{
  "ok": true,
  "created": true,
  "job": {
    "id": "a864a8f8-…",
    "kind": "discover",
    "site": "cabinet",
    "request": {
      "kind": "discover", "site": "cabinet", "max_pages": 1,
      "source_page_url": null, "pdf_url": null, "source_id": null, "run_ocr": false
    },
    "status": "queued",
    "stage": "queued",
    "attempts": 0,
    "max_attempts": 3,
    "created_at": 1793898219.54122,
    "updated_at": 1793898219.54122,
    "run_after": 1793898219.54122,
    "started_at": null,
    "finished_at": null,
    "error_code": null,
    "result": null
  }
}
```

Download body: `{"kind": "download", "site": "cabinet", "source_page_url": "<official detail
page>", "pdf_url": "<PDF linked from that page>", "source_id": "CAB-001", "run_ocr": false,
"idempotency_key": "..."}`. Take the URLs from a discovery result.

| Request | Result |
| --- | --- |
| Same `idempotency_key` and body again | 200, `"created": false`, same job |
| Same body, new key, while the job is active | 200, `"created": false`, same job |
| Same key, different body | 409 `idempotency_conflict` |
| URL outside the source policy | 422, `fields[0].message`: `"Value error, Publisher page is outside the selected official source."` |
| 100 active jobs already | 429 `queue_full` |
| `ACQUISITION_MAX_DAILY` jobs (default 500) created in the last 24 hours | 429 `daily_limit` |
| Feature off | 503 `acquisition_disabled` |

Generate one `idempotency_key` per user action (letters, digits, `_`, `-`; up to 128
characters) and reuse it for retries of that action.

`GET /api/acquisition/jobs/{id}` returns `{"ok": true, "job": {...}}`. Unknown ID: 404
`job_not_found`.

`POST /api/acquisition/jobs/{id}/cancel` on a queued job returns 200 with
`"status": "cancelled"`, `"stage": "cancelled"` and `finished_at` set. Cancelling again
also returns 200. A running or finished job gives 409 `job_not_queued`.

Job `status` values: `queued`, `running`, `succeeded` (discovery done), `needs_review`
(PDF downloaded, needs human review), `failed`, `cancelled`. While running, `stage` shows
progress: `discovering`, `fetching_publisher`, `downloading_pdf`, `extracting_text`, `ocr`;
`retry_wait` means queued for a retry. `error_code` values: `source_unavailable`,
`source_validation_failed`, `processing_failed`, `worker_interrupted`.

Finished `result` (*from code*). Discovery:

```json
{
  "candidates": ["…up to 200 candidate rows…"],
  "candidate_count": 26,
  "truncated": false,
  "visited_page_count": 29,
  "remaining_pages": 0,
  "requires_human_review": true
}
```

Download:

```json
{
  "source_id": "CAB-001",
  "filename": "…",
  "sha256": "…",
  "extraction_status": "needs_review",
  "page_count": 45,
  "verification_status": "pending_review",
  "requires_human_review": true
}
```

A downloaded PDF is never approved or indexed automatically.

## Differences from `apps/web/lib/api.ts`

The current TypeScript types still work; these fields exist in responses but not in the types:

- `Health.dependencies[*]`: `reachable`, `configuration`, `embedding_enabled`.
- `SourceDocument`: `embedding_model`.
- No acquisition job type is in `lib/api.ts`; `acquisition-workspace.tsx` defines its own.
