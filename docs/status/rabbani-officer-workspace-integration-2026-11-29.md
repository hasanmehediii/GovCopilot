# Rabbani officer workspace: backend handoff integration

## Dev integration and Akram handoff

The officer workspace uses the existing access, source registry, version review and audit contracts from [the Akram handoff](https://github.com/hasanmehediii/GovCopilot/issues/91). Grant identifiers require sign-in and the source-admin role. Published versions enter the answer index through the [published index and recovery procedures](../guideline/document-versions.md). The [pilot evidence](mehedi-mopa-pilot-2026-11-29.md) records the staging and second-member recovery rehearsals, and the [staging runbook](../guideline/mopa-pilot-operations.md) explains the PostgreSQL migration/runtime role split.

Integration verification on 19 December covered 46 frontend tests, lint, type checking, 75 focused API tests, and 10 tests against disposable PostgreSQL, including runtime-role grants. The lockfile updates `cross-spawn`, `minimatch`, and `semver`. npm reported zero advisories for the updated lockfile.

The next staging acceptance uses the integrated officer UI and approved pilot PDFs. Production OIDC and MFA require the ministry-approved provider and acceptance checks in the [production roadmap](../product/government-production-roadmap-bn.md) and [access contract](../guideline/access-contract.md).

## Current integration record — 13 December 2026

This section supersedes the older implementation/dependency status below. The November record is retained as historical evidence, not a claim that its browser checks were rerun in full today. Current status: integrated locally, frontend/isolated API verified; **not staging accepted**.

### Final implementation audit — lockfile-aligned verification

All 18 changed/new files were reviewed against merge commit `f215b346828262e8503c6f88849fd344507457b7`. All belong to the assigned frontend integration, its regression coverage or its handoff. None requires removal. No duplicate provider, audit-history screen or version-review screen was found. The existing registry, acquisition, permission, login and audit components were also inspected as integration dependencies; no backend business rule was changed.

Two medium-severity interaction bugs were fixed in the existing changed files:

1. **View first, then Explain:** `SectionExplanation` initialized auto-start only on mount. Reopening the same evidence through Explain after viewing it reused the view-only instance and did not start the request. The viewer's explanation key now includes view/explain mode, so the explicit action mounts the correct request state. The controlled-render regression covers the transition while keeping PDF navigation/version checks.
2. **Amendment focus return:** a related-edition action inside the explanation replaced the original external evidence trigger with an internal button removed on edition navigation. The Ask viewer now retains the original return target. A callback regression opens the pinned partner edition, closes the viewer and verifies focus returns to the external action rather than the removed internal button.

These are controlled component regressions, not browser/screen-reader acceptance. The earlier synthetic browser record below remains historical; a new interactive/mobile walkthrough was not performed in this final audit.

| File (all retained) | Purpose / audit finding |
| --- | --- |
| `apps/web/app/simplify/page.tsx` | Directs users to the implemented evidence workflow; no duplicate summary form |
| `apps/web/components/ask-workspace.tsx` | Eligible evidence action, selected language, edition links; focus-return correction |
| `apps/web/components/auth-provider.tsx` | Keeps public documentation public using the existing provider; no alternate authentication system |
| `apps/web/components/evidence-details.tsx` | Optional edition navigation without fabricating an unavailable action |
| `apps/web/components/source-review.tsx` | Actual minimal review queue, full metadata lookup, fail-closed explicit version selection |
| `apps/web/components/source-viewer.tsx` | Shared exact-version PDF, SHA verification, page remount and explanation lifecycle correction |
| `apps/web/components/section-explanation.tsx` (new) | Actual Simplify response, original pages/quotes, reviewer actions and failure handling |
| `apps/web/lib/auth.ts` | Shared public-route predicate used by both provider and guard |
| `apps/web/lib/i18n.ts` | Bilingual route guidance and corrected delivered-feature labels |
| `apps/web/lib/workspace.ts` | Exact version selection without latest-edition fallback |
| `apps/web/lib/simplify.ts` (new) | Contract types, complete evidence eligibility and draft/reviewed mapping |
| `apps/web/lib/simplify-messages.ts` (new) | Matched English/Bangla state and error dictionaries |
| `apps/web/tests/api-and-citations.test.mjs` | Contract fixtures, version/frame/lifecycle/focus and localization regressions |
| `apps/web/tests/auth.test.mjs` | Public/private route regression alongside canonical authentication tests |
| `apps/web/tests/web-server.test.mjs` | Real Next proxy against synthetic upstream; actual fixture shapes and reviewer denials |
| `docs/guideline/simplify-contract.md` | Clarifies implemented eligibility and review response/errors; retains draft/team-agreement status |
| `docs/status/roadmap.md` | Corrects delivered versus pending work without claiming staging acceptance |
| This status report | Current evidence, ownership, limitations and preserved historical results |

**Dependency alignment:** the manifest and root lockfile already agreed on Next `16.4.6`; only `node_modules` was stale at `16.4.3`. The reproducible Windows procedure is `npm.cmd ci` **from the repository root**, using the committed root `package-lock.json` and npm workspace. Do not use `npm install next@latest`, regenerate a workspace lockfile or delete the root lockfile. A first restricted install attempt failed writing npm's cache/log directory; the subsequent authorized normal `npm.cmd ci` succeeded. No manifest or lockfile changed. Verification below used Next **16.4.6** and Node **22.18.0**.

| Final check after alignment | Actual result |
| --- | --- |
| Frontend ESLint | Passed |
| TypeScript | Passed |
| Frontend Node unit/regression tests | **46 passed**, zero failed/skipped |
| Production build | Passed; build output identifies Next **16.4.6** |
| Production HTTP/proxy suite | **11 passed**, zero failed/skipped |
| Development HTTP/proxy suite | **10 passed, 1 skipped**; second UI-only dev server shares the dev build lock, scenario passed in production |
| Focused backend suite (same seven modules listed below) | **97 passed in 125.07 seconds**, isolated temporary databases/objects; no live model |
| Feature whitespace checks | Passed |
| Full npm dependency audit | **1 critical + 1 low**, inherited development-tool dependencies; not a clean security audit |
| `npm audit --omit=dev` | **0 reported advisories**; this is not proof of production security |

The inherited development findings are `cross-spawn@7.0.6` (critical Windows command injection, plus related high advisories) and `minimatch@11.0.9` under TypeScript ESLint (low). Both are marked dev-only in the unchanged lockfile. See [cross-spawn advisory](https://github.com/advisories/GHSA-ghv9-86vm-4v8m) and [minimatch advisory](https://github.com/advisories/GHSA-3924-r96c-gp9w). No `npm audit fix` was run. Akram/Mehedi should review a targeted dependency remediation or explicitly record their risk decision before merge; this audit does not change shared dependencies or accept that risk on their behalf.

**Completeness assessment:** registry listing/edit/pause/resume, version review/publication feedback, historical PDFs and digest checks, Ask/evidence/section-Simplify integration, reviewer-only controls, auth/session/role behavior and bilingual messages are implemented against the existing contracts. Tests use synthetic upstream/model fixtures and isolated APIs. Last-source-scan timestamps, structured review reasons and supplied-document web upload remain contract/product gaps described in the historical handoff; no fields/actions were invented. Full staging/model quality, approved PDF/page/amendment validation, physical devices and screen readers remain unaccepted.

**Review readiness:** suitable for a PR review after user-authorized commit/push, with the inherited dependency findings and external acceptance limits visible. This is not unconditional merge approval. HEAD and branch remain unchanged; 15 tracked modifications + 3 new files, all unstaged. No new branch, merge, commit, push, reset, clean or discard occurred.

### Git preservation and incoming work

- Starting branch: `feat/rabbani-officer-workspace`, clean at preservation checkpoint `f29afd5e7146943adf01bc4581503c26ed603815`.
- Fetched `origin/dev`: `5d01cc0a4b0d873b0a4f8c23578c195cdcbdea3a`. Comparison before merge: 3 feature-only commits and 36 dev-only commits.
- Normal merge commit: `f215b346828262e8503c6f88849fd344507457b7`. Parents are the checkpoint and fetched dev HEAD. No rebase/reset, branch switch, push or subsequent commit. Post-merge improvements/tests/documentation remain uncommitted for review.
- Case branch remains `feat/farhan-case-business-logic` at `3a78596b63783321dc7dd5b1ea9533d92527dbde`.
- Integrated PRs #92 (Akram authentication/audit), #96 (document permissions), #95 (Sojib published indexing), #97 (section Simplify), #98 (OCR cache), #99 (retrieval comparison), #100 (evidence handoff/source review), #101 (inference comparison), #104 (runtime database grants/rehearsal), plus their merged ancestry. No unmerged teammate branch was integrated.
- Backend, security, migration, environment-template and lockfile changes in the merge come from dev. There are no feature-specific changes to `apps/api`, `services`, root dependency manifests/lockfile or `.env.example` relative to the fetched dev version.

### Conflict reconciliation

There were **12 conflicting files**, all resolved by comparing responsibilities and contracts; no unresolved conflict remains.

| Conflicting file | Resolution |
| --- | --- |
| `apps/web/app/(auth)/login/page.tsx` | Akram login route/expiry query convention; canonical safe-return helper |
| `apps/web/app/audit/page.tsx` | One Akram `AuditEvents` history and separate `AuditCheck` |
| `apps/web/app/layout.tsx` | One Akram provider and `UserMenu`; retain workspace guard, skip link and responsive header |
| `apps/web/app/sources/page.tsx` | Keep registry-based `SourceAdministration`, which mounts the single review screen, acquisition and Akram permissions panel |
| `apps/web/components/ask-workspace.tsx` | Keep passage search, evidence/edition metadata and selected language; preserve incoming source excerpt/version context |
| `apps/web/components/auth-provider.tsx` | Reuse Akram `me/loading/refresh/logout` interface and canonical expiry event; retain abort/error/guard behavior and truthful failed-logout handling |
| `apps/web/components/login-form.tsx` | Reuse Akram form/contracts/translations; clear password, prevent duplicate submit and require successful session refresh |
| `apps/web/components/navigation.tsx` | One canonical provider and `canSee`; source registry permits operator read-only access per backend matrix |
| `apps/web/components/source-viewer.tsx` | Preserve exact-version endpoint, SHA verification, focus, abort/blob cleanup; add incoming excerpt fallback only after PDF validation |
| `apps/web/lib/api.ts` | Canonical auth event plus existing stable-code/field/trace error handling, 204 support and full evidence types |
| `apps/web/lib/auth.ts` | One helper set, role matrix and safe internal return URLs; no second session architecture |
| `apps/web/lib/i18n.ts` | Merge dictionaries without duplicate auth keys; retain bilingual metadata/error labels and incoming permissions/audit labels |

Removed duplicate `audit-history.tsx`; enhanced Akram's `AuditEvents` with the existing identifier allowlist. Consolidated local `version-review.tsx` into the single `source-review.tsx`, preserving metadata comparison, explicit confirmations, text-required publication, authoritative refresh and the shared viewer. No source-admin action is exposed to an operator; `DocumentAccessPanel` checks the source-admin role independently of registry read access.

### Post-merge work (not committed)

- Added `lib/simplify.ts`, `lib/simplify-messages.ts`, `components/section-explanation.tsx` and integrated them into Ask/shared viewer. The `/simplify` page links to this evidence-led workflow instead of a second form or invented summary endpoint.
- Action requires valid document ID, lowercase 64-character PDF digest, numbered Bangla/Latin section and integer page 1–1000. Empty hash, appendix/letter-only sections and invalid pages hide the action. No latest-edition substitution.
- POST `/api/simplify` sends `document_id`, `version`, `section`, `page`, `language` from selected evidence. `generated` plus stored `draft` maps to one awaiting-review state. Reviewed, rejected, model-unavailable, invalid-output and request failures remain distinct.
- Original source pages, verbatim statement quotations, amendment metadata, truncation warnings, trace/diagnostics and exact PDF access remain available. A linked edition without a known digest is not eligible for Simplify; existing unpinned edition navigation retains its explicit warning.
- Reviewer-only confirmation/actions use POST `/api/simplify/explanations/{id}/review` and its `ExplanationInfo` response. Source admin alone is not an explanation reviewer. Auth-off retains the backend's explicitly permissive local-development semantics. Failed/conflicting reviews never claim success; retry refreshes the explanation.
- Documented actual review-route 404 `explanation_not_found`, 409 `explanation_not_draft`, 403 `forbidden`; did not change backend policy or declare the draft contract team-accepted.
- Browser regression found that changing only `#page=` can leave Chrome's embedded PDF on the old page. The iframe now remounts per verified blob/page; a controlled-render regression test and an actual synthetic two-page browser retest cover this. PDF bytes/hash stay pinned.
- Review queue uses its actual minimal candidate shape, not full version metadata. Full metadata comes from the versions endpoint. Explicit version selection fails closed when missing instead of selecting the newest edition.
- Kept public project documentation public: the shared provider and page guard use the same public-route predicate, so an anonymous `/auth/me` response does not redirect `/docs` to login. Protected officer/operator pages remain session- and role-gated.

Post-merge inventory: **15 modified tracked files + 3 new files**, all unstaged:

- Pages/components: `apps/web/app/simplify/page.tsx`, `apps/web/components/ask-workspace.tsx`, `auth-provider.tsx`, `evidence-details.tsx`, `source-review.tsx`, `source-viewer.tsx`; new `apps/web/components/section-explanation.tsx`.
- Shared logic/messages: `apps/web/lib/auth.ts`, `i18n.ts`, `workspace.ts`; new `apps/web/lib/simplify.ts`, `simplify-messages.ts`.
- Tests: `apps/web/tests/api-and-citations.test.mjs`, `auth.test.mjs`, `web-server.test.mjs`.
- Documentation: `docs/guideline/simplify-contract.md`, this report, `docs/status/roadmap.md`.

### Earlier integration verification (before the final audit above)

Recorded commands/results below are from this integration, not the November snapshot. Fixture-backed tests do not establish live backend/model acceptance.

| Check | Result |
| --- | --- |
| `npm.cmd run lint --workspace apps/web` | Passed on final implementation |
| `npm.cmd run typecheck --workspace apps/web` | Passed on final implementation |
| `npm.cmd test --workspace apps/web` | **45 passed**, zero failed/skipped; 8 new integration regressions beyond the merged 37-test baseline |
| `npm.cmd run build --workspace apps/web` | Passed on final implementation |
| `npm.cmd run test:server --workspace apps/web` | **11 passed**: actual Next routing, Simplify fixtures, auth/role/registry/version/history contracts, slow response, host/CSP and UI-only behavior; also builds production first |
| `$env:WEB_TEST_MODE='development'; npm.cmd run test:server --workspace apps/web` | **10 passed, 1 skipped**: simultaneous second UI-only dev server cannot share Next's dev build lock; that scenario passed in production |
| Focused backend tests | **97 passed**, 207.94 seconds: `test_simplify.py`, `test_auth.py`, `test_source_registry.py`, `test_document_versions.py`, `test_audit_events.py`, `test_evidence_handoff.py`, `test_published_index.py`; isolated temporary databases/objects, no live model |
| `git diff --check` and `git diff --check origin/dev` | Passed; incoming dev Markdown hard-break trailing spaces in the checkpoint-to-merge comparison are documented below |

Backend command: `.venv/Scripts/python.exe -m pytest apps/api/tests/test_simplify.py apps/api/tests/test_auth.py apps/api/tests/test_source_registry.py apps/api/tests/test_document_versions.py apps/api/tests/test_audit_events.py apps/api/tests/test_evidence_handoff.py apps/api/tests/test_published_index.py -q -p no:cacheprovider --basetemp .cache/rabbani-dev-integration-api`.

Actual Chrome UI against an ignored, isolated synthetic upstream:

- Bengali question submission, answer/citation presentation, evidence action, SHA-checked historical PDF, draft explanation with quotations and original section; English labels and actual selected `language=en` request verified. Fixture text remains Bengali: this does not test English model quality.
- Officer had no explanation review controls; reviewer had approve/reject. Cancellation retained the draft, keyboard confirmation produced reviewed state, rejection withheld statements while retaining original section.
- Model-unavailable and invalid-output responses withheld generated statements while retaining original section/PDF. Missing-section/version-not-indexed/out-of-scope and review-error responses were verified in fixture/HTTP tests, not all re-exercised interactively.
- Exact second-page navigation verified after the fix: Chrome's PDF page selector was **2**, and the second synthetic PDF page rendered. Escape closed the viewer and visibly restored focus to the evidence action. This is not full screen-reader acceptance.
- Visual checks of Ask/viewer/explanation at **1440, 390, 320 CSS pixels** using Chrome responsive mode; long digest/Bangla text wrapped. Internal PDF pan/scroll remains necessary on narrow screens. No automated all-screen overflow audit or physical-device acceptance is claimed.
- Source-admin registry listing, pause confirmation/server feedback, permission panel visibility and pending/previous-version metadata inspection rechecked. Other registry/publication/history flows have isolated HTTP/backend coverage and historical browser evidence below; a complete new staging walkthrough remains required.

### Remaining dependencies and limits

1. Sojib's indexing and section-Simplify backend are now implemented; they are **not still missing APIs**. Publication and explicit indexing remain different operations. Live index/cache/model correctness and quality remain Sojib's integration acceptance work.
2. Akram/Mehedi: actual session cookies, scope/role enforcement, database grants, publication/review transactions, object storage and concurrent changes in staging. No API responded at local port 8000 during this check.
3. Nafisha: approved PDFs, amendment mappings, source-page alignment, explanation correctness and Bengali wording. Synthetic PDFs/fixtures prove UI behavior, not authoritative legal accuracy.
4. Shared-shell review, full officer/operator end-to-end staging workflow, physical-device PDFs and full screen-reader testing remain pending. No Docker-container, live worker/model/MCP or government-data acceptance claimed.
5. The earlier Next discrepancy is resolved by the final audit above: root `npm.cmd ci` installed locked Next **16.4.6**, with manifests/lockfile unchanged. Earlier integration measurements used Next 16.4.3. The inherited dev dependency audit findings now require separate review; minimum Node 20.9 execution was not tested here.
6. Full merge whitespace check flags existing Markdown hard breaks inherited verbatim from dev in `docs/status/pilot-catalogue-and-amendment-review-2026-11-29.md`, `docs/status/simplify_side_by_side_examples.md`, `eval/evaluation_sheet.md`. These teammate documents were preserved. Reconciliation/feature whitespace checks are separate.
7. Ignored `.cache/` fixture scripts, logs, temporary test databases and synthetic PDFs remain excluded. Test servers started here were stopped. Nothing was pushed; no extra commit after the normal merge.

---

## Historical implementation snapshot — 29 November 2026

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
