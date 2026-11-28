# Rabbani officer workspace: implementation and acceptance handoff

Date: 2026-11-29 (Asia/Dhaka). Branch: `feat/rabbani-officer-workspace`.
Baseline: `aac5899b821d2314313d1b3db1a049ded5230f30`.

## Scope and inspection

Read `WORK_ALLOCATION.md` (Rabbani items 1–4), `FINAL_TEAM_WORK.md` (sections 5–6),
the access/backend contracts, development workflow and existing status records.
Inspected auth routes/security, search/evidence schemas, acquisition endpoints, audit
verification, locale dictionaries, web transport, navigation, Ask, PDF viewer,
Simplify and existing frontend tests. Read `apps/web/AGENTS.md` and installed Next.js
Form/useRouter documentation. No root `AGENTS.md` was found; root `AGENT.md` is context.

Started from clean `dev` at the expected commit and created only the requested branch.
`feat/farhan-case-business-logic` remains untouched at
`3a78596b63783321dc7dd5b1ea9533d92527dbde`.

### Existing work reused

- Akram's `/auth/login`, `/auth/logout`, `/auth/me`, HttpOnly cookie, role/scope
  enforcement and stable error codes. No backend security or migration changes.
- Existing same-origin Next rewrite, host/CSP checks and local documentation route.
- Mehedi/team sidebar design and existing localized navigation/components.
- Sojib's `/search` and additive evidence/edition contract from PR #84.
- Existing Ask status handling, citations, quote normalization, blob cleanup, focus
  return, cancellation and acquisition polling/idempotency/cancellation logic.

## Phase outcomes

| Phase | Result | Limits |
| --- | --- | --- |
| Authentication | Implemented browser login/logout, session initialization/retry, expired-session return, localized errors and role-aware workspace/navigation | Browser checks use synthetic upstream accounts; real deployed-cookie acceptance pending |
| Source administration | Existing collection workflow retained and gated to `source_admin` | Registered-source list, nomination, publication, review reasons and immutable-version comparison API absent; new curator workflow blocked |
| Ask/source integration | Separate passage search, shared evidence panel, section/hash/applicability/edition display, related-page navigation and version mismatch rejection | Section-Simplify endpoint absent; durable historical-edition retrieval not supplied |
| Audit | Existing operator verification retained, guarded and explicitly distinguished from approval/history | Paginated event API absent; history UI blocked |

### Authentication behavior

Identity exists only in React memory. Credentials are sent only to the existing
same-origin login endpoint; no password/token is written to browser storage or logs.
Fetch explicitly uses same-origin cookies. Logout accepts the contracted empty 204,
then uses a full navigation to discard mounted workspace data/client routes. Failed
logout is reported and is not presented as success.

Workspace content waits for `/auth/me`. Missing/expired sessions return to login with
an allowlisted internal `next` path; external destinations, login loops and API paths
are rejected. A protected API 401 clears the visible workspace and requests login;
403 remains an access-denied result. The manually fetched PDF follows the same 401
recovery. Visibility changes recheck identity. Service outages produce retry guidance,
not a fabricated anonymous session. Auth-off shows no credential form/logout control
and retains development access. UI guards are affordances, not backend authorization.

All identity requests are client-side through `/api`; no new server-side API fetch
requiring manual cookie forwarding was introduced. Public `/docs` remains independent
of backend availability for server rendering.

### Evidence behavior

“Find passages” calls the existing GET `/api/search` with question and optional document
scope. It does not manufacture an Ask answer/status. Existing Ask generation remains
a separate action. Matching search passages remain usable if the subsequent Ask request
fails. Model-unavailable responses retain their returned evidence without rendering
unsupported answer text.

Evidence displays supplied section, PDF SHA-256, applicability and related edition
metadata. Pending mappings are explicitly uncertain. Mapping approval is not a case
decision; `no_mapping` is not a claim that a rule is in force. Related editions open
in the same viewer with section/page information. Their official URL is obtained from
the authorized page response, never guessed from the original edition.

When evidence supplies a PDF hash, both page metadata and downloaded bytes must match
before the viewer displays them. Cache keys include the expected hash. Version mismatch
blocks both the iframe and searchable text; the official-site fallback warns that the
edition may differ. This does not implement a historical-version backend/store.

## Files changed

- `apps/web/lib/api.ts`: stable auth error code, session-failure event, 204 support,
  same-origin cookies and additive evidence/search types.
- `apps/web/lib/auth.ts`: role affordances and safe internal return paths.
- `apps/web/components/auth-provider.tsx`: session lifecycle, logout, header controls,
  workspace gating, retry and expired-session recovery.
- `apps/web/components/login-form.tsx`, `app/(auth)/login/page.tsx`: accessible localized
  sign-in with safe server-parsed return parameters.
- `app/layout.tsx`, `components/navigation.tsx`: integrate session UI into the existing shell.
- `components/ask-workspace.tsx`, `components/evidence-details.tsx`: passage-only search
  and supplied amendment/version provenance.
- `components/source-viewer.tsx`: shared related-page selection, hash checks and 401 handling.
- `components/audit-check.tsx`, `lib/i18n.ts`: integrity-versus-approval copy, auth/evidence
  localization and removal of outdated “authentication not implemented” descriptions.
- Existing unit/HTTP test files: transport, redirect, role and real-proxy regression cases.
- Roadmap and this record: scope, verification and exact blocked handoffs.

## Automated verification

- Frontend typecheck: passed after implementation.
- Frontend unit/security/component tests: **28 passed** (existing 21 plus 5 auth cases
  and 2 bilingual edition-rendering cases).
- Initial production HTTP suite: **8 passed** (7 scenarios plus parent test), including
  a production build and actual Next rewrite against a synthetic upstream.
- Actual existing backend auth tests: **25 passed in 62.25s**, using isolated test
  databases and the existing auth/MCP test infrastructure.
- Final lint: **passed**. Production proxy suite: **8 passed in 49.05s**, including
  its production build. Development proxy suite: **7 passed, 1 skipped in 41.23s**.
  The development skip is the concurrent second dev-server/UI-only scenario; that
  scenario passed in production. The final standalone production build also **passed**
  after the bilingual relation-label refinements.
- `git diff --check`: **passed**; new untracked source/document files were also
  inspected separately. All changes remain unstaged and uncommitted.
- No dependency or lockfile changes. No full backend rerun: backend implementation unchanged.

## Interactive browser acceptance

Used the running Next development app with an isolated loopback synthetic upstream,
fictional accounts, fabricated test metadata and a two-page synthetic PDF. The normal
local API port 8000 was unavailable. Browser fixtures reside only under ignored `.cache/`;
they are not application functionality or approved-source evidence.

| Check | Observed result |
| --- | --- |
| Anonymous `/ask` | Redirected to `/login?next=%2Fask` |
| Invalid credentials, Bangla | Localized error with request ID; password cleared |
| Valid login | Returned to `/ask`; identity and logout visible |
| Logout / operator login | Credential form restored; operator navigation reflected role |
| Officer `/audit`, operator `/ask` | Denied without pretending UI is server enforcement |
| Operator audit verification | Existing Verify action worked; local-anchor result distinct from approval/history |
| Expired protected request | Redirected to `/login?next=%2Faudit&reason=session_expired` with explanation |
| Throttled login | Localized wait guidance and request ID |
| Auth off | No password form or logout button; explicit development notice |
| Backend unavailable / retry | Service error stayed on workspace route; retry recovered after fixture service restoration |
| Bangla search / English Ask | Correct controls and returned evidence rendered; UI toggle changed answer-language selection |
| Pending amendment | Uncertainty visible; original section 18.1 linked to amendment section ii/page 2 |
| Viewer navigation | Blob URLs targeted pages 1 and 2; focus moved to viewer |
| Citation / Escape / skip link | Focus reached evidence, returned to trigger, and reached main content respectively |
| Empty search | Explicit no-relevant-passages message; no stale viewer control |
| Model unavailable | Evidence remained; unsupported answer text hidden |
| Failed Ask after matching search | Service error shown; prior search passage and source control retained |
| Version mismatch | PDF iframe and searchable-text disclosure both absent; explicit mismatch/retry guidance |
| Curator collection | Source-admin account opened existing disabled collection flow; controls remained disabled |
| Responsive | At measured widths 1440, 390 and 320, no document horizontal overflow; long Bangla titles wrapped |

An early synthetic fixture returned an invalid empty health object and caused the
existing dashboard to fail. Corrected the fixture to the actual Health schema; did
not change application code to accommodate invalid test data. Development hot reload
also rechecked sessions during fixture-mode changes; final checks used explicit states.

These observations do **not** prove full screen-reader usability, physical-device
PDF interaction, approved-PDF rendering, real worker behavior or deployed authentication.

## Required contracts and ownership handoff

**Akram — source administration:** provide the actual registered-source list and
register/pause operations, provenance/issuer/relevance fields, last-check/change/review
reasons, separate supplied-document/nomination intake, previous/candidate immutable
version responses, publication/rejection actions and permissions/error examples.
Current acquisition jobs expose neither a complete source registry nor publication
operations. No speculative routes, approval buttons or fabricated statuses were added.

**Sojib + Akram — Simplify:** agree and implement a section/version/language request,
authorized server-side source lookup, cited-statement response, review/draft identity,
cache revision and missing-evidence/model-timeout errors. No `/simplify` API exists now.
The informational page is retained; no fake “Explain” action is presented as working.

**Akram — audit history:** supply operator-only event-list API, cursor/page semantics,
ordering, total/next-page contract, allowed actor/subject fields and error fixtures.
Only `/api/audit/verify` exists today. Event presence and integrity are not approval.

**Nafisha:** validate original/amendment page pairs, quotations, effective dates and
reviewed Simplify language against actual approved bytes. The current nine amendment
rows are pending, so the UI must preserve uncertainty.

**Mehedi:** review shared-shell integration and provide a same-build staging environment,
test-account distribution, approved source availability and acceptance schedule.

## End-to-end acceptance limits / next work

Sign-in → search/Ask → source → pending amendment → failure handling was exercised
synthetically. The full target flow cannot complete section Simplify or audit-history
browsing until their APIs exist. Registered-source publication and immutable-version
comparison also remain blocked. Real session cookies, two-account PDF grants, real
API/MCP/model/worker, original PDFs, physical devices and screen readers require a
separate live acceptance record. No deployment, environment change or human approval
was inferred from these tests.

No commit, push, PR or merge was performed. Backend/security/migrations and the previous
case-work branch were not modified. Temporary verification services were stopped.

## Pre-commit review — 2026-11-29

Git reports **16 intended files: 11 tracked modifications and 5 untracked additions**.
The ordinary `git diff --stat` lists only the 11 tracked files. The exact path
`.cache/rabbani-workspace-upstream.cjs.cache` was not present during this review, so
its contents/origin could not be verified. The existing
`.cache/rabbani-workspace-upstream.cjs` is a hand-written synthetic verification
server, not production code. It and the generated synthetic PDF, scenario JSON and
test databases are excluded by `.gitignore`'s `.cache/` rule. They are not additional
commit candidates; no cache or unrelated file was deleted.

Exact intended manifest (repository-relative paths):

```text
apps/web/app/(auth)/login/page.tsx
apps/web/app/layout.tsx
apps/web/components/ask-workspace.tsx
apps/web/components/audit-check.tsx
apps/web/components/auth-provider.tsx
apps/web/components/evidence-details.tsx
apps/web/components/login-form.tsx
apps/web/components/navigation.tsx
apps/web/components/source-viewer.tsx
apps/web/lib/api.ts
apps/web/lib/auth.ts
apps/web/lib/i18n.ts
apps/web/tests/api-and-citations.test.mjs
apps/web/tests/web-server.test.mjs
docs/status/roadmap.md
docs/status/rabbani-officer-workspace-2026-11-29.md
```

The review found and corrected a state-display regression: after passage search,
a successful Ask response could leave the search-only notice/warnings visible beside
the generated answer. Successful Ask now clears that previous search result; failure
still retains it. An interactive synthetic browser recheck observed zero search-only
notices and one generated answer after success, and retained passage/source controls
with no generated answer after an injected request failure. This is a browser recheck,
not a new automated test or live-model acceptance result.

The implementation remains partial at the same backend boundaries documented above.
The review did not add registered-source publication, Simplify generation or audit
history. No staging, commit, push, branch rewrite or backend/security/migration edit
was performed.

Cleanup verification rerun: frontend lint and typecheck **passed**, all **28**
unit/security/component tests **passed**, and the production HTTP suite **passed
8 tests in 47.66s**, including its successful production build. Tracked diff and
all five untracked files passed whitespace checks. Reviewed paths match the exact
16-file manifest; no credential-pattern matches or unrelated implementation files
were found. The synthetic browser success/failure regression above passed. Existing
live-service, approved-PDF, physical-device and screen-reader limits remain unchanged.
