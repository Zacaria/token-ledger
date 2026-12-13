# Token Ledger

Compare what LLM inference will cost for your own workload.
Pick models, enter your token volumes, read the monthly cost of each one.

- Production: https://token-ledger.havesomecode.io
- User docs (HTTP API, MCP): [`docs/`](docs/index.md), served at `/docs/`
- Deployment, releases and rollback: [DEPLOY.md](DEPLOY.md)

## Run locally

Works on Windows, macOS and Linux. Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine with Compose v2).

```sh
docker compose up --build    # open http://localhost:8000, Ctrl+C to stop
docker compose down          # remove the containers; the database volume token-ledger_ledger-db stays
```

- Change the port: set `PORT`.
- Linux/macOS shortcuts: `make up`, `make logs`, `make down`.
- Prices come from 6 recorded InferIndex quotes (December 2, 2026), replayed by `mock/server.py`. Only preproduction and production call the real provider.
- The first build needs internet access to download images and dependencies.
- Frontend hot reload: `cd frontend && npm ci && npm run dev`, with the Compose app still on port 8000.
- Docs preview: `cd docs && npm ci && npm run dev`.
- Try the API: `curl 'http://localhost:8000/api/v1/prices?model=deepseek/deepseek-v3.2'`. Routes and examples: http://localhost:8000/api/v1. MCP: `http://localhost:8000/mcp` (Streamable HTTP).

## Tests

| Command | Checks |
| --- | --- |
| `make test` | Frontend build and types, Ruff, migration drift, Python tests on PostgreSQL, contracts, React tests, Playwright (desktop and mobile) |
| `make infra-check` | Terraform format, init, validate, mocked plans (needs Terraform 1.7.5) |
| `make workflow-check` | GitHub Actions lint |
| `make ci` | All three. The `Linux` CI job runs exactly this. |

- `make ci` starts its own throwaway Compose project on an internal network, so it can run next to the app.
- Tests never call the real InferIndex API.
- Playwright drives the shipped UI through Gunicorn: input validation, switching quotes, estimate updates, workload reset, no horizontal overflow, no external browser requests.

### Native checks without Docker (Windows or Linux)

The `Windows` CI job runs these. You need [uv](https://docs.astral.sh/uv/), Node 22 and PostgreSQL 16 with a `ledger` superuser (password `local-only-ledger`) owning a `ledger` database.

Set these variables (PowerShell: `$env:APP_ENV="test"`, and so on):

| Variable | Value |
| --- | --- |
| `APP_ENV` | `test` |
| `DJANGO_SECRET_KEY` | `test-only` |
| `DB_HOST` / `DB_PASSWORD` | `localhost` / `local-only-ledger` |
| `RELEASE_SCHEMA` | `ledger_tests` (tests) or `ledger_local` (running app) |
| `PROVIDER_BASE` | `http://127.0.0.1:8081` |

1. Start the fixture provider in its own terminal: `uv run --no-project python mock/server.py`.
2. In `frontend/`: `npm ci`, `npx prettier --check src tests`, `npm test`, `npm run build`.
3. In `docs/`: `npm ci`, `npm run build`, then copy `docs/.vitepress/dist` to `frontend/dist/docs`. From the repo root: `node inspector/build.mjs frontend/dist/inspector`.
4. In `backend/`: `uv sync --frozen`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run python manage.py makemigrations --check --dry-run`, `uv run python -m unittest discover -s tests -v`.
5. Browser tests: set `RELEASE_SCHEMA=ledger_local`, then in `backend/` run `uv run python migrate.py` and `uv run python manage.py runserver 127.0.0.1:8000`; in `frontend/` run `npx playwright install chromium` and `npm run e2e`.

## How it works

```text
Browser → React + shadcn/ui + Motion
          └─ /api/… → Django / Gunicorn → PostgreSQL 16 (cache)
                                          └─ on cache miss → InferIndex
```

One Docker image holds the React build, the Django API, the MCP endpoint and the docs. WhiteNoise serves the static files.

### The estimate

Monthly cost = 30 × daily requests × (input tokens × input rate + output tokens × output rate), with rates in USD per million tokens. The cached share of input tokens uses the cache-read rate, or the regular input rate when the provider publishes none. The comparison starts with DeepSeek V3.2, GPT-OSS 120B and Llama 3.3 70B.

### Caching and provider budget

[InferIndex](https://inferindex.dev/api) is keyless and allows 20 anonymous requests per minute.

| What | Rule |
| --- | --- |
| Catalog search | Cached 24 h per search term. Up to 50 matches plus a total count. |
| Model quote | Cached 6 h. Concurrent refreshes wait on one PostgreSQL row lock. |
| Upstream failure | 15 min cooldown per model; serves the last quote marked `stale`; 503 only when no quote exists. A partial answer still works. |
| Outbound budget | 16 requests per rolling minute, shared by all workers of a release. The first history request for a model uses it too. |
| Workload edits, switching between shown models | Zero provider requests. |

The picker filters the catalog in the browser. When the catalog is truncated, it waits 400 ms after typing, then searches the server. Save and Load keep a selection on the current device.

### Endpoints

| Route | Purpose |
| --- | --- |
| `/` | The app |
| `GET /api/models?search=…` | Search the catalog |
| `GET /api/prices?model=…` | One model's quote; without `model`, the three starter quotes |
| `GET /api/prices/history?model=…` | Daily price history |
| `POST /api/comparisons` | Save a share link: up to 20 models and a workload, 4 KB max, kept 30 days; expired links are purged on each save |
| `GET /api/comparisons/<id>` | Read a share link; `/c/<id>` opens it in the app |
| `/api/v1/…`, `/mcp` | Public API and MCP, documented in [`docs/`](docs/index.md) |
| `GET /healthz` | Readiness: checks the release schema and quote table |

The `/api/v1` routes allow cross-origin reads. Rate limits: [DEPLOY.md](DEPLOY.md#request-limits).

### Contracts and fixtures

- `contracts/` holds the JSON schemas the tests check answers against.
- `mock/server.py` accepts the same query parameters as InferIndex.
- To refresh a recording: request each tracked model once, review the new shape, update the price-dependent assertions in the same change.
- The release smoke check tests the live provider.

### Docs and MCP inspector

The app header links to the docs, Swagger UI (`/docs/swagger.html`, reading `docs/public/openapi.yaml`) and the MCP Inspector (`/inspector/`).

- `/inspector/` is the official MCP Inspector web client, already connected to `/mcp` from the browser.
- `inspector/build.mjs` downloads the pinned `@modelcontextprotocol/inspector-client` build and checks its hash. `inspector/preset.js` sets the connection; `inspector/mobile.css` stacks it on phones.
- The Inspector proxy server is not hosted, because it spawns processes.

Route or tool change → update `docs/` and `openapi.yaml` in the same PR.

## Contribuer

L'équipe travaille avec GitHub Copilot, sans connaissance de Git en ligne de commande. Une règle : **on ne modifie jamais `main` directement**. Chaque changement passe par une demande de fusion (pull request).

1. **Décrire le besoin.** Ouvrez une issue (onglet *Issues* › *New issue*) avec ce que vous voulez voir changer. Vous pouvez l'assigner à Copilot, qui prépare lui-même la pull request.
2. **Ou faire le changement vous-même.** Sur github.com, ouvrez le fichier, cliquez sur le crayon, modifiez, puis *Commit changes…* › *Create a new branch for this commit and start a pull request*. Dans VS Code, demandez à Copilot Chat : « crée une branche, fais le changement et ouvre une pull request ».
3. **Remplir la pull request.** Le modèle demande trois choses : ce qui change, comment le vérifier, et une case à cocher par point de contrôle.
4. **Attendre les vérifications.** Deux contrôles automatiques tournent seuls : `Linux` et `Windows` (5 à 15 minutes). Codex relit aussi la pull request et laisse ses remarques ; marquez chacune *Resolve conversation* une fois traitée. Pour une nouvelle relecture après des changements, commentez `@codex review`. Une croix rouge ? Ouvrez *Details*, ou demandez à Copilot dans la pull request : « corrige l'échec de la CI ».
5. **Fusionner.** Quand les deux contrôles sont verts, cliquez sur *Squash and merge*. La branche est supprimée automatiquement.

Les instructions détaillées pour les agents (structure, commandes, règles) sont dans `.github/copilot-instructions.md`.
