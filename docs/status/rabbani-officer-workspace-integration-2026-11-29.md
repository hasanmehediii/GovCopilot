# Rabbani officer workspace: backend handoff integration

Date: 2026-11-29. Owner: Rabbani (`RobBunny`). Status: implemented locally and fixture-tested; **not staging accepted**.

## Baseline and ownership

- Read [Issue #91](https://github.com/hasanmehediii/GovCopilot/issues/91), `WORK_ALLOCATION.md` (Rabbani items 1–4), the access/source-registry/document-versions/audit-events/backend contracts, the API implementations and access fixtures. PRs #86–#90 are present in `origin/dev` at `f9c9e43c455668676f24da9ce3f2ac6eceb02f53`.
- Clean local `dev` fast-forwarded by 12 commits. Latest `origin/dev` merged normally into `feat/rabbani-officer-workspace`, without conflicts, at `b9ea48be1c36693672ddcc4d49ab3746d1eacaeb`. This is the authorized synchronization merge, not an implementation commit.
- Prior officer implementation `1dc9bdca247e929bf5bb1a3dd5ea4d4cdd864b28` remains in history. Local and remote-tracking `feat/farhan-case-business-logic` remain at `3a78596b63783321dc7dd5b1ea9533d92527dbde`.
- No backend, security, migrations, dependencies, lockfiles or environment files changed. No indexing, model, worker or approval logic implemented in the frontend. No implementation commit, push or PR made.
- The earlier [foundation report](rabbani-officer-workspace-2026-11-29.md) records its historical contract blockers; this report supersedes those source/version/history blockers only.

## Delivered screens and behavior

### Authentication and permissions

Reused existing cookie login/logout, session provider, safe return-path validation, localized stable-code errors and protected-page wrapper. The updated source registry permits operator reads, so `/sources` now admits operators **read-only**; source-admin controls and acquisition/version-review panels are omitted for operators. `/audit` remains operator-only. Backend checks remain authoritative; no browser token storage or proxy authorization bypass added.

Consumed the delivered `apps/api/tests/fixtures/access/` responses unchanged: login-success, login-invalid, me, documents, page-success, out-of-scope, forbidden, unauthenticated and session-expired. These are normalized response fixtures, not staging credentials. Proxy tests verify response/status/cookie transport; backend authorization is tested separately.

### Registered sources and collection

`/sources` displays server records, provenance, collection method, allowed boundaries, relevance, document types, status and registry update actor/time. Source administrators can register/edit definitions and pause/resume, with native confirmations and server-result feedback. Mutation payloads omit server-maintained status/actor/timestamps. Editing has labelled fields, focus on entry and focus restoration on close. Loading, empty, request failure and permission errors remain distinct.

The acquisition selector uses **active registry records** and the selected collection method instead of Cabinet/MoPA options. Discovery accepts discovery sources; downloads accept discovery/external-publisher sources. No active applicable source disables submission. Operator-submitted sources explain the existing shell procedure; there is no invented upload API. Existing polling/backoff, idempotency keys and queued-only cancellation code are preserved.

### Document-version review

Source administrators see the pending queue, inspect all accessible versions of a document and compare selected metadata against another published/superseded edition. Full hashes, title, status, URLs, publisher/issuer, retrieval/supplied/review timestamps, permitted use, byte/page counts and stored-text availability are displayed as returned. `supplied_at` is a Unix timestamp, not a formatted date string.

Publish/reject require confirmation naming the document and full hash. Only pending versions offer these actions. Returned server decisions are displayed and versions are reloaded; failed decisions remain errors and trigger an authoritative reload. No UI-only approval is created. Publication explicitly **does not imply answer indexing**. Comparing content visually through exact PDFs is supported; semantic/legal amendment approval or automated text diff is not inferred from metadata.

### Shared source viewer and Ask

Pinned evidence and review selections request the exact version PDF and verify downloaded bytes against its SHA-256. There is no silent latest-PDF fallback. Review mode never requests unversioned indexed page text. Ordinary Ask page text is displayed only when its document digest matches the pinned evidence; otherwise a historical-text limitation replaces it. Existing page/section navigation, focus, Escape/close, blob cleanup and citations remain.

Related-edition navigation carries a digest when corresponding evidence supplies it. An edition link without such evidence has no digest in the current contract: the viewer clearly warns that the current accessible source is not a historical guarantee. Exact PDF byte verification is not represented as proof of indexing, applicability or approval.

### Operator history

`/audit` adds identifier-only event history, cursor pagination, page-size selection, newest-page reset and retry, while preserving the existing integrity check. It passes `next_before` back as `before`. Event id/type/time and an explicit identifier allowlist are rendered; arbitrary payload fields, nested content and case text are not dumped. Loading/error transitions hide stale event results. History, integrity and human approval are labelled as separate concepts.

## Integrated HTTP endpoints

All paths below include the browser's `/api` prefix; the existing same-origin rewrite and cookie transport are reused.

| Area | Endpoints | Access/behavior |
| --- | --- | --- |
| Existing sessions | `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` | Reused; stable unauthorized/forbidden/scope handling |
| Registry | `GET /api/sources` | source_admin/operator |
| Registry mutations | `PUT /api/sources/{id}`, `POST /api/sources/{id}/pause`, `POST /api/sources/{id}/resume` | source_admin; confirmation |
| Queue | `GET /api/versions/review?limit=500` | source_admin; bounded queue, no invented cursor |
| Editions | `GET /api/documents/{id}/versions` | Backend-scoped access; review UI source_admin |
| Review | `POST /api/documents/{id}/versions/{sha}/publish`, `POST /api/documents/{id}/versions/{sha}/reject` | Pending only; direct version response |
| Historical PDF | `GET /api/documents/{id}/versions/{sha}/pdf` | Exact SHA; backend scopes/status restrictions |
| History | `GET /api/audit/events?limit=50&before=...` | operator; exact returned cursor |
| Existing collection | `/api/acquisition/jobs` and existing job actions | Registry source IDs; existing job behavior retained |

## Verification evidence

Commands run from repository root unless noted. No dependency installation or application configuration edits were needed.

| Check | Result / boundary |
| --- | --- |
| `npm.cmd run lint --workspace @govcopilot/web` | Passed without warnings |
| `npm.cmd run typecheck --workspace @govcopilot/web` | Passed |
| `npm.cmd test --workspace @govcopilot/web` | 33 passed; includes five added fixture/registry/history/version-path/localization tests and prior regressions |
| `npm.cmd run test:server --workspace @govcopilot/web` | 10 passed; production build included; actual Next server against isolated synthetic upstream |
| `$env:WEB_TEST_MODE='development'; npm.cmd run test:server --workspace @govcopilot/web` | 9 passed, 1 skipped: simultaneous UI-only dev server shares a build lock; that scenario passed in production |
| `.venv\Scripts\python.exe -m pytest apps/api/tests/test_auth.py apps/api/tests/test_source_registry.py apps/api/tests/test_document_versions.py apps/api/tests/test_audit_events.py -q -p no:cacheprovider --basetemp .cache/rabbani-integration-api` | 59 passed in 91.36 seconds; existing focused backend tests, not live staging |
| `git diff --check` | Passed; final review also checks new files and excludes generated fixtures |

### Actual browser checks (synthetic upstream, real Next UI)

Passed: anonymous redirect; source-admin login; expired-session redirect preserving `/ask`; officer denied source administration; operator read-only sources and history access; registry listing/edit/save; pause confirmation cancellation and successful pause/resume; registry failure and empty result; review metadata comparison; exact pending/old PDFs; cancelled publication then successful publication; previous PDF still requested by its original hash after publication; injected publish/reject errors retaining pending state after reload; successful rejection; Ask citation opening a pinned PDF with viewer focus; cursor history first/older page; failed history clearing stale results and empty-history retry.

English and Bengali registry/review/history labels were exercised. Source editor heading focus and cancellation focus restoration were observed. Registry had no horizontal overflow at 1440px, 390px and 320px; review, audit and Ask/viewer were also checked at 320px. This is not a complete all-screen/all-width accessibility certification. Native PDF rendering on physical devices and screen-reader announcements were not accepted. Synthetic PDFs prove route/hash/blob handling, **not** approved document content or real source-page accuracy.

New automated tests cover real access-response fixture transport through the actual Next proxy, registry role/mutation contracts, pending/publication/conflict/rejection transitions, historical PDF headers and audit cursor/identifier boundaries against a synthetic upstream. The fixture upstream is not a replacement implementation of backend security. Browser workflow checks above were interactive acceptance checks; no new browser-testing dependency was added.

## Exact implementation file inventory

- Routes: `apps/web/app/sources/page.tsx`, `apps/web/app/audit/page.tsx`.
- New UI: `apps/web/components/source-administration.tsx`, `apps/web/components/version-review.tsx`, `apps/web/components/audit-history.tsx`.
- Reused UI changes: `apps/web/components/acquisition-workspace.tsx`, `apps/web/components/ask-workspace.tsx`, `apps/web/components/source-viewer.tsx`, `apps/web/components/audit-check.tsx`.
- Types/messages/access: `apps/web/lib/workspace.ts`, `apps/web/lib/workspace-messages.ts`, `apps/web/lib/auth.ts`.
- Tests: `apps/web/tests/api-and-citations.test.mjs`, `apps/web/tests/web-server.test.mjs`, `apps/web/tests/fixtures/workspace.json` (explicitly synthetic).
- Documentation: this report and `docs/status/roadmap.md`.
- Ignored `.cache/rabbani-integration-*`, generated PDFs and test temporary data are local verification artifacts, excluded from delivery. No production records were published or rejected by these checks.

## Remaining dependencies and acceptance handoff

1. **Akram/Mehedi:** deploy migrations, registry sync and version backfill from `document-versions.md`; provision scoped staging accounts. Missing historical objects fail visibly; the UI must not silently fall back to latest. Verify actual cookie settings, role/scope enforcement, storage, transactions and concurrent-review conflicts in staging.
2. **Sojib:** published-edition indexing remains outstanding; stored PDF/page text is not proof of searchability. Section-Simplify remains dependent on his contract/fixtures; this work does not add a speculative endpoint or model behavior.
3. **Nafisha:** approve real source metadata, original/amended relationships, page mappings and Bengali wording. A revision hash or another published edition does not establish a verified legal amendment relation.
4. **Mehedi/Rabbani:** staging/browser walkthrough with real API, worker, MCP/model and approved PDFs; shared-shell review; physical-device PDF and full screen-reader acceptance. Local port 8000 had no responding API during verification.
5. Contract limits: review queue is at most 500 records without pagination; historical page-text retrieval, automated edition text comparison, review-reason fields and last-source-scan times are not exposed by these APIs. Supplied-document upload is CLI-only. No such fields/actions were fabricated.
6. Existing acquisition polling/idempotency/cancellation code was preserved. Full live discovery/download/worker recovery/cancellation/deduplication acceptance was not rerun against real services.

No staging acceptance or complete officer-workflow sign-off is claimed. Changes remain local on the existing feature branch for review before any implementation commit or push.
