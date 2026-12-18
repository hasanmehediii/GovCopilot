# Releases and container publishing

Promote a tested milestone from this repository's `dev` branch into `main`. A
pull request with a merge commit keeps the integration history visible. A Git
fast-forward keeps both branches on the same commit.

1. CI checks the proposed merge: Python 3.11/3.13 lint and tests, real PostgreSQL
   migrations/retrieval/queue tests, Bengali/English OCR, ESLint, TypeScript, web
   regressions, production build/server tests, release automation tests, workflow
   syntax, Compose profiles and GPU configuration, and all four Docker targets.
2. Promote `dev` after checks pass. CI runs on the exact committed `main` revision.
   Each main push gets its own CI concurrency group.
3. `Release` handles that successful push CI completion. It verifies a merged
   same-repository `dev` → `main` PR, a main fast-forward to a commit in `dev`
   history, or a two-parent Git merge that brings new `dev` history into `main`.
4. It reserves `v1`, `v2`, `v3`, etc. and creates a draft named `GovCopilot V1`,
   `GovCopilot V2`, etc. Git tags cannot contain spaces; the human release title can.
   Numbers increase from the largest existing `vN` tag. Atomic tag creation handles
   simultaneous merges; an interrupted release keeps its number. The draft starts
   with commit messages (subjects and bodies) since the preceding ancestor `vN`
   tag; the first version includes the full commit history. Edit these notes in
   GitHub's release editor whenever needed. Retries and publication preserve edits.
5. The reusable `Publish GHCR containers` workflow publishes three Linux amd64
   images using the tested SHA, then the draft becomes a published release with
   those change notes and container references:

   | Image | Used by |
   | --- | --- |
   | `ghcr.io/hasanmehediii/govcopilot-api:v1` | API, MCP server, migration task |
   | `ghcr.io/hasanmehediii/govcopilot-web:v1` | Web interface |
   | `ghcr.io/hasanmehediii/govcopilot-ocr:v1` | Acquisition worker, OCR tools |

Images also have `sha-<full commit SHA>` tags, source/revision labels, build
provenance and SBOM attestations. Use an explicit `vN` tag or digest for deployments;
there is no moving `latest` container tag. Releases and images are never generated
for every individual feature commit inside a promotion.

The workflows use the repository's automatic `GITHUB_TOKEN`; no PAT or Docker Hub
secret is required for publishing. Repository/organization policy must permit
Actions, release writes and GHCR package writes. Existing packages must grant this
repository Actions access. Package visibility follows GitHub settings; publishing
does not make a private package public. All third-party actions are pinned to
verified commit SHAs. The uv version matches the API Dockerfile.

The release workflow must exist on the GitHub default branch for `workflow_run`
events. This repository currently uses `dev` as its default branch. If that setting
changes, keep the workflow on the new default branch as well. The container workflow
is explicitly called because tags/releases created by `GITHUB_TOKEN` do not trigger
ordinary downstream tag or release workflows.

## Run a published version

Keep the normal `.env` setup and reviewed corpus/data volume from the
[Docker instructions](../../README.md#run-with-docker-compose). Published images do
not include local secrets, downloaded source PDFs, databases or models. Ollama still
needs the configured models.

For private GHCR packages, first authenticate using a token with `read:packages`:

```powershell
$env:GHCR_TOKEN | docker login ghcr.io -u YOUR_GITHUB_USERNAME --password-stdin
```

Then select a published version (PowerShell):

```powershell
$env:GOVCOPILOT_VERSION = "v1"
docker compose -f docker-compose.yml -f docker-compose.ghcr.yml --profile app pull
docker compose -f docker-compose.yml -f docker-compose.ghcr.yml --profile app up --no-build -d
```

Add `--profile acquisition` to both commands when enabling the acquisition worker.
Forks can set `GHCR_REPOSITORY` to the lowercase `owner/repository` package prefix.
Infrastructure images, passwords, migrations, volumes and model setup remain managed
by the base Compose configuration. Newer versions may include database migrations;
take a database backup and read release notes before upgrading or rolling back.

## Recover a failed release

In Actions, open the failed **Release** run and choose **Re-run all jobs**. The same
merge SHA reuses its reserved tag and draft, rebuilds its images, and publishes only
after every image succeeds. A published version is a no-op on rerun. Do not delete
or move tags to repair publishing. If main CI itself failed, fix the issue through
`dev` and promote again, or rerun the original push CI after fixing external issues.
If a promotion passed push CI but still needs to be published, open
**Actions → Release → Run workflow** and select `main`. This checks the current
main commit for a successful push CI run and applies the same promotion and
version checks as the automatic run.

Draft releases are found through the authenticated release list because GitHub's
by-tag release endpoint only returns published releases. A draft remains editable
while containers build; it becomes visible as `GovCopilot V<N>` on the Releases
page after publication. The Tags page continues to show the Git ref `vN`.

GitHub's behavior is documented in [workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)
and [triggering workflows with GITHUB_TOKEN](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow).
