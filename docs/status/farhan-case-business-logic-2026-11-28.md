# Farhan: case/application business logic — partial implementation

Date: 2026-11-28. Branch: `feat/farhan-case-business-logic`.
Starting commit: `32a659096df6e9436d4fa6f378b233ecb654b3f8` (PR #82 authentication merge).

## Investigation and existing implementation

Started with clean `dev`, fetched origin, confirmed the baseline and created the feature
branch. Issue #80's assignment/comments, `docs/guideline/access-contract.md`, backend
contract, development workflow, team allocation and roadmap were consulted. Inspected
`apps/api/app/security.py`, `apps/api/tests/test_auth.py`, shared models, existing API
schemas/routes, Alembic history and `services/mcp_server/audit.py`. The only discovered
`AGENTS.md` is scoped to `apps/web`; no frontend files are changed. Root `AGENT.md` is
project context, not an additional `AGENTS.md`.

Session/role/office/document access and authenticated dependencies already exist. Some
older overview text still calls identity/RBAC roadmap work; actual PR #82 code and the
access contract take precedence. There are no existing durable case tables, case routes,
case revision/review/idempotency stores, or verified policy-rule/amendment inputs.
The existing audit helper commits independently and cannot atomically commit a case
transition as required. No migration or security implementation has been changed.

## Delivered independent slice

| Area | Result |
| --- | --- |
| Phase A: workflow policy | Implemented pure office/role/author/reviewer/revision/state checks using the existing `Principal`/`AuthError`; durable API blocked |
| Phase B: synthetic fixtures | Complete, incomplete and contradictory applications with dates, Bangla purpose and attachment references; all expectations provisional |
| Phase B: evaluation | Four distinct outcomes, explicit predicates, raw/normalized/correction/source provenance, date boundaries and conservative amendment/version handling |
| Phase B: summary | Structured extractive summary from exactly the checklist results, without additional claims or model calls |
| Phase C: PolicyDiff | Explicit attested pairs support added/removed/changed/unchanged; references and rule-version mappings retained; case impact never inferred |
| Phase C: evidence | Deterministic evaluation-content serialization and SHA-256 only; durable revision-bound evidence export blocked |
| Phase C: ActionDesk | Durable notes, revisions, submit/return/review history and completion/export blocked by reviewed schema/audit integration |
| Phase D: handoff | Proposed API surface, ownership, atomicity requirements and missing HTTP acceptance tests documented |

### Files

- `services/cases/{contracts,evaluation,workflow,policy_diff,evidence}.py` and package
  initializer: independent domain implementation; no registered HTTP endpoints.
- `apps/api/tests/fixtures/synthetic_cases.py`: deterministic fictional applications,
  fictional rules and provisional expectations. No real people or government quotations.
- `apps/api/tests/test_case_business_logic.py`: domain workflow/evaluation/evidence tests.
- `docs/guideline/case-business-logic-handoff.md`: exact dependency and proposed API handoff.
- `docs/status/roadmap.md`: partial-task row; existing work/status entries preserved.
- This file: implementation/verification record.

## Verification

- Initial focused domain + existing auth run: **51 passed in 45.30s** (26 domain tests
  plus 25 existing auth tests).
- Final focused domain run after additional edge coverage: **31 passed in 0.52s**.
- `.venv/Scripts/ruff.exe check apps/api services eval`: **passed**.
- Full backend regression run: **464 passed, 16 skipped in 157.22s**. This run
  collected the initial 26 new domain tests; the five subsequently added edge cases
  are covered by the final 31-test focused run above. No test failed.
- `git diff --check`: **passed**. Separate trailing-whitespace inspection of all ten
  new files also passed (ordinary Git diff excludes untracked files).
- Skip-detail rerun of Docker-lock, schema-bridge, PostgreSQL, OCR and security tests:
  **23 passed, 16 skipped in 10.81s**. Skips: 3 opt-in Docker Desktop lock tests;
  5 separate historical schema/0004-bridge rehearsals; 3 tests needing an isolated
  `TEST_POSTGRES_URL`; 5 OCR/font tests needing Tesseract or Kohinoor Bangla.
- No configured Python static type-check command was identified in `pyproject.toml`.
  No dependency was added to introduce one.
- Frontend checks/browser tests were not run: no UI changes are part of this slice.

D11's actual meaning is reviewer reviewing their own draft: the domain test asserts
403 `own_draft_review`. D12's actual meaning is retrieving another office's case: the
domain lookup policy asserts 404 `case_not_found`. **Neither is yet an authenticated
HTTP acceptance test.** Existing auth tests still run against the current API.

## Blockers and acceptance limits

**Akram:** review the proposed durable case/revision/review/idempotency schema and
migration; permission integration; transaction-aware append in the existing audit
chain; external-anchor recovery semantics. The handoff names affected files and
required transaction/concurrency tests. There are no fake in-memory API stores or
best-effort audit substitutes. Creation revision and any state beyond `reviewed`
remain contract decisions. Durable duplicate-submit/review, exactly-one audit event,
rollback, HTTP missing/stale revision and immutable historical export are unverified.

**Nafisha:** supply reviewed rules, actual quotations/pages/hashes, effective dates,
amendment mappings and expected evaluation labels. The current comparison engine
accepts attestations but cannot authenticate reviewers or verify actual PDFs. Real
inputs must come from a server-owned approved registry, not arbitrary browser claims.

**Mehedi:** integrate UI only after the proposed case API is reviewed and implemented.
No new endpoint is available now; do not wire the proposed paths into ActionDesk yet.

**Sojib / acceptance:** no model behavior, retrieval-quality or case-data egress change
was made. Synthetic domain tests are not real-source, officer, staging or production
acceptance. No private application content or fabricated approval was used.

No commit, push, merge, deployment, environment, lockfile, security or migration change.
Work remains uncommitted on the dedicated feature branch for review.
