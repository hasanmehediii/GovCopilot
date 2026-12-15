# Project status

Latest web documentation fix: **2026-11-12**. The header opens the web `/docs`
guide, with Bangla/English system design and service/image mapping. Backend-offline
rendering and navigation passed production-server checks; visual review remains
pending. See the [verification record](2026-11-12-web-project-docs.md).

Latest operations record: **2026-11-09 Akram runtime/recovery** (allocation tasks 1–4):
corpus restore, backup/restore and worker/database drills. See the
[record](akram-runtime-ops-2026-11-09.md) and [runbook](../guideline/runtime-runbook-bn.md).

Latest product handoff: **2026-11-07 Mehedi pilot package**. The
[Bangla pilot scope/acceptance checklist](../product/pilot-scope-bn.md),
[user-validation form](../product/user-validation-bn.md), expanded
[demo runbook](../demo-script.md) and `npm run demo:check` are implemented.
See the [delivery record](mehedi-delivery-2026-11-07.md) for actual checks, owner handoffs
and remaining interviews/human acceptance. Historical records below retain their original context.

Latest local verification: **2026-11-06 issues #35/#36**, collector resource limits,
PDF deduplication, spreadsheet-safe CSV and expanded PII formats on
`fix/issues-35-36`. Backend: **245 passed, 10 skipped**; Ruff, Compose configuration
and diff checks passed. See the [review](issues-35-36-review-2026-11-06.md) for
scope, skipped checks and limits. Integration target: `dev` via pull request.

Latest development milestone: **2026-11-04 background acquisition queue** on
`feat/acquisition-jobs`. See the [plan](acquisition-jobs-plan.md),
[verification report](acquisition-jobs-review-2026-11-04.md) and
[Bangla operator runbook](../guideline/acquisition-jobs.md). Docker: 101 passed,
2 macOS-font tests skipped. The prior verified Q&A feature is integrated into remote
`dev` by merge `76674fc`; `main` has not been released with these new milestones.

Latest development milestone: **2026-11-04 verified Q&A workspace**, implemented on
`feat/verified-qa-workspace`. See the [implementation plan](verified-qa-workspace-plan.md),
[verification report](verified-qa-workspace-review-2026-11-04.md) and
[Bangla operator runbook](../guideline/verified-qa.md). Docker checks: 84 passed,
2 macOS-font tests skipped; source approvals and real-corpus evaluation remain pending.
The release milestone below retains its original context.

Updated: 2026-11-03 (Asia/Dhaka). Milestone: PRs #1-#5 release integration.
Integration branch: `dev`. Release branch: `main`.
See the [release review and verification](release-review-2026-11-03.md) for the
combined scope, corrections, checks and remaining limitations. Earlier milestones below
retain their original results and context.

## Existing baseline

Code exists for Next.js/FastAPI, SQLAlchemy/Alembic, Docker Compose, MCP server/client,
page-preserving PDF ingestion, optional BGE-M3 vectors, PostgreSQL hybrid retrieval,
LangGraph Q&A, citation validation, metadata audit-chain verification and synthetic
regex PII masking. These are development capabilities, not completed government workflows.

At this milestone's start, the source register contained only its header,
`data/raw/` contained no PDFs and `eval/golden_qa.jsonl` was empty. No corpus evaluation
or accuracy result was available.

## Source acquisition milestone

Implemented:

- Explicit Cabinet Division/MoPA source policy and publisher-linked storage exception.
- Bounded static-HTML PDF discovery, publisher HTML/text snapshots and PDF downloader.
- Robots checks, throttling, timeouts, connection retries, redirect and size checks.
- Original file/checksum/provenance and pending-review candidate CSV; no automatic approval.
- Per-page UTF-8 JSONL/text exports and empty/damaged-text diagnostics.
- Ingestion rejects partial extraction; review/OCR states are explicit.
- Isolated Docker `tools` and `test` profiles.
- Canonical scope/stack, branch/commit guidelines and ordered backlog.

## Verification evidence

Executed on 2026-11-02 using Docker Linux containers:

| Check | Actual result |
| --- | --- |
| `docker compose --profile tools --profile test build tools test` | Both images built successfully with locked dependencies |
| `docker compose --profile test run --rm --no-deps test` | **37 passed, 1 skipped** (5.14 seconds); the skipped PostgreSQL test requires `TEST_POSTGRES_URL` |
| `docker compose --profile test run --rm --no-deps test python -m ruff check apps/api services eval` | All checks passed |
| `docker compose config --quiet` | Passed |
| `git diff --check` | Passed |
| Cabinet discovery (`--max-pages 3`) | Three actual pages visited; ten unique PDF candidates; detail metadata preferred over archive metadata |
| MoPA discovery (`--max-pages 3`) | Initial live discovery succeeded; a later archive request returned HTTP 500 and stopped explicitly |
| Actual Cabinet and MoPA detail-page downloads | Both succeeded; PDF, SHA-256, source snapshot, page exports and pending-review records saved locally |

Offline tests use synthetic responses/PDFs and cover URL/redirect restrictions,
robots denial/unavailability, declared and streamed size limits, linked-only
attachments, deduplication, changed editions, pending-review exclusion, approved
storage URL compatibility, invalid/encrypted PDFs, partial extraction and Bengali
quality heuristics. Existing API/MCP/citation/audit regression tests also passed.

## Actual source quality observations

| Local source ID | Document | Pages | Extraction result |
| --- | --- | --- | --- |
| `CAB-001` | সেবা সহজীকরণ নির্দেশিকা, ২০২৬ | 45 | `needs_review`: selectable text exists but sampled Bengali is garbled; 44 pages trigger low-Bengali-text warnings |
| `MOPA-001` | জনপ্রশাসন প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা, ২০২৩ (সংশোধিত) | 2 | `needs_ocr`: no selectable text |

Both records remain `pending_review` in `data/processed/source_candidates.csv`.
`data/source_register.csv` still has only its header; nothing was automatically
approved/indexed. Raw PDFs and generated reports remain local and git-ignored.
The later MoPA detail-page download succeeded despite the archive's transient failure.

This verifies collection and extraction diagnostics, **not** usable Bengali text for
these two documents. OCR/text-quality work and manual source verification are the
next dependency. No real-model Q&A evaluation or production deployment was performed
in this milestone. This milestone targets `dev`; releasing it through `main` is a
separate later decision.

### Collector pagination and retry fix

Branch: `fix/collector-pagination` (2026-11-02). Both archives list 10 rows per page
("দেখছেন ১ থেকে ১০ পর্যন্ত, মোট ২৬ এন্ট্রি"), so `discover` saw 10 of 26 Cabinet and
10 of 23 MoPA entries. It now follows `?page=N` (robots.txt allows it) until the
listed total, keeps each row's memo number and listing date as `listed_memo_number`
and `listed_on_site` (never `published_on`), retries 429/5xx at most twice, and
writes PDFs through a `.part` rename.

Live check with `--max-pages 40`: Cabinet 26/26 entries over 3 archive pages (29 pages
visited, 26 PDF candidates); MoPA 23/23 entries (26 pages, 24 PDFs, one entry has two).
Both candidate sets match a separate row-by-row inventory of the same archives.
`pytest`: 50 passed, 1 skipped (PostgreSQL) on macOS; Ruff passed; Docker `test`
profile not run. The pagination test fails when rows are counted by links instead
of rows, the bug found during the live check (each row links a file and a detail page).

## Bengali OCR follow-up

The native Cabinet text export was confirmed garbled against a rendered PDF page.
Added opt-in Tesseract `ben+eng` OCR to the Docker tools image. API runtime images
remain separate. `--ocr auto` replaces missing/short/suspicious text from rendered
pixels, while `--ocr always` forces OCR. Original PDF bytes and per-page native text
are retained. Preview selection preserves original page numbers and writes a
separate `partial` report. OCR outputs always require human review.

Verification with the OCR-equipped container:

- Backend suite: **45 passed, 1 skipped** (7.86 seconds), including a real Tesseract
  subprocess smoke test with installed Bengali/English language data.
- Backend Ruff lint: all checks passed.
- Cabinet: all 45 pages OCR-processed; complete `.txt`, `.pages.jsonl` and `.json`
  exports regenerated. The sampled cover and second-page prose are readable Bengali;
  spelling/word errors remain and the complete document is not manually certified.
- MoPA: both scanned pages OCR-processed with nonempty text exports.
- Both complete reports remain `needs_review`; source approval is unchanged.

See the [OCR commands](../guideline/source-pipeline.md#repair-scanned-or-garbled-bengali-text-with-ocr).
Recognition confidence is not an accuracy score. Review tables, names, dates and
numbers against the original PDF. The indexer still reads native PDF text, so reviewed
OCR artifact ingestion remains pending. This milestone repairs text exports only.

## Bengali OCR quality and speed fix

Branch: `fix/ocr-bengali-quality` (2026-11-02). Findings and changes:

- Tesseract given `-l ben+eng` without `ben` data warns, drops `ben` and exits 0
  (reproduced with Homebrew Tesseract 5.5.1). The earlier real-Tesseract test passed
  on such a machine. OCR now checks `--list-langs` first and also rejects
  "Failed loading language" output; that test skips with the reason when `ben` is absent.
- A Bengali PDF typeset with HarfBuzz shaping (synthetic text, macOS Kohinoor Bangla)
  extracted natively as visual-order text such as `িনেjদিকাশ`, yet was reported
  `extracted` and would have been indexed. The new `broken_bengali_text_review`
  check found 198 broken sequences on its first page; OCR text had none.
  On about 150,000 characters of two plain-text Bengali Wikipedia extracts,
  split at whitespace into 53 page-sized chunks, it reported no sequences; nor on
  unhyphenated acronym + suffix forms common in policy text (`ICTর`, `SDGতে`, `e-GPতে`).
- TSV output without its header (for example, missing tessdata `configs`) now fails
  instead of returning empty text.
- OCR runs pages in parallel single-threaded Tesseract processes and sends
  uncompressed PNM (identical OCR text to PNG; about 1 ms instead of 54 ms to encode).

Measured on a 10-core Mac, 8-page synthetic Bengali PDF, tessdata_fast `ben`,
300 DPI, `--ocr auto`: 1 worker 20.77 s (2.60 s/page), 4 workers 5.98 s,
8 workers 4.10 s, with identical text. Speed-up on real scans and inside Docker
is not yet measured.

Checks on macOS (not the Docker `test` profile, whose daemon was not running):
`pytest` **50 passed, 3 skipped** without `ben` data (two Bengali OCR tests and the
PostgreSQL test skipped with reasons); **52 passed, 1 skipped** with
`TESSDATA_PREFIX` pointing at tessdata containing `ben`, `eng` and `configs`.
Ruff lint passed. Behaviour change: documents whose native Bengali is broken now
stop at `needs_review` in `extract_pages` instead of being indexed.

## Git delivery policy

Commit and push each verified feature/fix branch, then merge it into `dev` with a
merge commit. Create future task branches from `dev`. Merge `dev` into `main` only
at an explicitly approved substantial release milestone. The first acquisition/OCR
delivery does not advance `main`. The duplicate `main` was removed and the original `master` renamed to
`main`, which is now the GitHub default branch; no separate `master` is retained.
See `git log --graph --oneline --all` for actual commit IDs.

## Reviewed OCR ingestion

Branch: `feat/reviewed-ocr-ingestion` (2026-11-02). Register rows may pin a reviewed
extraction report with `reviewed_text_file` and `reviewed_text_sha256` (also added to
the collector's candidate columns). The indexer then reads that report's `pages[].text`
after checking the file hash, the PDF's SHA-256 and filename, a non-partial report and
pages 1..N of the actual PDF. Migration `0002` adds `documents.text_sha256`, so a corrected
artifact re-indexes with new chunk IDs; native rows keep their previous chunk IDs.

Checks on macOS: `pytest` 59 passed, 1 skipped (PostgreSQL); Ruff passed; migration
0002 downgraded and upgraded with indexed rows on SQLite. A smoke run on CAB-008's
**unreviewed** OCR report, through a scratch register and temporary SQLite database,
indexed 10 chunks, reported `unchanged` on rerun and returned page 2 for a Bengali
query. PostgreSQL and the Docker `test` profile were not run. No real artifact has
been human-reviewed, so `data/source_register.csv` still has only its header.

## Web: verified citations and Bangla/English interface

Branch: `feat/web-citations-bangla-ui` (2026-11-03). Implemented:

- Ask the Law lists each validated citation (number, document, page, exact quote),
  links it to its evidence card and highlights the quote in the passage. Status codes
  are shown as labelled notices; "Quotes verified" states that the check covers quote
  integrity, not the legal conclusion.
- All interface text comes from one Bangla/English dictionary. Bangla is the default;
  a header toggle stores the choice in a cookie and sets `<html lang>`. All routes are
  now server-rendered on demand instead of static.

Checks on macOS: web lint, typecheck and production build passed; scratch `node:test`
of the highlight/numbering helpers (5 passed). `next start` was driven with curl and
headless Chromium against a **mock API with synthetic fixtures** (not committed):
cookie fallback, all routes, grounded/not-found/unavailable/withheld notices,
citation jump, toggle without a full reload, audit and redaction pages, 390px width,
no console errors.

Limitations: no real corpus or model output was exercised. The answer-language select
starts from the interface language but does not follow a later toggle. Bangla text can
encode the same visible character in two Unicode forms; exact-quote matching (backend
guardrail and UI highlight) does not normalize them, so check this in the first
real-model evaluation. (Both now normalize; see the quote highlight section below.)

### Integration with `dev` (2026-11-05)

`dev` (verified Q&A workspace, acquisition queue) was merged into this branch. Two
files conflicted, and both now combine the two sides:

- `ask-workspace.tsx` keeps dev's document filter, question echo, not-found hint,
  trace and source viewer, together with this branch's status notices, numbered
  citations, quote highlighting and dictionary text. Each citation is shown once.
  Answers stay hidden for `invalid_citations` and `model_unavailable`. The "View
  the original page" button opens dev's checksum-verified source viewer instead of
  linking straight to the publisher URL. The hardcoded `lang="bn"` wrapper was
  removed, because the layout sets `<html lang>`.
- `navigation.tsx` keeps the dictionary keys and adds the `/sources` link.

Checks on macOS: web lint, typecheck and production build passed; `pytest` 99 passed,
4 skipped; Ruff passed. `next start` with the locale cookie rendered `/ask` in Bangla
and in English, with the matching `<html lang>`, and `/sources` returned 200.
Answer rendering (citations, trace, source viewer) was not exercised against an API
in this check.

Limitation: dev's `source-viewer.tsx`, `acquisition-workspace.tsx` and `/sources` page
still contain only Bangla text, so they stay in Bangla in English mode. Moving that
text into the dictionary is a follow-up frontend task.

### Quote highlight follows the guardrail's normalization

dev's guardrail now accepts a quote after NFC and whitespace normalization
(`normalize_quote`). The UI highlight still required an exact match, so a quote
could be marked "Quotes verified" with nothing highlighted, for example a
precomposed `ো` against a decomposed `ে` + `া`, or a line break against a space.
`findQuote` in `apps/web/lib/citations.ts` now tries an exact match first. If that
fails, it applies the same normalization one word at a time and maps the match
back to the original text. When NFC changes a word's length, the highlight widens
to the whole word. Its whitespace set is the same as Python's `str.split()`.

Checks: a scratch `node:test` (not committed, because the web app has no test
runner), 8 passed. It covers exact matches, whitespace differences, o-kar and
nukta forms in both directions, a match starting inside a changed word, absent
quotes and overlapping quotes. It also checks parity with `normalize_quote`
output, including `\x1c`, `\x85`, `　` and `﻿`. Web lint, typecheck and
build passed.

## Acquisition runtime review

Branch: `fix/acquisition-review` from `dev` `d9390de` (2026-11-05, Windows 11 + Docker
Desktop). Isolated Compose project with PostgreSQL, migrate, MCP, API and worker:

- One database and data volume: API, MCP and worker saw the same `acquisition_jobs` rows;
  `data/local/acquisition.lock` was the same file on the host and in every container.
- API contract: new job 201, duplicate 200, same payload under a new key reused the job,
  key conflict 409, outside-policy download 422, unknown job 404, repeated cancel 200.
- Recovery: a job left `running` with exhausted attempts became `failed` /
  `worker_interrupted` and released its active key.
- Collector lock: blocks between two containers, but **not** between the Windows host
  and a container. Do not run host and Docker collectors at the same time.
- Database outage: the worker exited and stayed down after PostgreSQL returned
  ([#7](https://github.com/hasanmehediii/GovCopilot/issues/7)). Fixed: the loop now
  waits and retries on connection errors; repeated outage test kept it running and it
  processed a job afterwards. Integrity/programming errors still stop the worker.
- Follow-up fixes on the same branch: worker container restart policy without a
  disabled-feature loop ([#12](https://github.com/hasanmehediii/GovCopilot/issues/12)),
  health detail for a running MCP with a failed database query
  ([#13](https://github.com/hasanmehediii/GovCopilot/issues/13)), failure type and
  location in API logs without request text
  ([#14](https://github.com/hasanmehediii/GovCopilot/issues/14)), no stored aliases for
  keyless acquisition requests ([#15](https://github.com/hasanmehediii/GovCopilot/issues/15)),
  and the audit `checked` count with ID gaps
  ([#16](https://github.com/hasanmehediii/GovCopilot/issues/16)). The Windows/Docker lock
  gap was subsequently fixed with persistent runtime fencing; see the
  [issue #11 review](issue-11-runtime-review-2026-11-06.md).

Checks: native Windows `pytest` 98 passed, 7 skipped; Docker suite with disposable
pgvector PostgreSQL **103 passed, 2 skipped** (macOS font); Ruff, Compose config and
`git diff --check` passed. No government site was contacted and no source was approved.

## Citation quote length validation

Branch: `fix/citation-quote-length` (2026-11-06). Fixed:

- The citation guardrail previously accepted one-character or trivially short quotes
  ([#9](https://github.com/hasanmehediii/GovCopilot/issues/9)).
- `MIN_QUOTE_LENGTH = 5` is now enforced both in Pydantic's `ModelCitation.quote`
  and in `validate_citations` after Unicode/whitespace normalization (`normalize_quote`).
- Quotes shorter than 5 characters (such as "the", "a", "is", single letters or padded spaces)
  are rejected even if the text appears in the retrieved source.

Checks: `pytest` 112 passed, 4 skipped; Ruff passed.

## Ingestion manifest reconciliation and metadata updates

Branch: `fix/ingestion-deapproved-and-metadata` (2026-11-06). Fixed:

- De-approved or withdrawn sources in `data/source_register.csv` are now purged from the
  database (`documents` and `chunks` tables) during ingestion reconciliation
  ([#8](https://github.com/hasanmehediii/GovCopilot/issues/8)).
- Corrected metadata (`title`, `agency`, `official_pdf_url`, `local_filename`) is now applied
  to existing documents in the database without requiring expensive re-extraction or re-embedding.
- Re-indexing with changed text or embeddings also updates all document metadata.

Checks: `pytest` 114 passed, 4 skipped; Ruff passed.

## Evaluation golden question benchmark (30 cases)

Branch: `feat/eval-golden-qa` (2026-11-06). Implemented:

- Prepared `eval/golden_qa.jsonl` containing 30 version-pinned questions:
  - 20 answerable questions with exact `document_id`, `expected_pages`, and factually verified `expected_points` derived from reviewed policies (`MOPA-001`, `MOPA-003`, `MOPA-004`, `MOPA-005`, `CAB-008`).
  - 10 unanswerable/out-of-domain questions with empty `expected_pages` to evaluate cite-or-abstain guardrails.
- Added test in `apps/api/tests/test_evaluation.py` enforcing that `eval/golden_qa.jsonl` strictly satisfies `GoldenCase` validation, case uniqueness, and the minimum 20/10 distribution.

Checks: `pytest` 115 passed, 4 skipped; Ruff passed.

## Collector runtime fencing (issue #11)

Branch: `fix/issue-11` (2026-11-06). A persistent, exclusively created runtime directory
now prevents Windows native and Linux Docker collectors from writing the same data
directory, even though their OS locks do not interoperate. Same-runtime locks still
release on process exit; switching runtime requires stopping every collector before
resetting ownership. CLI and worker reject conflicts before HTTP calls or job claims.

See the [review and branch/PR audit](issue-11-runtime-review-2026-11-06.md) for exact
verification commands, results, upgrade instructions and the integration snapshot.

## Remaining

See [the ordered backlog](roadmap.md) and the
[AIBC readiness plan](aibc-readiness.md) for the preliminary submission. In particular, real-corpus Bengali quality,
reviewed OCR ingestion/quality evaluation, complete scraper coverage,
authentication/authorization, PolicyDiff, ActionDesk,
secure PII vault, RTI workflows and production operations are not complete.

Maintain this file as a current snapshot, not a claim that all historical design
features exist. Update it with commands, results and limitations after each milestone.

## Security review and backend hardening (2026-11-06)

Akram reviewed `dev` at `ae6b7ea` (API/MCP, ingestion/RAG, web/Docker/CI). No High-severity
issue; no committed secrets; `npm audit --omit=dev` reports 0 vulnerabilities. There is no
authentication yet, which raises the impact of everything below.

Fixed on `fix/security-hardening` (backend area):

| Issue | Change |
| --- | --- |
| #25 | API refuses unknown `Host` headers (`API_ALLOWED_HOSTS`) and browser requests marked `Sec-Fetch-Site: cross-site`; MCP server always gets explicit host checks and no browser origins, including in Docker (`0.0.0.0`) |
| #26 | Newest audit event recorded outside the database (`AUDIT_ANCHOR_FILE`, per database); verify detects deleted or rewritten recent events and streams rows |
| #27 | Request bodies over `API_MAX_BODY_BYTES` (256 KB) → 413, with or without Content-Length; more than `ASK_MAX_CONCURRENT` (2) questions → 429 |
| #28 | Acquisition admission limit per 24 hours (`ACQUISITION_MAX_DAILY`, 500) → 429 `daily_limit`; at most 20 stored idempotency keys per job |
| #29 | Uvicorn access log off (`--no-access-log`); the app's own request log has no query string |

Evidence: native 168 passed, 10 skipped; Docker with PostgreSQL 173 passed, 5 skipped; ruff
clean. Live: unknown host → 400, cross-site → 403, MCP rebound host → 421 both natively and
in the Docker stack (was 200 with `0.0.0.0`); web → API → MCP still works in both.

#30 followed on `fix/docker-hardening`: API/MCP/worker/tools images run as `app` (UID 1000);
`python` and `uv` base images pinned by digest; PostgreSQL and Redis passwords come from `.env`
(`npm run setup` generates missing ones, never overwrites); `db` and `redis` refuse to start
without them; Redis requires auth. Existing volumes: documented `ALTER USER` step (tested).
Evidence: non-root Docker test image with PostgreSQL 183 passed, 5 skipped; Compose app +
acquisition stack healthy with generated passwords; `redis-cli ping` without auth → NOAUTH;
non-root write to `./data` and Tesseract work; empty passwords → `db`/`redis` exit 1.
`node:22-alpine` in `apps/web/Dockerfile` is the frontend's (reported on #34). Reported to owners: #31 grounded check
and question numbers, #32 OCR normaliser keeps no raw text (Sojib); #33 CI permissions (Sojib);
#34 web security headers and Host check (Farhan); #35 collector hardening, #36 PII formats
(Mehedi).

## Second security review and fixes (2026-11-08)

Akram reviewed `dev` at `5251b3d` (40 commits after the first review) with three parallel passes.
No High-severity issue; all earlier fixes held (Host allowlists rejected 15+ bypasses on API, MCP
and web; body limit, ask cap, CSP nonce, CI pinning). `npm audit --omit=dev` and `pip-audit`
(152 locked packages): 0 known vulnerabilities.

Fixed on `fix/security-hardening-2` (backend area):

| Issue | Change |
| --- | --- |
| #50 | Missing anchor with existing events → `anchor_missing` (never re-created silently); `audit:reset-anchor` command (refuses a broken chain); entries record the genesis hash and verify checks every URL spelling of the same chain; anchor updates under an OS file lock |
| #51 | Redis healthcheck via `REDISCLI_AUTH` (no password in `ps`); `.env` security limits passed to containers; `**/.env` in `.dockerignore`; `.env` written with mode 0600 |
| #52 | Browser requests allowed only with `Sec-Fetch-Site` `same-origin`/`none`; security headers on every API response; `hide_parameters=True` so SQL errors never log query text |

Reported to owners: #31 reopened (grounding bypasses: negation, swapped numbers, other digit
scripts), #53 PDF sandbox privilege separation (Mehedi, Medium), #54 collector header deadline /
IPv6 / PII formats (Mehedi), #55 ReDoS, stamp render cap, indexing outside sandbox (Sojib),
#56 CI Node 20 / persist-credentials / fetch_sources (Sojib), #57 web runtime file ownership (Farhan).
