# Web project documentation — 2026-11-12

Implemented locally on `dev`. The project guide already had a Next.js `/docs`
route, but the prominent header link opened FastAPI's Swagger reference. The
header now opens the web guide on the same origin. Swagger remains accessible
inside the guide's operator section, using the existing `API_DOCS_URL` setting.

Expanded the Bangla/English guide with system-design principles, service
responsibilities, image/runtime mappings and deployment boundaries. Architecture,
features, usage, evaluation, roadmap and team sections remain part of the same
web page. Repository references are clickable, including the original target
system design and release instructions. The service table scrolls horizontally
on narrow viewports.

Files: `apps/web/app/layout.tsx`, `apps/web/app/docs/page.tsx`, documentation
component/styles/content, the production web-server regression suite and READMEs.
Acceptance: the web documentation link stays on `/docs`; both languages include
features, architecture and system design; rendering the guide needs no API call.

Verification: ESLint and TypeScript passed; 18 frontend unit tests passed. The
production server suite built the application and passed all four scenarios,
including both documentation locales while the synthetic API returned 503,
the 35-second proxy regression, Host rejection and nonce/security headers.
The normal application build was restored after the suite's temporary upstream.

Browser preview was unavailable because the computer/browser access host was not
connected, so screenshot and interactive visual verification remain pending.
This task does not deploy the web app or establish public-cloud readiness.
