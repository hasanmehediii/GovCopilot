# Issue #34 follow-up: immutable web image

Akram confirmed PR #40's Host checks, security headers and loopback startup on
`dev` at `c6cc8c6`, but explicitly kept #34 open for its added image-pin requirement.
Branch `fix/web-image-digest` starts from fetched dev `d307cb4`.

During the 2026-11-06/07 follow-up, `docker buildx imagetools inspect node:22-alpine` returned the official
Docker Hub OCI index digest:
`sha256:0e1754758c2df4cfa3e68d59e2e1b7374bb7fd9ea6328eaaacf15cc934af8202`.
Both web Dockerfile stages now use that index, preserving multiple architectures
(including Linux amd64 and arm64), the non-root runtime and Docker bind override.
An existing frontend regression now asserts both stages use the same immutable
Node 22 Alpine reference. No dependency/lockfile/backend/Compose/env changes.

The original issue #23 is already closed by Akram with real proxy evidence:
HTTP 200 after 120.3s. The returned model_unavailable status was the separate
generator timeout now tracked in #42, owned by Sojib; no new frontend status is
invented here. Open issue bodies/comments were checked for @RobBunny: #34's image
pin is the only remaining mention; #42/#43 belong to Sojib.

PR #40 evidence remains in `issues-23-34-web-review-2026-11-06.md` and its passing
post-merge CI run 42262537185. Image-manifest validation does not prove container
execution. Docker build/start, approved PDF rendering, physical-device interaction
and screen-reader acceptance remain unverified. Akram's real proxy test establishes
one live request, not blanket API/MCP/model/worker acceptance.

Do not close #34 against shared dev until this follow-up is merged; its PR links
the closing requirement and preserves these limitations.

Verification: all 14 frontend unit regressions and ESLint passed; the exact digest
resolved with `docker buildx imagetools inspect node:22-alpine@sha256:...`.
Whitespace checks passed. Only the Dockerfile, its existing regression and this
report change; no application behavior changed, so browser/HTTP suites were not
repeated for the image reference alone. Container build/start remains unverified.
