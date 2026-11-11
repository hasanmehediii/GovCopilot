# Development workflow

## Branches

Use this integration flow:

```text
feat/*, fix/*, docs/*, chore/* -> dev -> main
```

- `dev` is the integration branch for every feature and fix. Keep it runnable.
- `main` is the stable release branch. Merge `dev` into it only at an explicitly
  approved, tested release milestone; a feature merge does not trigger a release.
- Start short-lived `feat/<task>`, `fix/<issue>`, `docs/<topic>` or
  `chore/<maintenance>` branches from the latest `dev`.
- The original `master` was renamed to `main` locally and on GitHub; the duplicate
  `main` was removed before the rename. There is no separate `master` branch.
- `main` receives approved, tested releases from `dev`. The GitHub default branch
  is currently `dev`; feature work integrates there. PRs #1-#5 form the
  2026-11-03 release milestone. Explicitly check out `dev` for development.

```powershell
git status --short
git fetch origin
git switch dev
git pull --ff-only origin dev
git switch -c feat/next-small-task
```

Do not discard another person's changes, rewrite shared history or mix unrelated
features into a branch. A local branch/commit does not publish anything.

After committing and verifying a feature, push its branch and merge into `dev`
with a merge commit so the feature's history remains visible:

```powershell
git push -u origin feat/next-small-task
git switch dev
git pull --ff-only origin dev
git merge --no-ff feat/next-small-task
git push origin dev
```

For an approved release, open a `dev` -> `main` pull request and merge it after CI
passes. Successful CI on the resulting main commit automatically creates the next
`GovCopilot V<N>` release and publishes the API, web and OCR images to GHCR. See
[release and recovery instructions](releases.md). Direct main pushes do not create
releases. Do not merge directly from a feature or fix branch into `main` or
force-push shared branches.

## One task at a time

Write the task's scope, input/output, affected files, acceptance criteria and required
verification in [the backlog](../status/roadmap.md). Implement the smallest useful
slice, inspect the diff, run the relevant checks, and record actual results.

Use commits such as:

```text
feat(ingestion): collect publisher-linked PDFs for human review
fix(extraction): reject partial extraction before indexing
docs(status): record verified milestone and remaining work
```

Stage explicit paths after reviewing them. Keep `.env`, raw PDFs, HTML snapshots,
generated text, databases, models and credentials out of commits. Commit source
metadata only after checking its public provenance and reuse constraints.

## Validation and review

Run backend checks in Docker from the repository root:

```powershell
docker compose --profile test build test
docker compose --profile test run --rm --no-deps test
docker compose --profile test run --rm --no-deps test python -m ruff check apps/api services eval
docker compose --profile tools build tools
docker compose config --quiet
```

Run frontend lint/typecheck/build when frontend code changes. Test PostgreSQL changes
against a disposable PostgreSQL database/schema as well as applicable unit tests.
The optional existing PostgreSQL test requires `TEST_POSTGRES_URL`; a skipped test
must not be reported as passing.

Before merging, review provenance, negative paths, permissions, migrations and
failure behavior. Include validation results and limitations in the PR/commit notes.
Use a PR when a reviewer is available; a solo maintainer may explicitly authorize
a direct merge after reviewing the same evidence. Merge only the agreed scope after
checks. Pushes and merges require task/session authorization; deployment and use of
real private records are separate activities.

## Status updates

Update `docs/status/` with each milestone: date, branch, implemented work, exact
checks/results, known limitations and the next dependency. Use **implemented**,
**verified**, **pending** or **blocked** precisely. Do not mark model quality,
live source coverage or production readiness complete based on mocked tests.
