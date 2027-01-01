# Contributing to Token Ledger

How to run, test and change Token Ledger. Product overview: [README](README.md). Rules for coding agents: [AGENTS.md](AGENTS.md). Deployment: [DEPLOY.md](DEPLOY.md).

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md) and report vulnerabilities via the [security policy](SECURITY.md).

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


## Releases

Update the version in `server.json`, then generate the new changelog entry (replace `1.0.1` with the release version):

```sh
printf '{"version":"1.0.1"}\n' > "$TMPDIR/token-ledger-version.json"
npx --yes --package conventional-changelog@8.1.3 --package conventional-changelog-conventionalcommits@10.4.3 \
  conventional-changelog -p conventionalcommits -c "$TMPDIR/token-ledger-version.json" -i CHANGELOG.md -s
```

Review and merge the version and changelog changes, then publish the release with generated notes:

```sh
gh release create v1.0.1 --generate-notes
```

## Commit messages, PR titles and lint

Every pull request is checked for its title, every commit message and the code: Ruff for Python, Biome and Prettier for JavaScript, TypeScript and CSS. The same commit and code checks run again on `main`. A Biome warning fails the check, like an error.

Run the code checks from the repo root:

```sh
npx --yes @biomejs/biome@2.6.12 lint --error-on-warnings .
npx --yes prettier@3.6.2 --config frontend/.prettierrc.json --check "**/*.{js,mjs,cjs,jsx,ts,mts,tsx,css}"
uv run --project backend --frozen ruff check .
uv run --project backend --frozen ruff format --check .
```

To format, replace `--check` with `--write` for Prettier and run `uv run --project backend --frozen ruff format .` for Python.

Optional: with [lefthook](https://lefthook.dev/) installed, `lefthook install` runs the commit message and code checks, TypeScript and actionlint on every commit and push. Commits format the staged files. Changes in `infra/` also need Terraform 1.7.5.

Use Conventional Commits: `type(scope)!: description` (scope and `!` are optional; the description must not be empty).
Types: `feat`, `fix`, `build`, `chore`, `ci`, `docs`, `style`, `refactor`, `perf`, `test`, `revert`.
Examples: `feat: add model search`, `fix: correct pricing`.

## Contribuer

L'équipe travaille avec GitHub Copilot, sans connaissance de Git en ligne de commande. Une règle : **on ne modifie jamais `main` directement**. Chaque changement passe par une demande de fusion (pull request).

1. **Décrire le besoin.** Ouvrez une issue (onglet *Issues* › *New issue*) avec ce que vous voulez voir changer. Vous pouvez l'assigner à Copilot, qui prépare lui-même la pull request.
2. **Ou faire le changement vous-même.** Sur github.com, ouvrez le fichier, cliquez sur le crayon, modifiez, puis *Commit changes…*, écrivez un message comme `docs: corriger le guide`, puis *Create a new branch for this commit and start a pull request*. Dans VS Code, demandez à Copilot Chat : « crée une branche, fais le changement et ouvre une pull request ».
3. **Remplir la pull request.** Le modèle demande trois choses : ce qui change, comment le vérifier, et une case à cocher par point de contrôle.
4. **Attendre les vérifications.** Les contrôles tournent seuls : `Linux` et `Windows` (5 à 15 minutes), puis le titre, les messages de commit et le code. Codex relit aussi la pull request et laisse ses remarques ; marquez chacune *Resolve conversation* une fois traitée. Pour une nouvelle relecture après des changements, commentez `@codex review`. Une croix rouge ? Ouvrez *Details*, ou demandez à Copilot dans la pull request : « corrige l'échec de la CI ».
5. **Fusionner.** Quand tous les contrôles sont verts, cliquez sur *Squash and merge*. La branche est supprimée automatiquement.

Les instructions détaillées pour les agents (structure, commandes, règles) sont dans `.github/copilot-instructions.md`.
