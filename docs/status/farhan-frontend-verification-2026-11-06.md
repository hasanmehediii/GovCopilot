# Farhan: /ask and /sources frontend verification

Date: 2026-11-06 (Asia/Dhaka). Branch: `farhan/frontend-ux-ask-sources`.
Base: fetched `origin/dev` at `fcd1a73`. Owner: Farhan.

## Scope and evidence rules

Improve the existing bilingual Q&A/source collection interfaces without changing API
contracts, backend, models, corpus, ingestion, evaluation or future product features.
Inputs are the existing API contracts and locale dictionaries; outputs are frontend
corrections and this verification record. No new dependencies are planned.

The initial tables below record **source inspection**, not browser test results.
Pass means that the specifically described source property was verified. Runtime,
visual and assistive-technology acceptance remain Needs investigation until executed.
Initial findings are retained after fixes; subsequent evidence is recorded separately.

## Initial /ask checklist

| Check | Status | Problem | Relevant file | Suggested correction |
| --- | --- | --- | --- | --- |
| Desktop layout | Needs investigation | Two-column structure exists; no browser verification yet | `apps/web/components/ask-workspace.tsx` | Inspect at 1440px |
| Mobile layout | Needs investigation | Single column exists; long unbroken text lacks wrapping | `ask-workspace.tsx`, `source-viewer.tsx` | Wrap content; inspect at 390px and 320px |
| Document selection | Pass | Source inspection: selected ID is sent as `document_id`; all-documents sends null | `ask-workspace.tsx` | Verify live filtering separately |
| Bengali input/rendering | Needs investigation | UTF-8 textarea and Bengali font exist; not visually tested | `ask-workspace.tsx`, `app/layout.tsx` | Enter Bengali text in browser |
| Submission/loading feedback | Fail | Button changes text but there is no persistent live loading announcement | `ask-workspace.tsx` | Add polite status and busy state |
| Answer presentation | Pass | Source inspection: grounded answer preserves whitespace and language; withheld answers stay hidden | `ask-workspace.tsx` | Retain behavior; verify rendering |
| Grounded/not-found/abstention | Fail | All not_found results claim no passage was retrieved, including abstentions with evidence | `lib/i18n.ts`, `ask-workspace.tsx` | Derive distinct notice from evidence without new API status |
| Failure/unavailable | Fail | Fetch wrapper assumes JSON; network/proxy errors are unlocalized | `lib/api.ts` | Classify frontend transport errors and localize affected workflows |
| Citation readability | Needs investigation | Small text and unbroken text need viewport inspection | `ask-workspace.tsx` | Improve wrapping without hiding content |
| Citation navigation | Fail | Evidence targets are not focusable | `ask-workspace.tsx` | Focus evidence on citation activation |
| PDF viewer | Fail | UI is hardcoded Bangla; opening/closing does not manage focus; page text has no loading notice | `source-viewer.tsx` | Localize, add region focus/return and page loading |
| Long document titles | Fail | Native selector has no wrapped full selected metadata below it | `ask-workspace.tsx` | Show selected title, agency and ID in wrapping text |
| Long source identifiers | Needs investigation | Request ID wraps; selected source ID is not shown | `ask-workspace.tsx` | Display full selected ID with safe wrapping |
| Keyboard accessibility | Fail | No skip link; viewer/candidate focus incomplete | `app/layout.tsx`, `source-viewer.tsx` | Add skip link and focus management |
| Screen-reader accessibility | Needs investigation | Existing labels/live answer region present; no screen-reader execution | `ask-workspace.tsx` | Check accessible names; keep actual AT testing outstanding |
| Empty/error states | Pass | Source inspection: empty corpus, document-load errors, request errors and empty evidence have explicit branches | `ask-workspace.tsx` | Verify runtime branches and improve error localization |

## Initial /sources checklist

| Check | Status | Problem | Relevant file | Suggested correction |
| --- | --- | --- | --- | --- |
| Desktop layout | Needs investigation | Grid exists; not visually checked | `apps/web/components/acquisition-workspace.tsx` | Inspect desktop |
| Mobile layout | Needs investigation | Single-column layout exists; long text needs verification | `acquisition-workspace.tsx` | Test mobile widths and wrapping |
| Discovery interface | Fail | Hardcoded Bangla/mixed English ignores selected locale | `acquisition-workspace.tsx`, `app/sources/page.tsx` | Use existing locale provider/dictionary |
| Candidate selection | Fail | Populates download fields but only scrolls; no focus transfer | `acquisition-workspace.tsx` | Focus the required source-ID field |
| Download submission | Pass | Source inspection: payload matches backend fields and retains retry idempotency key | `acquisition-workspace.tsx` | Preserve payload and key semantics |
| Progress visibility | Needs investigation | Active jobs poll every 2.5s; full transitions require running worker | `acquisition-workspace.tsx` | Localize status announcements; verify with backend |
| Job status/transitions | Fail | Statuses hardcoded; failed retry wording can be misleading | `acquisition-workspace.tsx` | Localize stage, terminal and retry messages |
| Review-required messaging | Pass | Source inspection: downloaded sources explicitly require human review; no approval/indexing action exists | `acquisition-workspace.tsx` | Preserve boundary in both languages |
| Disabled feature | Fail | Disabled form works in source, but operator implementation instructions dominate user message | `acquisition-workspace.tsx` | Localize explanation; put setup details in disclosure |
| Empty state | Fail | Disabled empty queue invites submission although form is disabled | `acquisition-workspace.tsx` | Distinguish disabled from enabled-empty |
| API failures/retries | Fail | JSON assumptions, untranslated errors; polling failure needs clear retry control | `lib/api.ts`, `acquisition-workspace.tsx` | Classify transport errors and retain refresh |
| Long source titles/IDs | Needs investigation | Some wrapping exists; complete worst-case layout not tested | `acquisition-workspace.tsx` | Apply wrapping and inspect |
| Keyboard accessibility | Fail | Candidate selection lacks focus transfer; repeated actions lack contextual accessible names | `acquisition-workspace.tsx` | Focus ID input and label actions with source/job context |
| Job cancellation | Pass | Source inspection: cancellation is only offered for queued jobs | `acquisition-workspace.tsx` | Verify actual transition when worker environment exists |

## Confirmed integration finding (source evidence)

- Endpoint: `POST /api/ask`.
- Actual implementation: `services/rag/generator.py` returns `status=not_found` with
  nonempty evidence when the model returns no citations.
- Frontend expectation before correction: `lib/i18n.ts` says no passages were found
  for every `not_found` response; `AskWorkspace` displays that notice.
- Reproduction: submit a question that retrieves excerpts but causes generation to
  abstain; observe evidence cards alongside the claim that no passage was retrieved.
- Correction can be frontend-only: select an abstention notice when evidence is
  nonempty. No response fields or statuses need to change. Runtime reproduction is
  pending a configured API/model/corpus; this is confirmed by source tracing.

## Team dependencies

- Akram: real API/MCP availability and acquisition disabled/failure/recovery checks.
- Sojib: real grounded, abstention, invalid-citation and unavailable-model responses.
- Nafisha: exact PDF snapshots and reviewed page text for source-viewer acceptance.
- Mehedi: user acceptance of wording and mobile PDF interaction on target devices.
- No teammate messages were sent and no shared contracts were changed.

## Verification record

### Environment and method

- Farhan approved installation of the existing lockfile dependencies. `npm.cmd ci`
  succeeded after a sandbox cache-permission failure. No dependencies or lockfile
  versions were added/changed. npm reported 8 moderate audit findings; no automatic
  dependency upgrades were attempted.
- Read `apps/web/AGENTS.md` and installed Next.js 16.4.3 guides:
  `node_modules/next/dist/docs/01-app/01-getting-started/05-server-and-client-components.md`
  and `node_modules/next/dist/docs/03-architecture/accessibility.md` before frontend edits.
- Browser: in-app Chromium, Next.js development server bound to 127.0.0.1:3137.
  An isolated, ignored Node fixture server at 127.0.0.1:8137 supplied synthetic API
  responses. Only the test process received the `API_URL` override; no configuration
  file or application fallback was changed. Both servers were stopped afterward.
- Fixtures used titles marked `SYNTHETIC FRONTEND TEST`, long Bengali titles, long
  unbroken passages, long source/job IDs, a one-page synthetic PDF, four existing
  answer statuses, and acquisition success/failure/disabled states. These are
  frontend tests, not evidence that real legal answers, workers or source hashes work.
- No backend/database/ingestion/evaluation script was run. No official document was
  downloaded, approved, modified or indexed.
- A final read-only liveness request received no response at 127.0.0.1:8000;
  `.venv` is absent. Real integration acceptance could not be executed in this clone.
- Actual browser widths: 1440×1000, 390×844, and 320×740. Geometry checks found no
  horizontal **page** overflow (document widths 1425, 375 and 305px respectively;
  the browser reserves scrollbar space). Mobile navigation intentionally scrolls
  horizontally inside its own container.
- Browser console inspection found a development Fast Refresh warning after editing
  the dictionary; no application error appeared in the inspected console entries.

### Post-change /ask checklist

Pass below means verified with synthetic frontend fixtures unless stated otherwise.

| Check | Status | Problem / evidence | Relevant file | Suggested correction / follow-up |
| --- | --- | --- | --- | --- |
| Desktop layout | Pass | Two columns and long-content containment checked at 1440px | `ask-workspace.tsx` | Real-corpus acceptance remains separate |
| Mobile layout | Pass | 390px and 320px; long title, ID and unbroken text did not widen page | `ask-workspace.tsx`, `globals.css` | Check target physical devices |
| Document selection | Pass | Selected ID observed in request log; full metadata wraps below selector | `ask-workspace.tsx` | Verify actual retrieval filtering with Sojib |
| Bengali input/rendering | Pass | Bengali question entered, submitted and rendered; official metadata retained | `ask-workspace.tsx`, `layout.tsx` | User language review with Farhan/Nafisha |
| Submission/loading | Pass | Disabled controls, changed button and polite loading status observed | `ask-workspace.tsx` | None for tested scenario |
| Answer presentation | Pass | Grounded synthetic answer, citations, warnings and request ID visible | `ask-workspace.tsx` | Human correctness review is outside frontend test |
| No evidence vs abstention | Pass | Empty `not_found` and nonempty-evidence `not_found` show different notices | `i18n.ts`, `ask-workspace.tsx` | Keep the same backend status |
| Withheld/model unavailable/API failure | Pass | Invalid and unavailable responses hide model text but retain evidence; HTTP failure shows separate localized alert | `api.ts`, `ask-workspace.tsx` | Real-model responses still need joint acceptance |
| Citation readability | Pass | Long titles/quotes wrap; evidence text increased to readable body size | `ask-workspace.tsx` | Domain review of actual citations |
| Citation navigation | Pass | Enter on citation link moved focus to `evidence-1`; matching quote highlighted | `ask-workspace.tsx`, existing `citations.ts` | None for tested scenario |
| Source viewer loading/error/retry | Pass | Blob URL has page fragment; PDF 409 and page-text 404 localized separately; explicit retry restored PDF/page text | `source-viewer.tsx` | Test actual saved PDF snapshot through Akram's API |
| Native PDF rendering and touch scrolling | Needs investigation | Iframe, blob link and responsive frame verified; native PDF reader interaction across real mobile browsers was not verified | `source-viewer.tsx` | Check Chrome Android/Safari iOS; saved-PDF new-tab link is available |
| Long titles/IDs | Pass | Full selected title/agency/ID and viewer ID remain available, with no page overflow | `ask-workspace.tsx`, `source-viewer.tsx` | None for tested fixtures |
| Keyboard | Pass | Skip link, navigation order, citation Enter, trace Enter, viewer focus, Escape, close Enter and trigger focus return checked | `layout.tsx`, `ask-workspace.tsx`, `source-viewer.tsx` | Escape inside native PDF iframe is controlled by its reader; close button remains available |
| Accessible names/live status | Pass | Browser accessibility/DOM snapshots show labelled controls, named regions, busy forms and status nodes | affected components | Structural checks do not replace AT testing |
| Actual screen-reader use | Needs investigation | NVDA/VoiceOver was not operated | affected components | Verify announcements, pronunciation and reading order with an actual reader |
| Empty/document-load errors | Pass | Empty document list, HTTP failure, localized trace ID and refresh recovery observed | `ask-workspace.tsx`, `api.ts` | None for tested fixtures |
| Bangla/English | Pass | Locale toggle updated headings, notices, errors, viewer text, dates/numbers where applicable; metadata unchanged | `i18n.ts` | Answer-language select intentionally remains an independent user choice |

### Post-change /sources checklist

| Check | Status | Problem / evidence | Relevant file | Suggested correction / follow-up |
| --- | --- | --- | --- | --- |
| Desktop layout | Pass | Two-column layout checked at 1440px | `acquisition-workspace.tsx` | None for tested fixtures |
| Mobile layout | Pass | 390/320px; long titles/source/job IDs wrap without widening page | `acquisition-workspace.tsx`, `globals.css` | Physical-device acceptance remains |
| Discovery interface | Pass | Both locales, Cabinet publisher control, bounded page input and request submission exercised | `acquisition-workspace.tsx` | Actual archive discovery requires worker |
| Candidate selection | Pass | Keyboard Enter populated publisher/PDF URLs, selected download mode and focused source-ID input | `acquisition-workspace.tsx` | None for tested fixture |
| Download submission | Pass | Long source ID accepted; request used existing keys and idempotency key; UI reached review-required response | `acquisition-workspace.tsx` | Actual downloads/OCR not executed |
| Progress/status transitions | Pass | Polling observed queued → running/discovering → discovery complete, and download → review-required; terminal failure/cancelled fixtures checked | `acquisition-workspace.tsx` | Real crash recovery belongs to Akram's worker checks |
| Review required | Pass | Source ID, page count, text status and human-review boundary visible | `acquisition-workspace.tsx` | No approval/indexing feature added |
| Disabled feature | Pass | Bengali disabled explanation, disabled form and operator disclosure checked | `acquisition-workspace.tsx` | Feature flag itself unchanged |
| Empty states | Pass | Enabled-empty offers discovery; disabled-empty does not invite submission | `acquisition-workspace.tsx` | None for tested fixtures |
| API failures/retries | Pass | HTML 502 localized in both languages; refresh recovered to enabled-empty; queue-full uses localized machine-code mapping | `api.ts`, `acquisition-workspace.tsx` | Real deployment outage checks remain |
| Long titles | Pass | Expanded candidate title, wrapped action controls and full source/job IDs inspected | `acquisition-workspace.tsx` | None for tested fixtures |
| Keyboard | Pass | Candidate disclosure/selection, focused source ID, cancellation, refresh and skip navigation exercised | `acquisition-workspace.tsx`, `globals.css` | Actual screen-reader use remains unverified |
| Cancellation | Pass | Only queued job offered cancel; successful response announced and focus moved to job heading | `acquisition-workspace.tsx` | Actual worker race/409 requires backend acceptance |
| Bangla/English | Pass | Page and dynamic stage/error/review text checked in selected locale | `i18n.ts`, `app/sources/page.tsx` | Unknown future backend codes use localized fallback |

### Implementation and files

| File | Change and reason |
| --- | --- |
| `apps/web/lib/i18n.ts` | Add complete source/viewer dictionaries, transport errors, retrieval labels, warnings, skip label and evidence-aware abstention wording |
| `apps/web/lib/api.ts` | Preserve backend error code/status/trace; handle network and non-JSON proxy responses; localize errors without dumping raw server bodies; align frontend status type with current backend |
| `apps/web/components/ask-workspace.tsx` | Distinguish abstention; show full selected metadata; announce loading; wrap long content; focus citation targets and restore viewer trigger |
| `apps/web/components/source-viewer.tsx` | Localize text; manage inline-region focus; add retry and page-loading feedback; responsive frame and saved-PDF link |
| `apps/web/components/acquisition-workspace.tsx` | Localize dynamic content; separate polling errors from action errors; preserve retry keys; add candidate/cancel focus; distinguish disabled-empty; wrap controls and IDs |
| `apps/web/app/sources/page.tsx` | Use server locale dictionary instead of forced Bangla |
| `apps/web/app/layout.tsx`, `app/globals.css` | Skip link, focus indicators, responsive padding and workflow wrapping |
| `apps/web/tests/api-and-citations.test.mjs` | Dependency-free Node regression runner using existing TypeScript; transport/contract/locale/citation cases |
| `apps/web/package.json`, `README.md` | Expose/document frontend test command; no new package dependency |
| This document | Preserve initial findings and record actual post-change evidence/limits |

### Commands and results

| Command | Result |
| --- | --- |
| `npm.cmd run lint --workspace @govcopilot/web` | Passed after converting the newly added test from CommonJS to ES modules |
| `npm.cmd run typecheck` | Passed |
| `npm.cmd run test --workspace @govcopilot/web` | 10 passed, 0 failed, 0 skipped |
| `npm.cmd run build` | Final production build passed, including compilation, TypeScript and all 11 generated routes/pages |
| `git diff --check` | Final check passed |

### Remaining acceptance and handoff

No API mismatch requiring a backend change was found. Existing request fields,
response statuses, endpoint paths, limits and queued-only cancellation are retained.
Synthetic request logs confirmed the browser's outgoing payloads. This does not
establish real API/MCP integration acceptance.

- Akram + Sojib: run the same flows against the real API/MCP/model, including
  disabled acquisition, actual cancellation conflict, outages and status transitions.
- Nafisha + Sojib: provide approved local PDFs/reviewed artifacts and validate source
  page mapping. The fetched `fcd1a73` restored register provenance, but actual PDFs
  remain outside Git and were not supplied to this frontend verification.
- Farhan: NVDA/VoiceOver plus physical-device PDF reader/touch checks.
- Mehedi: accept wording and primary-use-case flow with a target user.
- No changes to backend, database, MCP, ingestion, retrieval or evaluation. No new
  authentication, summary or review/approval functionality. No commits/pushes/merges.

### Local visual evidence

Ignored local images (not included in Git) are in `.cache/farhan-verification/`:

- `sources-bn-mobile.jpg`: Bengali disabled collection at 390px.
- `sources-en-desktop.jpg`: English collection form and jobs at 1440px.
- `ask-source-en-mobile.jpg`: English source viewer with long title/ID and visible keyboard focus.

The separate `ask-en-mobile-empty.jpg` captured during viewport transition is not
usable visual evidence and is excluded; the empty state was verified through the
browser DOM. The three images listed above were visually inspected.

Temporary synthetic fixture inputs and request logs are also ignored under `.cache/`.
They contain no real source data. Browser viewport override was reset and temporary
test tab closed after verification.

### Final Git state

Branch `farhan/frontend-ux-ask-sources`, based on `origin/dev` at `fcd1a73`.
Changes remain unstaged/uncommitted: ten modified frontend files, one new frontend
test file and this report. Protected backend/service/data/evaluation/dependency-lock
paths have no diff. No shared branch was advanced, and no commit/push/merge occurred.

## Publication addendum — independent QA limitations

Date: 2026-11-06 (Asia/Dhaka). Publication branch:
`feat/frontend-ask-sources-ux`, created from the implementation at `fcd1a73`.
The earlier Git-state and verification sections retain their historical context.
This addendum records the later independent QA findings and supersedes any broader
interpretation of the earlier focus/acceptance Pass entries.

The independent recommendation was **READY TO PUSH WITH DOCUMENTED LIMITATIONS**.
The following remain unresolved; publication does not constitute merge approval:

1. **Medium: repeated-source focus.** `SourceViewer` focuses its region only when
   document/page identity changes. Activating a second source-page button for the
   same already-open document/page leaves focus on the trigger. Initial open,
   citation-to-evidence navigation, closing and focus return passed. Focus every
   explicit source activation and add a regression case before merge acceptance.
2. **Medium: minimum-runtime test command compatibility.** The frontend test script
   uses `node --test tests/*.test.mjs`; Node 20.9 on Windows does not provide the same
   wildcard expansion as the Node 22 runtime used for verification. The Node 20
   failure was not locally reproduced. Use compatible discovery/an explicit file
   path and verify the supported minimum runtime. No script change was made here.
3. **Low: CI coverage.** The frontend GitHub Actions job does not yet invoke the new
   workspace regression tests. Add that command to CI; lint/typecheck/build alone
   do not exercise component interaction or the new transport assertions.
4. **Low, pre-existing:** English `/simplify` still uses a Bengali eyebrow in
   `lib/i18n.ts`. This was not changed by the frontend implementation.
5. **Live acceptance pending:** real API/MCP/model/worker behavior, deduplication,
   cancellation conflicts and approved original PDF/page matching require Akram,
   Sojib and Nafisha. Synthetic tests do not establish backend or legal correctness.
6. **Accessibility/device acceptance pending:** actual screen-reader operation and
   physical-device PDF rendering/touch interaction remain unverified.

The publication fetch found `origin/dev` at `5da584b`, six commits beyond the
implementation base. Those updates concern corpus/reviewed text, OCR experiments,
documentation and ignore rules; the inspected frontend, backend contracts and CI
files have no upstream changes in that range. Reviewed text is now shared upstream,
but this does not establish availability or verification of the original PDFs.
Merge compatibility and relevant checks must be rechecked after integration.

Only the frontend files, frontend regression test and this report belong to the
feature commit. `.cache/` fixture code, request logs, screenshots, environment files,
dependencies and build output remain excluded. No application or test code was
modified during publication preparation to hide or resolve these QA findings.

## Final merge-readiness audit and corrections — 2026-11-06

This section supersedes the unresolved frontend defects in the publication
addendum; earlier observations remain historical evidence. The audit began on a
clean, pushed `feat/frontend-ask-sources-ux` at `36aa01b`, containing original
feature commit `0c65ec7`. No shared branch is authorized for a final merge here.

### Corrections and regression evidence

- **Medium, corrected: repeated-source focus.** `SourceViewer` previously watched
  document/page IDs, so a second explicit activation of the same page did not
  focus the region. The focus effect now watches the selection object created by
  `AskWorkspace`; page/PDF fetching retains its existing identity dependencies.
  `tests/browser/source-viewer-focus.mjs` failed before the fix at the same-page
  reopening assertion, then passed in English and Bengali after the fix. It checks
  initial opening, reopening, unchanged PDF blob URL, Escape, close and return to
  the latest trigger. This is an actual browser test, separate from Node/CI tests.
- Retry now focuses the viewer before removing the retry control. A synthetic
  PDF 409/page 404 followed by successful retry retained viewer focus in Bengali.
- **Medium, mitigated: Windows test discovery.** The Node script now names
  `tests/api-and-citations.test.mjs` explicitly, removing wildcard expansion from
  the command. The ten tests pass on Windows Node 22.18.0. Node 20.9 is unavailable;
  minimum-runtime execution remains unverified, not a reproduced Node 20 pass.
- **Low, corrected locally: CI omission.** The existing frontend CI job now runs
  the regression command. YAML parsing and assertions confirmed backend/Docker
  jobs, triggers and the frontend job name are unchanged. No PR exists; feature
  pushes do not match this workflow's main/dev push trigger, so remote CI has not
  run for these corrections. A PR targeting dev is needed for that evidence.
- **Low, corrected: simplify localization.** English eyebrow is now “Plain
  language”; Bengali remains “সহজ ভাষা”. Both were checked in the browser. No
  summary implementation or future review/authentication features were added.

### Original assignment checklist

PASS below describes frontend behavior under synthetic responses, not real
backend acceptance. End-to-end acceptance is separately BLOCKED.

| Responsibility | Status | Evidence / remaining dependency |
| --- | --- | --- |
| Document selection; Bangla and English submission | PASS | Existing browser evidence and request/contract inspection; no request fields changed |
| Answer loading, rendering and five failure/outcome distinctions | PASS | Browser exercised empty retrieval, evidence-backed abstention, withheld answer, unavailable model and HTTP failure in both locales; withheld text was not presented |
| Citations, evidence, source navigation and trace | PASS | Grounded synthetic answer, highlighted evidence, trace/ID and saved-PDF link; actual provenance remains blocked |
| Viewer focus, closing, Escape and trigger return | PASS | Before/after browser regression in both locales; retry recovery checked |
| Discovery, candidate selection and download request | PASS | Existing discovery evidence; keyboard candidate activation focuses required source-ID input and pre-fills URLs; populated download request accepted |
| Polling, progress and review-required messaging | PASS | Synthetic queued/download progress reached human-review-required through polling; no automatic approval implied |
| Disabled, empty, loading and failed acquisition states | PASS | Browser observed loading, disabled operator guidance, empty list, job failure, service failure and successful manual retry |
| Cancellation and idempotency frontend handling | PASS | Queued-only control and synthetic cancellation checked; existing 2500ms poll cleanup and idempotency-key retention/reset inspected unchanged |
| Bengali/English labels and long text | PASS | Dictionaries retain key/type parity; original metadata preserved; long title/ID fixtures wrap |
| Keyboard controls, focus visibility and skip navigation | PASS | Enter/Escape workflows, candidate/viewer focus, visible region outline; skip link focuses main-content |
| 1440px, 390px and 320px responsive UI | PASS | Ask/source layouts checked; document scroll width equals client width for long fixtures; Bengali viewer at 320px also has no page overflow |
| API contracts and teammate code preservation | PASS | No backend status or payload changes; corrections limited to frontend, its CI step and documentation |
| Real API/MCP/model/worker acceptance | BLOCKED | Local ports 8000, 3001 and 11434 refused connections; no real end-to-end success claimed |
| Approved PDF/page mapping and source feedback | BLOCKED | data/raw contains only .gitkeep; reviewed text is not original-PDF verification; Nafisha/Sojib acceptance needed |
| Incorporating actual Nafisha/target-user feedback | PARTIAL | UI improvements documented, but no recorded feedback/approval establishes this responsibility complete |
| Cross-team acceptance | BLOCKED | Akram/Sojib/Nafisha/Mehedi review or explicit acceptance of limitations remains outstanding |
| Screen-reader and physical-device PDF acceptance | PARTIAL | Keyboard/browser evidence only; Farhan must perform NVDA/VoiceOver and real-device checks or obtain accepted deferral |
| Auth, summary editing, reviewer comments and approvals | NOT IN SCOPE | Future features intentionally remain unimplemented |

### Verification results and integration boundary

- `npm.cmd run lint --workspace @govcopilot/web`: passed.
- `npm.cmd run typecheck --workspace @govcopilot/web`: passed.
- `npm.cmd run build --workspace @govcopilot/web`: passed, all 11 routes generated.
- `npm.cmd run test --workspace @govcopilot/web`: 10 passed, no failures/skips.
- Browser focus regression: failed before correction, passed afterward in both
  locales. This test is not executed by the Node test command or CI.
- CI YAML validation and `git diff --check`: passed.
- Both locales and 1440/390/320 widths were exercised. New narrow Bengali images
  are local ignored evidence in `.cache/farhan-final-review/`; they show wrapping
  and focus, not authentic PDF rendering. Native PDF interaction remains pending.
- Existing synthetic API helper, temporary state/logs and screenshots remain
  ignored under `.cache/`, excluded from commits. No dependency/lockfile changes.

Fresh fetch during the audit advanced `origin/dev` from `5da584b` to
`ae6b7ea6b6eb87eaeb498fb9ae921a73d6812779` through `d6ceb56` and `ae6b7ea`.
Those changes affect `.gitignore`, OCR ingestion and its backend tests; no upstream
frontend/API-contract/CI changes were found. An isolated Git mergeability check
returned a tree with no conflicts. These upstream files are teammate work, not
frontend corrections. Synchronization and post-merge checks are recorded below.

### Merge gates and required acceptance

| Gate | Status | Reason |
| --- | --- | --- |
| 1 Assignment completion | PARTIAL | Frontend checks pass; real integration and feedback acceptance remain outstanding |
| 2 Frontend correctness | PASS | Known focus/localization defects corrected and browser-regressed; no new frontend defect found |
| 3 Automated verification | PARTIAL | Local checks pass and CI step added; remote PR CI and Node 20.9 execution unverified |
| 4 Integration compatibility | PARTIAL | Clean textual mergeability and unchanged contracts; real service compatibility blocked |
| 5 Team acceptance | BLOCKED | No recorded cross-team acceptance or explicit deferral of live checks |
| 6 Accessibility/device acceptance | PARTIAL | Keyboard verified; screen-reader and real-device PDF checks pending acceptance |

The repository does not establish that every unavailable external/device check is
an unconditional merge blocker. They may be accepted as documented limitations by
the responsible teammates and Mehedi; this audit cannot grant that acceptance.
Minimum next steps: obtain PR CI results; ask Akram/Sojib to validate real response
and job semantics, Nafisha to validate original source/PDF mapping and Bengali
feedback, Mehedi to accept scope/wording and any deferred checks, and Farhan to
complete or explicitly defer screen-reader/device acceptance. No messages were
sent on the user's behalf. Final dev integration requires explicit user approval.

Recommendation: **BLOCKED — TEAM ACCEPTANCE REQUIRED**. The corrected frontend is
suitable for a PR and team review; this is not authorization to merge into dev.

### Latest-dev synchronization verification

Frontend corrections were committed as `9da118c` (`fix(web): close frontend
merge-readiness gaps`). Latest `origin/dev` at `ae6b7ea` merged into the feature
working tree without conflicts. After that integration, frontend lint, typecheck,
production build and all ten Node regression tests passed again; staged diff
whitespace checks passed. The upstream OCR files are preserved without frontend
edits. Relative to latest dev, the feature diff contains only frontend code/tests,
documentation and the frontend CI step. Backend OCR tests were not rerun as part
of this frontend audit; their acceptance belongs to upstream/team CI.

The synchronization merge includes this evidence update. It does not integrate
the feature into shared dev. No PR exists at the final check, so remote PR checks
and review approval remain unverified. No shared dev commit or push is authorized.
