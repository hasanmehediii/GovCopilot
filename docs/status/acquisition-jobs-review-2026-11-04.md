# Background acquisition queue: implementation review

Date: 2026-11-04 (Asia/Dhaka). Branch: `feat/acquisition-jobs`.
Prior feature integrated: `7aa4f74` merged into `dev` by `76674fc` and pushed to origin.

## Delivered

- SQL migration `0003` adds acquisition jobs and durable idempotency aliases.
- Brief serialized admission/transition transactions prevent concurrent duplicate jobs
  and enforce the active queue limit in SQLite and PostgreSQL.
- A separate worker uses the existing Cabinet/MoPA collector, extraction and optional
  local OCR, with bounded retries and process-interruption recovery.
- A shared OS file lock serializes supported CLI/worker writers to the candidate CSV.
- Default-off operator gate, MCP/API queue/status/cancel tools, and Bengali `/sources`
  UI expose work without placing HTTP/OCR in the web request path.
- Completed downloads remain pending human review. Approved register and Q&A index are
  unchanged by acquisition jobs. The Q&A graph remains read-only.

## Verification

| Check | Actual evidence |
| --- | --- |
| Native Windows pytest and Ruff | 96 passed, 7 skipped; skips need native OCR/macOS font or a PostgreSQL test URL; lint passed |
| Docker test/tools image builds | Passed with locked dependencies and ben/eng OCR data |
| Full Docker suite, disposable pgvector PostgreSQL | **101 passed, 2 skipped**, 17.76 seconds; skips need macOS Kohinoor font |
| Real PostgreSQL queue concurrency | Four concurrent requests produce one job; all request keys replay its result |
| Migration checks | Existing document/chunk/audit preservation; queue downgrade/upgrade with stored request/job state |
| Docker backend Ruff and Compose configuration | Passed |
| Frontend ESLint, TypeScript, production build | Passed, including `/sources` |
| Headless Chrome | Discovery → candidate → queued download/native extraction → `needs_review`; confirmed no trusted indexing |
| Responsive review | Desktop and 390px mobile screenshots inspected; no horizontal page overflow |

Browser networking was replaced by explicit synthetic HTML/PDF fixtures; it exercised
the real API, HTTP MCP, SQL queue, worker, collector parsing and native extraction. No
government site was polled by these new tests and no source was approved. Native OCR
and real PostgreSQL dependencies were exercised in the Docker suite. Temporary browser
services and the isolated PostgreSQL container were stopped after testing.

## Limits and next dependency

Run migration `0003` on the intended runtime database before enabling the feature.
Production identity/access control, scheduled freshness checks, conditional downloads,
object storage, retention and distributed worker coordination remain future work.
All collector writers must share the same data filesystem and compatible OS locking
environment; do not mix Windows native writers and Linux Docker writers concurrently.

No runtime migration, live source acquisition, production deployment or source approval
was performed by this implementation task. Human review of the existing source
candidates and real-corpus evaluation are still required.

See the [operator runbook](../guideline/acquisition-jobs.md) and
[implementation plan](acquisition-jobs-plan.md).
