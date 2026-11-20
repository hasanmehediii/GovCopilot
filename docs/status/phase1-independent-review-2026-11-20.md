# Phase 1 independent engineering review — 20 November 2026

This records the initial findings. See the [follow-up](phase1-followup-2026-11-20.md)
for the corrected v3 labels, quota-safe runner, compatibility bridge and new local
evaluation work. The measurements below remain historical evidence.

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
OCR/font checks are skipped locally. [Hosted CI run 44771569635](https://github.com/hasanmehediii/GovCopilot/actions/runs/44771569635)
passed **all nine jobs** on implementation commit `bbfd185`: Python 3.11/3.13,
disposable PostgreSQL, frontend, workflow/Compose validation, and API/OCR/test/web
container checks. Subsequent changes contain only review documentation/artifacts.
No test was pointed at the live Neon database.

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
| Actual candidate answer benchmark | 68 cases executed; 40 failures (37 provider rate limits, 3 rejected outputs) |
| Human/domain answer approval | Pending; hash-bound review template prepared |
| Release approval | `false` |

These are candidate page-label measurements on an isolated SQLite public corpus,
not PostgreSQL production performance or proof of answer correctness. Defaults
remain lexical, with repair and reranking opt-in.

The new [public API/MCP/Groq smoke](../../eval/reports/phase1-review-smoke.json)
passed on schema `0005`, with six documents, matching PDF hash, one grounded
sample and zero model calls for empty evidence. The separate
[68-case answer report](../../eval/reports/phase1-review-answers.json) records
3 grounded answers, 25 abstentions, 3 invalid outputs (two `model_invalid_output`,
one `unsupported_claim`) and 37 `model_rate_limited` failures. This run used paced
requests but still exceeded the configured provider's available quota. Model
processes were stopped after the run; no automatic retry or configuration change
was made. These results are not a completed quality benchmark. Its observed zero
false-confident-answer rate includes unavailable calls and must not be presented
as proof of reliable abstention or legal correctness.

[The review template](../../eval/reports/phase1-review-reviews.pending.json) binds
all labels and actual answer rows to their hashes; every approval remains pending.
The release gate was rerun with these actual artifacts and rejects the failures,
insufficient answer coverage and missing human reviews. Before repeating the
benchmark, provision an evaluation quota/account that does not compete with the
deployed service, and stop or defer the run when quota is unavailable.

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

1. Complete model comparison, a successful answer benchmark within provider
   quota, independent label/answer review and a genuinely unseen holdout. Resolve
   the measured English retrieval gap without tuning on the held-out test set or
   relaxing grounding checks.
2. Preserve the passing hosted CI evidence; rerun affected checks if runtime,
   migrations, container configuration or dependencies change.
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
The model benchmark did consume quota on the existing Groq account. Readiness
checks query model availability, not completion quota; they do not prove that
deployed generation is available while that quota is exhausted.
