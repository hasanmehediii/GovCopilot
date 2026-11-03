# Background source acquisition plan

Date: 2026-11-04 (Asia/Dhaka). Branch: `feat/acquisition-jobs`.
Base: `dev` merge `76674fc` (verified Q&A workspace, pushed to origin).
Status: implemented and engineering-verified. See the
[verification report](acquisition-jobs-review-2026-11-04.md).

## User outcome

An operator can discover PDFs on a supported official archive, request a linked PDF
download, and follow queued/running/review-required/failed states without keeping
the HTTP request open for extraction. Collection never approves or indexes a source.

## Implementation

- Migration 0003: durable SQL queue, request idempotency, active-request deduplication,
  bounded attempts, stage/result/error timestamps and queued cancellation.
- Existing Cabinet/MoPA source rules and HTTP/extraction limits remain authoritative.
- One worker at a time holds an OS file lock on the shared data directory, preventing
  concurrent writes to the collector's candidate CSV. Locks release on process death;
  a replacement worker recovers interrupted running jobs under the same lock.
- Workers execute bounded retries, optional local OCR, and leave download results in
  `pending_review`. No source-register approvals or automatic indexing.
- Explicit default-off `ENABLE_ACQUISITION_JOBS` gate for mutating API/MCP calls and
  the worker. This is a localhost public/synthetic operator feature until auth/RBAC exists.
- MCP tools and API routes for queue/list/get/cancel; Bengali `/sources` operator UI
  shows stages and candidate links. The existing Q&A graph does not receive write tools.
- CLI worker and Docker worker profile reuse the locked OCR tools runtime.

## Verification

Use isolated synthetic HTTP/PDF fixtures. Cover source-policy validation, duplicate and
idempotency conflicts, worker serialization, restart recovery, bounded retries, cancellation,
pending-review isolation, migration preservation and actual API/MCP queue calls. Check the
real PostgreSQL path, backend lint, frontend lint/typecheck/build, Docker configuration and
desktop/mobile browser behaviour. Never turn synthetic test results into accuracy claims.

## Boundary

This slice is on-demand collection. Scheduled refresh, ETag/conditional downloads,
authenticated review, private documents and automatic publication remain follow-ups.
Multiple worker replicas require the same shared data filesystem and database.
