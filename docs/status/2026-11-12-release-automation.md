# Preliminary submission release automation — 2026-11-12

Implemented sequential `GovCopilot V<N>` releases for verified, same-repository
`dev` -> `main` PR merges. The exact merge commit must pass push CI. The release
workflow reserves an atomic `vN` tag/draft, explicitly calls the reusable GHCR
publisher, and publishes the release only after API, web and OCR images succeed.
Retries reuse versions. Feature commits and direct main pushes cannot release.

Expanded CI with Python 3.11/3.13, real PostgreSQL migration/retrieval/queue checks,
Bengali/English OCR packages, workflow linting, Compose/GPU/GHCR validation, Docker
build/runtime tests and JUnit artifacts. Removed unused heavyweight ML extras and
the duplicate frontend build; the server regression suite builds production itself.
Pinned current action revisions and uv; added a GHCR Compose override and operator
instructions in [releases.md](../guideline/releases.md).

Local verification: Ruff, ESLint and TypeScript passed; backend 325 passed with
10 explicitly skipped (OCR/platform/PostgreSQL setup); frontend 18 passed;
production build/server suite 4 passed; release automation 16 passed; actionlint
1.7.12, all Compose variants and `git diff --check` passed. Docker Engine was not
running locally. Container and PostgreSQL checks must pass in GitHub CI before
promotion. This verifies delivery automation, not live corpus/model answer quality.
