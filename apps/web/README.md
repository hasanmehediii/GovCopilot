# Next.js frontend

From the repository root: `npm ci`, `npm run setup`, then `npm run dev`.
Frontend only: `npm run dev:web`.

Next.js App Router, React, TypeScript, Tailwind CSS, ESLint, shadcn-compatible
components, Lucide icons, and local Noto Sans Bengali fonts are configured.
The `/api/*` rewrite targets FastAPI at port 8000. Docker builds set `API_URL`
to the internal API service. No secrets are exposed through NEXT_PUBLIC variables.

The header's documentation link opens the web project's `/docs` page on the same
origin (locally, `http://127.0.0.1:3000/docs`). The developer API reference lives
inside that guide's operator section. Set `API_DOCS_URL` in the web server
environment when the browser reaches Swagger at a different address. It defaults to
`http://127.0.0.1:8000/docs` for local development. In Docker, pass this variable
to the web container using the browser-facing URL.

Routes: `/dashboard`, `/docs`, `/ask`, `/sources`, `/rti`, `/simplify`, `/audit`, `/admin`, `/login`.
The login and simplify routes describe pending implementation. No fake auth or
approval workflow is presented.

`/docs` is the Bangla/English project guide, linked from the main navigation and
dashboard. It covers the problem, feature status, usage walkthrough, interactive
Q&A/source pipelines, system-design principles and service/image mapping,
safeguards, recorded evaluation, live service status,
proposed business model, roadmap, team and operator reference. The guide renders
without a working backend; the embedded service panel reports actual API health
or an unavailable state. Historical benchmarks and business hypotheses are
separate from live metrics. Content and its source trail are maintained in
`lib/docs-content.ts` and should be updated when implementation or acceptance changes.

Checks: `npm run lint`, `npm run typecheck`, `npm run build`.

Frontend regression tests from the repository root:
`npm run test --workspace @govcopilot/web`.
These use Node's built-in test runner and the existing TypeScript dependency;
they cover transport errors, request compatibility, dictionary parity and citation
highlighting. They do not replace browser or real API/MCP/model acceptance checks.
The explicit test filenames avoid depending on shell/Node wildcard expansion on
Windows. The existing frontend CI job runs this command as well.

## Local web boundary and slow answers

`npm run start --workspace @govcopilot/web` binds to `127.0.0.1`, as development
already does. The Dockerfile explicitly overrides the container listener to
`0.0.0.0`; Compose continues publishing port 3000 only on host loopback. The web
boundary accepts `localhost`, `127.0.0.1` or `[::1]` Host authorities with an
optional valid port. On Vercel it additionally accepts the exact deployment,
branch and production domains supplied by Vercel's system environment variables.
Additional custom domains can be listed in `WEB_ALLOWED_HOSTS` (comma-separated
hostnames without schemes or ports). Forwarded headers cannot add trusted hosts.
Authentication and backend authorization remain unimplemented.

`proxy.ts` checks every path, including API rewrites and assets, before routing.
Pages receive a fresh nonce CSP for Next hydration, self-hosted fonts/styles and
checked blob PDF frames. Framing the app is denied; referrers are suppressed and
MIME sniffing is disabled. Development alone permits eval, inline styles and local
HMR WebSockets. These controls do not replace backend permissions or source checks.

The Next rewrite's upstream inactivity timeout is 180 seconds, covering the
115-second CPU response reported in #23 with margin. It is not an unlimited wait
or an overall model execution budget. Restart/rebuild Next after config changes;
Docker uses the same configuration. `API_URL` is baked into rewrite destinations
at build time, so build and runtime targets must agree.

`npm run test:server --workspace @govcopilot/web` builds and starts a real production
Next server with an isolated synthetic upstream, verifies a 35-second silent
answer, rejects rebinding hosts, and checks security headers/nonced hydration.
CI runs it after the regular checks. It rebuilds `.next` for a temporary upstream;
run a normal build with your intended API target before using `npm start` afterward.
For the reported upper-latency regression on PowerShell:
`$env:WEB_TEST_DELAY_MS='115000'; npm run test:server --workspace @govcopilot/web`.
This suite needs no real API/model/worker or new dependencies and does not establish
real-corpus answer quality or Docker runtime acceptance.
Set `WEB_TEST_MODE=development` to exercise the same HTTP boundaries through
`next dev` (including its development-only CSP allowances) instead of building and
starting production. Do not run build/server suites concurrently against `.next`.

## Deploy the UI to Vercel

Import the GitHub repository as a Next.js project with Root Directory `apps/web`.
Enable **Include source files outside of the Root Directory in the Build Step**
so the root npm workspace lockfile is available. Use `npm ci` for installation,
`npm run build` for the build command, and leave the output directory at the
Next.js default. The default supported Node.js version meets the project's
`>=20.9.0` requirement. No Python setup, Docker, database or model is needed to
build and render the UI.

For the first UI-only deployment, set `WEB_UI_ONLY=true` for Production and
Preview, leave `API_URL` unset, and keep Vercel's system environment variables
enabled. `/dashboard`, `/docs`, `/ask` and the other pages render; `/api/*` returns
JSON HTTP 503 so the existing UI reports that services are unavailable. The build
omits API rewrites. Vercel also defaults to this mode when `API_URL` is absent.
Never use a localhost address as the API target on Vercel.

After deploying a reachable backend, remove `WEB_UI_ONLY` or set it to `false`,
set `API_URL=https://your-api-host` (without `/api`), and set
`API_DOCS_URL=https://your-api-host/docs`. Rebuild/redeploy because rewrites bake
in the API target at build time. Configure the backend's allowed host and access
policy for that deployment before connecting it. API requests stay same-origin
through the Next.js rewrite. Vercel's proxy/function duration limits also apply;
the local `proxyTimeout` does not override the hosting platform's limits.

Browser focus regression: `tests/browser/source-viewer-focus.mjs` exports
`verifySourceViewerFocus(page, labels)` for the connected browser tool's
Playwright-compatible API. Start `/ask` against an isolated synthetic API, submit
a grounded fixture with citation/evidence source buttons, and pass the current
locale's `open`, `viewer`, `savedPdf`, and `close` labels. The check exercises opening,
same-page reopening without refetch, Escape, closing and trigger focus return.
It requires an actual browser and is separate from the Node/CI unit suite; no new
browser-testing dependencies are installed. A failing assertion must be reported.

Farhan's initial and post-change `/ask` and `/sources` checklists are in
`docs/status/farhan-frontend-verification-2026-11-06.md` at the repository root.
