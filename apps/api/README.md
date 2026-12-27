# FastAPI gateway

Run commands from the repository root:

```powershell
npm.cmd run setup
npm.cmd run dev:api
```

Open http://127.0.0.1:8000/docs. Run MCP separately with `npm run dev:mcp`,
or start API/MCP/web together with `npm run dev`.

Dependencies and lockfile are centralized in root `pyproject.toml` and `uv.lock`.
The shared `services` package is installed alongside `app` in the root virtualenv.
Alembic: `npm run db:migrate`. Tests: `npm test`.

See the [API design](../../docs/api.md) for Q&A, section explanations, access control, source management and version review.
