# Next.js frontend

From the repository root: `npm ci`, `npm run setup`, then `npm run dev`.
Frontend only: `npm run dev:web`.

Next.js App Router, React, TypeScript, Tailwind CSS, ESLint, shadcn-compatible
components, Lucide icons, and local Noto Sans Bengali fonts are configured.
The `/api/*` rewrite targets FastAPI at port 8000. Docker builds set `API_URL`
to the internal API service. No secrets are exposed through NEXT_PUBLIC variables.

Routes: `/dashboard`, `/ask`, `/rti`, `/simplify`, `/audit`, `/admin`, `/login`.
The login and simplify routes describe pending implementation. No fake auth or
approval workflow is presented.

Checks: `npm run lint`, `npm run typecheck`, `npm run build`.

Frontend regression tests from the repository root:
`npm run test --workspace @govcopilot/web`.
These use Node's built-in test runner and the existing TypeScript dependency;
they cover transport errors, request compatibility, dictionary parity and citation
highlighting. They do not replace browser or real API/MCP/model acceptance checks.
The explicit test filename avoids depending on shell/Node wildcard expansion on
Windows. The existing frontend CI job runs this command as well.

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
