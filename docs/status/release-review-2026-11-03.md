# Release review: PRs #1-#5

Date: 2026-11-03 (Asia/Dhaka). User-authorized release through `dev` into `main`.

## Scope and review

Inputs were the five open pull requests, all originally targeting `main`, and the
existing `dev` integration baseline `bf6fac0`. Each PR branches from that baseline,
which also includes source acquisition and the documented development workflow.
The five branches combine cleanly with merge commits and no conflict resolutions.

| PR | Reviewed branch head | Scope |
| --- | --- | --- |
| [#1](https://github.com/hasanmehediii/GovCopilot/pull/1) | `4d5564b` | Bengali extraction diagnostics, explicit OCR language checks, bounded parallel OCR |
| [#2](https://github.com/hasanmehediii/GovCopilot/pull/2) | `eae5562` | Archive pagination and metadata, bounded HTTP retries, atomic PDF writes |
| [#3](https://github.com/hasanmehediii/GovCopilot/pull/3) | `ef3cba6` | Hash-pinned reviewed text, ingestion/reindexing, nullable migration `0002` |
| [#4](https://github.com/hasanmehediii/GovCopilot/pull/4) | `39dbfc6` | Proposed bounded agent design; does not enable or implement the agent |
| [#5](https://github.com/hasanmehediii/GovCopilot/pull/5) | `6e536ce` | Proposed competition readiness and submission plan |

Review covered provenance and path constraints, partial/stale report rejection,
source-ID/content consistency, indexing transactions, page order, concurrency bounds,
language failure behavior, retry limits, and migration compatibility. The two new
design/planning documents remain explicitly proposed. Competition-guide statements
are attributed to an uncommitted local guide and were not independently verified
as part of this engineering release review.

GitHub reported no check runs or commit status results. Its automated reviews only
reported exhausted review quota; they are not completed code reviews or approvals.
The evidence below is the locally executed release verification.

## Corrections made during integration

- Explicit OCR worker value `0` previously selected the default because of a
  truthiness check. Only `None` now selects the default; zero and out-of-range
  values are rejected. The existing concurrency test covers these values.
- Reviewed ingestion previously returned `unchanged` before rechecking the artifact
  bytes. It now validates the pinned report before that return. A regression test
  changes an already-indexed report without repinning its hash, verifies rejection,
  and confirms that the existing chunks are preserved.
- The real PostgreSQL test now downgrades and upgrades migration `0002` with document,
  chunk and audit rows present, checking row preservation and the nullable column.

Affected implementation/test files are `ocr_pipeline.py`, `embed_and_index.py`,
`test_ocr.py`, `test_reviewed_text.py` and `test_postgres.py`. No source approvals,
private records, runtime database migrations or deployment are part of this release.

## Verification

Executed against the combined implementation plus the corrections above:

| Check | Actual result |
| --- | --- |
| `docker compose --profile test --profile tools build --quiet test tools` | Both images built with locked dependencies and Bengali/English Tesseract data |
| Full Docker pytest suite with `TEST_POSTGRES_URL` pointing to a disposable pgvector PostgreSQL container | **71 passed, 2 skipped**, 7.91 seconds |
| `docker compose --profile test run --rm --no-deps test python -m ruff check apps/api services eval` | All checks passed |
| `npm.cmd run lint --workspace @govcopilot/web` | Passed |
| `npm.cmd run typecheck` | Passed |
| `npm.cmd run build` | Production build passed; all 10 static pages generated |
| `docker compose config --quiet` | Passed |
| `git diff --check` | Passed |

The full test command was:

```powershell
docker run --rm --network container:govcopilot-pr-review-pg --env TEST_POSTGRES_URL=postgresql+psycopg://review:review_only@127.0.0.1:5432/review govcopilot-test python -m pytest -q -rs
```

The named database was created only for these checks, without published ports and
with its data directory in temporary memory. It does not use the project's database.
The two skipped tests require the macOS Kohinoor Bangla font and cannot run in this
Windows/Linux Docker environment. Real Tesseract language-failure/recognition tests
and real PostgreSQL retrieval/audit/migration checks passed.

## Release criteria and limitations

The combined changes have no remaining merge-blocking findings from this review.
Preserve each PR's history through `dev`, then merge the tested release into `main`.
Verify GitHub records all five PRs as merged and that each reviewed head is reachable
from remote `main` before deleting `fix/ocr-bengali-quality` and
`fix/collector-pagination`. Keep the feature and documentation branches.

These checks establish engineering regression coverage, not an absence of all bugs.
Real-corpus OCR accuracy, model answer quality, competition requirements and production
readiness remain outside the verified results. Migration `0002` must be applied by
the operator before running this version against an existing runtime database.
