# Case business logic: implementation boundary and integration handoff

Date: 2026-11-28. Assignment: Issue #80 and Farhan's application/rules instructions.
Baseline: `origin/dev` at `32a659096df6e9436d4fa6f378b233ecb654b3f8`.

## What is available now

The new `services/cases/` package is an **unregistered domain library**, not a case
HTTP service. No route, model, migration, security dependency or existing API was changed.
It is not yet possible to save an ActionDesk note or retrieve a historical case revision.

| Module | Responsibility | Limits |
| --- | --- | --- |
| `contracts.py` | Immutable, extra-field-forbidden application, fact, attachment, source, rule, checklist and summary records | New internal schemas, not approved public HTTP contracts |
| `evaluation.py` | Explicit presence, strict equality, date limit, date-to-fact comparison and interpretation rules; structured summary of the same results | No policy extraction, LLM calls, actual source verification or decision approval |
| `workflow.py` | Office/role/author checks and transition validation on a supplied current snapshot | No database locking, persistence, revision increment, idempotency or audit writes |
| `policy_diff.py` | Compare an explicitly supplied provision pair; retain both source references and mapped rule versions | No automatic alignment or inference of case impact |
| `evidence.py` | Canonical JSON and SHA-256 of evaluation plus derived summary | Not a durable case export, signature, audit checkpoint or proof of approval |

### Input and evaluation semantics

`Application` has `id`, `synthetic`, `event_date`, `facts` and `attachments`; it does
not accept `office_id`. Each fact retains `raw`, optional `normalized`, attachment/page
and optional correction actor/reason. Correction actor and reason must be paired.
Attachment references and page bounds are validated. Dates in fact values are ISO
strings; booleans and integers are compared strictly, so `1` does not satisfy `true`.

Each rule has an identifier/version, fact identifier, operator, expected value or
comparison fact, applicability flag, optional inclusive effective interval and a source.
Sources retain document/version/SHA-256/page/section/quotation. A `reviewed` source
requires reviewer and review-reference fields. **This is an attestation schema, not
verification that the actor is authorized or that the PDF matches.** The eventual API
must load approved rules/mappings server-side; never trust caller-supplied approval flags.

| Outcome | Meaning |
| --- | --- |
| `satisfied` | Supplied explicit condition is met |
| `missing` | Supplied value is empty or fails the explicit condition |
| `insufficient_information` | A required fact/date is absent or a date is invalid |
| `review_required` | Applicability/version is ambiguous, interpretation is needed or a synthetic rule was supplied for a real application |

Multiple versions of one rule are conservatively sent to review; the evaluator does
not choose the newest rule. Outside-effective-interval rules also require review.
The calling rule-selection layer must supply the approved applicable subset. The
summary copies rule, source, outcome and reason from checklist results; it adds no facts
or legal conclusions. It is structured content, not the existing `/simplify` endpoint.

PolicyDiff reports `added`, `removed`, `changed` or `unchanged` for explicitly mapped
provisions using exact quotation comparison. Formatting changes can therefore count
as changes. Applicability is separate, and `case_impact` is always `not_evaluated`.
Mapped rule versions identify potential follow-up, not a case-specific conclusion.

## Synthetic fixtures and Nafisha's handoff

`apps/api/tests/fixtures/synthetic_cases.py` contains deterministic complete, incomplete
and contradictory fictional study applications. The contradiction is a study start
date after the end date. The incomplete example lacks admission confirmation and has
an empty purpose. Attachment names and hashes are **placeholders**, not existing PDFs.
All rules, quotations, reviewer-like test identities and expectations are explicitly
synthetic. No MOPA-001/MOPA-002 contents, amendment dates or human approval were invented.

Nafisha must supply approved source identifiers, hashes, version/page/section/quotation,
explicit rule predicates, effective/applicability decisions, provision mappings and
expected labels. Real-source acceptance is blocked until these are available. A
`review_required` outcome preserves uncertainty; it is not an officer decision.

## Akram's required review: durable schema and permissions

There are currently no case tables in `services/common/models.py` or case migrations.
The following is a **schema proposal for review**, not an implemented migration:

| Proposed entity | Required information and invariants |
| --- | --- |
| Case | Identifier, office from authenticated principal, immutable creator, current revision/state; office-scoped lookup |
| Case revision | Unique `(case_id, revision)`, immutable application/facts/checklist/summary/note snapshot, draft SHA-256, actor and timestamp |
| Review event | Case and exact revision reference, reviewer, decision, timestamp, optional correction rationale; earlier review never applies to a newer snapshot |
| Idempotent request | Unique actor/office/case/operation/key scope, canonical request fingerprint, first response/status and committed revision; conflicting body rejected |

Required affected integration points: `services/common/models.py`, Akram-reviewed
Alembic migration under `apps/api/alembic/versions/`, a case repository/service, API schema/router
registration and `services/mcp_server/audit.py`. Do not change the security dependency.
Use `require("officer", "reviewer")` from `apps/api/app/security.py`, followed by the
office/author/reviewer checks on **every** operation, including idempotent replay.

The domain helper does not prove session authentication. Its `Principal` must be
provided by the established dependency, never deserialized from a request. Auth-off's
development principal has no office and is rejected by the helper.

### Atomicity is a hard dependency

`apps/api/app/security.py::audit` is best effort. It delegates to
`services/mcp_server/audit.py::log_event`, which opens and commits its own session.
Calling either after a case commit cannot meet access-contract section 5.

Akram should review a transaction-aware append operation in the **existing** audit
system. It must use the same SQLAlchemy transaction as case/revision/idempotency
writes, retain the existing hash-chain locking discipline (including PostgreSQL
advisory locking / SQLite writer serialization), and roll everything back together on
failure. The external anchor is a separate file: its post-commit failure/recovery and
checkpoint semantics also require review. Do not create a parallel case audit chain.

Within that transaction: authorize the current office-scoped case; authorize any replay;
check the scoped key/fingerprint; return a committed identical replay before rejecting
its now-old revision; otherwise enforce compare-and-swap revision, persist the new
immutable snapshot, append exactly one metadata event and persist the first response.
Concurrent duplicates must serialize or hit a uniqueness constraint with safe retry.
No successful transition may survive a failed audit append.

Audit payload is limited to `actor`, `case_id`, `from`, `to`, `revision`, `draft_sha256`.
It must contain no note, quotation, application fact, request body or other case text.
Case text must not be sent to an external model without written egress approval.

### Contract decisions still needed

- The initial creation revision and how a revision is sent for a not-yet-existing case.
- Whether every state transition increments revision as well as note edits; every
  successful write must preserve its historical snapshot and stale-write protection.
- `reviewed` is the last state in access-contract section 5. There is no separate
  `completed` state or completion permission contract. Do not silently add one.
- Review/return decision body and note schemas; maximum sizes and retention policy.
- Evidence export permissions, immutable revision selection and audit/anchor envelope.

## Mehedi's API handoff: proposed surface, NOT registered endpoints

These paths are proposed for discussion only. Do not call them from the UI yet.
All write requests must carry `revision`; office/creator/reviewer identity is session-derived.
Successful responses should use the repository's established trace conventions;
errors must retain `{ "error": { "code", "message", "trace_id" } }`.

| Proposed method/path | Role and extra condition | Proposed request/result |
| --- | --- | --- |
| `POST /api/cases` | officer/reviewer with office | Initial revision convention TBD; application/note -> case snapshot |
| `GET /api/cases/{id}` | officer/reviewer, same office | Current snapshot |
| `PATCH /api/cases/{id}` | author, draft/returned | revision + changes -> new draft snapshot |
| `POST /api/cases/{id}/submit` | author, draft | revision + Idempotency-Key -> submitted snapshot |
| `POST /api/cases/{id}/return` | non-author reviewer, submitted | revision + reason -> returned snapshot |
| `POST /api/cases/{id}/review` | non-author reviewer, submitted | revision + decision + Idempotency-Key -> reviewed snapshot |
| `GET /api/cases/{id}/revisions/{revision}` | same-office case worker | Exact immutable historical snapshot |
| `GET /api/cases/{id}/revisions/{revision}/evidence` | permission review pending | Revision-bound evidence pack, not latest mutable data |

Illustrative submit body: `{"revision": 3}` with `Idempotency-Key: <unique-key>`.
Illustrative result, not a finalized schema:
`{"id":"case-example","state":"submitted","revision":4,"trace_id":"..."}`.
The example's revision increment is a proposal requiring the decision above.

Required errors: `401 unauthenticated`/`session_expired`, `403 forbidden`,
`403 own_draft_review`, `404 case_not_found`, `409 stale_revision`,
`409 idempotency_conflict`, and established request validation errors.
The domain helper's `invalid_transition` is a proposed 409 code, not yet an HTTP contract.
Missing revision must be rejected by the future request schema before any write.

## Required durable integration tests (blocked, not passing claims)

- Direct authenticated HTTP D11: reviewer reviews own draft -> 403 `own_draft_review`.
- Direct authenticated HTTP D12: office-A user GETs office-B case -> 404 `case_not_found`.
- Anonymous/expired/unauthorized sessions and request-supplied office rejection.
- Missing revision validation, stale concurrent edits and immutable historical retrieval.
- Duplicate and concurrent submit/review return the first result and one audit event;
  changed-body reuse returns `idempotency_conflict`.
- Forced audit/storage failure rolls back case, revision and idempotency writes together.
- Audit contains only allowed metadata and joins the existing valid chain/checkpoint.
- Correction creates a new revision; prior decision and exported evidence remain bound
  to the exact earlier revision after subsequent edits.

Current tests cover D11/D12 **domain policy only**, not these endpoint acceptance cases.
No durable HTTP, database concurrency, officer, source-PDF or staging acceptance is claimed.
