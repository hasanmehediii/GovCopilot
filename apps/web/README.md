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
