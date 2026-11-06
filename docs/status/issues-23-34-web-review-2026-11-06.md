# Issues #23 and #34: web reliability and local security

Date: 2026-11-06. Owner: Farhan. Branch: `fix/issues-23-34`.
Base: `eec1cc0` from fetched `origin/dev`, containing PR #24 merge `affec49`.

## Investigation and ownership

- [#23](https://github.com/hasanmehediii/GovCopilot/issues/23): Akram reports
  CPU-only Q&A succeeds directly in 36–115 seconds but fails through Next in 30s.
  Installed Next 16.4.3 `router-utils/proxy-request.js` defaults `proxyTimeout` to
  30000ms. `next.config.ts` did not override it. Expected: return the actual API
  response for that measured latency range without changing payloads/model logic.
- [#34](https://github.com/hasanmehediii/GovCopilot/issues/34): absent web response
  security headers, arbitrary Host acceptance and a host-side `0.0.0.0` production
  listener expose the unauthenticated operator UI. Expected: deny untrusted Hosts
  before pages/API rewrites, prevent framing, restrict content, suppress referrers
  and sniffing, and use loopback by default while preserving Docker access.
- Both issues have no labels, assignees or comments at investigation time; no
  screenshot references were provided. Both explicitly concern `apps/web`.
  Backend security is Akram's separate work, already integrated through PR #37.
  No backend, MCP, database, OCR, retrieval, evaluation or contract change is needed.
- Both defects predate PR #24: its first parent already has the same missing
  timeout/headers and `next start --hostname 0.0.0.0`. PR #24 did not introduce them.

Read applicable `apps/web/AGENTS.md` (no root AGENTS file found), team allocation,
guideline README/backend contract/development workflow, roadmap, status and prior
frontend verification. Installed Next docs specify `proxy.ts` rather than deprecated
middleware, request/response CSP nonces and development-only eval/style allowances.

## Reproduction and fixes

### #23 — slow-answer cutoff

An isolated Node HTTP upstream holds its response silently while an actual
production Next server proxies a Bangla POST to `/api/ask`. Before the fix the
35-second fixture received HTTP 500 after **30028ms**. After the fix it returned
HTTP 200 after **35039ms**, preserving JSON and `X-Trace-Id`. A separate 115-second
run returned HTTP 200 after **115028ms**. Development mode passed at **35022ms**.
These are real Next HTTP/proxy tests with synthetic API responses, not model tests.

`next.config.ts` sets a bounded 180000ms upstream inactivity timeout, covering the
issue's measured CPU latency with margin. It is not an unlimited wait or a total
model execution budget. Rewrites and API schemas remain unchanged. Docker builds
consume the same config. Optional slow-answer UI text was not needed for the fix.

The initial test harness incorrectly changed API_URL only at runtime and got an
immediate 500. That was not timeout evidence: Next bakes rewrites at build time.
The corrected harness builds against its own ephemeral upstream before starting
Next; only the subsequent 30.028s result establishes baseline reproduction.

### #34 — local web boundary

Before the fix, `/ask` returned HTTP 200 for `Host: attacker.example:3000`, and
the response lacked `X-Frame-Options`. Production regression tests now verify:

- Unknown Host gets HTTP 400 on `/ask`, `/sources`, API routes and static paths,
  including when `X-Forwarded-Host` claims localhost; no request reaches upstream.
- Exact loopback authorities `localhost`, `127.0.0.1`, `[::1]` remain usable with
  valid optional ports. Unit negatives cover lookalike domains, userinfo, lists,
  whitespace, LAN addresses and invalid ports. This intentionally is a local UI;
  remote deployment needs a separately reviewed policy and backend identity.
- Every request passes `proxy.ts` before routing. A fresh cryptographic nonce
  overwrites client CSP/nonce headers, is passed to Next rendering, and appears in
  every hydration script. Nonces differ between page requests. Production has no
  unsafe-inline/eval; development alone allows eval/inline styles/local HMR sockets.
- CSP denies ancestors and objects, constrains resources to self, permits checked
  blob PDF frames, and restricts base/form targets. Response headers additionally
  set `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` and
  `X-Content-Type-Options: nosniff`. No HSTS/HTTPS upgrade is forced on local HTTP.
- `npm start` now binds to 127.0.0.1. Production startup output confirmed that
  listener. Docker explicitly supplies `--hostname 0.0.0.0`; existing Compose
  loopback port publication is unchanged. A regression checks both command forms.

## Files and test coverage

| Files | Responsibility |
| --- | --- |
| `apps/web/next.config.ts` | Bounded rewrite timeout and static security headers |
| `apps/web/proxy.ts`, `lib/web-security.ts` | Host validation and request/response nonce CSP |
| `apps/web/package.json`, `Dockerfile` | Loopback default, explicit container override, test commands; no dependency changes |
| `apps/web/tests/web-security.test.mjs` | Host-policy cases, production/development CSP and startup command assertions |
| `apps/web/tests/web-server.test.mjs` | Actual Next production/development HTTP tests with synthetic upstream, delayed response, Host fencing, headers and hydration nonces |
| `.github/workflows/ci.yml` | Run production web-server regression after existing frontend build; other jobs/triggers unchanged |
| `apps/web/README.md`, roadmap and this report | Runtime boundary, reproduction commands and verification limits |

`npm run test:server --workspace @govcopilot/web` builds production and uses a 35s
upstream by default; `WEB_TEST_DELAY_MS=115000` tests the reported upper latency.
`WEB_TEST_MODE=development` uses `next dev`. The suite rebuilds `.next` against an
ephemeral API target; perform a normal build before later app startup. Do not run
build/server suites concurrently on the same `.next`. No testing dependency added.

## Verification

| Check | Actual result |
| --- | --- |
| Frontend unit regressions | 14 passed, 0 failed/skipped; original 10 retained |
| Frontend lint and TypeScript typecheck | Passed |
| Production web-server regression, 35s | 3 nested assertions plus parent passed |
| Production web-server regression, 115s | 3 nested assertions plus parent passed |
| Development web-server regression, 35s | 3 nested assertions plus parent passed |
| Production build | Passed during both production server suites and browser setup |
| Final production server rerun after review | Passed, including 35.020s delayed response |
| Git whitespace and scope review | Passed; no backend, lockfile, env or generated artifacts included |
| CI YAML validation | Parsed; backend/Docker jobs and triggers unchanged |
| Browser against production CSP | Passed interactions below; no captured CSP warnings/errors |

Browser checks used the existing ignored synthetic fixture, never real records:
Bangla question/answer, document list, language server action, source open/reopen,
PDF blob link retention, Escape/close/trigger focus in both languages; source
candidate selection by Enter focused source-id, download submission and polling
reached human-review-required. Long text in `/ask` and `/sources` had no document
overflow at 1440/390/320px. Bengali text and narrow layout were visually inspected.
This validates hydration and controls under CSP, not authentic PDF provenance or
native PDF renderer/touch behavior. The original browser focus regression passed.

Ignored local screenshots: `.cache/issues-23-34/ask-bn-320.jpg` and
`sources-bn-320.jpg`. Temporary fixture processes/tabs are stopped after checks;
no fixture, screenshot, dependency, environment or generated file belongs in Git.

## Limitations and team handoff

- API 8000, MCP 3001 and model 11434 refused local connections. Actual CPU/model,
  retrieval/citation correctness, real worker semantics and approved PDFs were not
  tested or changed. Akram/Sojib can repeat the issue's real Q&A reproduction.
- Docker Desktop's engine pipe is unavailable, including an unrestricted check.
  Container build/start is **not run**. Docker command/config preservation is
  inspected/tested statically; container listener and slow answer acceptance remain
  for Akram's Docker environment. No backend/service was started to work around it.
- Node 22.18.0 Windows is the local test runtime; Node 20.9, physical mobile PDF
  interaction and full screen-reader acceptance are not newly verified here.
- Host fencing/CSP are defense in depth, not authentication or authorization.
  Backend security and eventual identity remain Akram's responsibility.

Both reported web code defects have before/after regression evidence. The PR is
for review, not automatic merge or a claim of production/live-service acceptance.

Final fetch found `origin/dev` advanced to `d730c77`, changing only OCR table
extraction and its backend tests. Those are teammate changes, outside this fix;
there are no upstream frontend/CI/Docker changes in that increment. PR mergeability
and CI will be checked against the latest target, without editing the OCR files.
