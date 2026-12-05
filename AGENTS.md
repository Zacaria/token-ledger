# AGENTS.md

Guide for coding agents (GitHub Copilot, Codex, Claude…) and people working on Token Ledger.
The README explains the product and how to run it; this file says how to change it safely.

## What this is

A Django API + React (Vite, shadcn/ui, Motion) app that compares LLM inference prices.
PostgreSQL 16 caches provider quotes. The same Django process serves the built UI, the public
API (`/api/v1/…`), an MCP endpoint (`/mcp`) and the VitePress docs (`/docs/`).

## Layout

| Path | Contents |
| --- | --- |
| `backend/ledger/` | Django app: `pricing.py` (quotes, cache), `catalog.py` (model search), `provider.py` (InferIndex client), `reads.py` (reads shared by HTTP and MCP), `urls.py` (routes, views), `mcp.py`, `limits.py` (rate limits), `models.py`, `migrations/` |
| `backend/shared/` | Data kept across releases: price history, share links |
| `backend/migrate.py`, `backend/retire.py` | Prepare a release schema; drop an old one |
| `backend/tests/` | Python tests (need PostgreSQL and the fixture server) |
| `frontend/src/` | React UI; `frontend/tests/*.test.tsx` (Vitest) and `*.spec.ts` (Playwright) |
| `docs/` | User docs (VitePress) and `docs/public/openapi.yaml` |
| `inspector/` | Build of the MCP Inspector web client served at `/inspector/` |
| `mock/` | Fixture server replaying recorded InferIndex answers (`mock/snapshots/`) |
| `contracts/` | JSON schemas the tests check answers against |
| `infra/`, `.github/workflows/release.yml`, `scripts/release.sh`, `railway.json` | Deployment, explained in `DEPLOY.md` |

## Commands

- Run the app on Windows, macOS or Linux: `docker compose up --build`, then http://localhost:8000.
- Full Linux check (same as the `Linux` CI job): `make ci`.
- Native checks without Docker (same as the `Windows` CI job): see « Native checks without Docker » in the README.
- Format: `uv run ruff format .` in `backend/`, `npx prettier --write src tests` in `frontend/`.

## Rules

1. One change per branch and per pull request. Never push to `main`: it only accepts
   squash-merged pull requests with both CI checks (`Linux`, `Windows`) green and one approval.
2. Keep the PR small and fill in its template.
3. Add or update a test for every behaviour you change. Tests use the fixture server only,
   never the real InferIndex API.
4. Model change → generate the migration (`uv run python manage.py makemigrations ledger` in
   `backend/`) and commit it in the same PR.
5. API or MCP change → update `docs/api.md` / `docs/mcp.md` and `docs/public/openapi.yaml` in the same PR.
6. Code must run on Windows and Linux: `pathlib` for paths, no shell-only steps in app or test
   code, LF line endings (`.gitattributes` enforces them).
7. Never commit secrets, `.env` files or personal data. The repository is public.
8. Leave deployment files (`infra/`, `release.yml`, `scripts/release.sh`, `railway.json`) alone
   unless the issue asks for it.
