# Phase 1 independent engineering review — 20 November 2026

Branch: `fix/phase1-verification`, based on `dev` / `fbba567`.

Phase 1 is **not complete**. The existing runtime, index lifecycle and evaluation
implementation cover the seven engineering work areas, but the roadmap's
reviewer-approved release benchmark has not passed. This review does not confer
label, answer, domain or government approval.

## Findings fixed

1. Reranking compared candidate evidence after the worker had already received
   the original objects. In-place changes could evade the integrity check and
   reach answer generation. The worker now receives independent deep copies;
   failures retain the original source evidence. Regression coverage includes
   replacement and in-place mutation.
2. The release gate recorded source versions but never compared them with the
   code being approved. It now rejects stale evaluation/runtime/dependency hashes.
   MCP configuration and individual API answers expose the served source and lock
   hashes, so an old API cannot silently borrow the new MCP's provenance. Source
   hashing normalizes checkout line endings and works without Git in images.
3. Answer approval accepted any nonempty timestamp. Label and answer reviews now
   require a valid, timezone-aware time that is not in the future.
4. NaN, infinity, booleans and invalid/out-of-range recall values could evade
   threshold comparisons. The gate now fails closed. False-confident answers,
   citation-integrity failures and failed rows cannot hide behind a clean summary.
5. The new dataset validation requires the public source register, but the Docker
   test image did not include it. The test stage now copies that one public file.
   Git's absence in the runtime/test image no longer breaks provenance collection.
6. Compose did not forward the optional total generation budget. It now does;
   an unset/empty optional value preserves the provider's original budget.

The original uncommitted Phase 1 implementation is retained on this branch with
these corrections. Secrets, PDFs, databases, caches and model assets are excluded.

## Verification

- Backend: **391 passed, 11 skipped**, 94.17 seconds, using
  `npm test -- -p no:cacheprovider --tb=short -ra
  --junitxml=data/local/phase1-review-pytest.xml`. Skips are three PostgreSQL,
  three container-fencing, four Tesseract and one macOS-font checks.
- Ruff, ESLint and TypeScript checks passed.
- Frontend unit/security tests: **21 passed**.
- Release workflow logic: **22 passed**.
- Real production Next.js build/server boundary: **6 passed** (five nested
  scenarios plus their parent). Includes a response after the old 30-second
  proxy cutoff, API-down documentation, UI-only mode, Host rejection and CSP.
- All three Compose combinations parsed successfully: base, GPU and GHCR.
- Dataset validation: **68 cases valid**, with reviews explicitly pending.
- Comparison and release gate: each intentionally exits **1** for missing quality
  evidence; neither is counted as a passing test.

Local Docker Engine was unavailable. PostgreSQL, container fencing and installed
OCR/font checks are skipped locally; hosted CI is needed to exercise its
disposable PostgreSQL and Linux Docker/OCR environments. No test was pointed at
the live Neon database.

## Measured acceptance gaps

Fresh [comparison](../../eval/reports/phase1-review-comparison.json) and
[release gate](../../eval/reports/phase1-review-release-gate.json):

| Evidence | Actual result |
| --- | --- |
| Lexical expected-page recall@5 | 47.73% overall; Bangla 90.91%; English 4.55% |
| Lexical MRR | 0.3890 |
| Hybrid / hybrid with reranking | Ineligible; metrics null, 68 failures each |
| Model provisioning | No torch, transformers or sentence-transformers installed; no compatible active index |
| Label reviews | 0/68 approved; existing pending template preserved |
| Independent holdout | Pending; current splits contain previously inspected material |
| Full actual answer benchmark and human/domain answer approval | Pending |
| Release approval | `false` |

These are candidate page-label measurements on an isolated SQLite public corpus,
not PostgreSQL production performance or proof of answer correctness. The earlier
single-sample model smoke report remains historical evidence, not a new full
answer evaluation. Defaults remain lexical, with repair and reranking opt-in.

## Deployment decision

**Do not merge this branch into deployment-connected `dev` yet.** The user's merge
condition was "if all ok"; quality acceptance and a rehearsed migration rollout
are still outstanding. Pushing this review branch does not change `dev`.

The existing Render start command runs Alembic before starting the replacement
API/MCP. Migration `0005` is additive, but the currently deployed code checks for
an exact schema head (`0004`). If both releases share a database, the old instance
can report `migration_required` as soon as the replacement migrates, before the
replacement is ready. Reverting to the original code has the same readiness
problem. Additive DDL alone does not establish a no-downtime rollout.

Required before promotion:

1. Complete model comparison, independent label/answer review and a genuinely
   unseen holdout. Resolve the measured English retrieval gap without tuning on
   the held-out test set or relaxing grounding checks.
2. Verify the hosted CI run on this branch, including PostgreSQL migration round
   trips, container tests and OCR.
3. Rehearse against a separate database a compatibility deployment based on the
   old release, accepting both the explicitly verified `0004` and additive `0005`
   schemas. Deploy and verify that bridge before applying `0005` to a shared live
   database. Keep a rollback target that also accepts `0005`. Do not blanket-accept
   unknown future schemas or drop live tables as an incidental rollback.
4. Verify backup/restore and the provider's replacement/health behavior, then
   promote with embeddings, reranking and answer repair disabled initially. Check
   readiness, source PDFs, grounded answers and empty-evidence abstention.

Read-only checks of the existing Vercel deployment returned `/ask` HTTP 200,
`/api/health` HTTP 200 and `/api/ready` HTTP 200 with `status=ready`. The first health
request timed out; a later retry succeeded. No deployed environment, live schema,
corpus, audit anchor or hosting setting was changed by this review.
