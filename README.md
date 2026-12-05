# Token Ledger

A Django and React workbench for comparing LLM inference costs. The comparison opens with DeepSeek V3.2, GPT-OSS 120B and Llama 3.3 70B. Enter input and output tokens per request, daily requests and the percentage of input tokens served from cache (0–100%, initially 0%). The chart prices a 30-day workload using each offer’s quoted cache-read rate for cached input and its regular rates for the remaining input and all output. When an offer omits its cache-read rate, the estimate uses its regular input rate.

## Run locally

The same command works on Windows, macOS and Linux. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine with Compose v2 on Linux), open a terminal in the repository folder and run:

```sh
docker compose up --build    # open http://localhost:8000, Ctrl+C to stop
```

`docker compose down` removes the containers and keeps the development database in the `token-ledger_ledger-db` volume. Set the `PORT` variable to change the loopback port. On Linux and macOS, `make up`, `make logs`, `make down` and `make ci` wrap the same commands; `make ci` also needs Terraform 1.7.5 and runs an independent test stack, safe alongside the running app. Development uses six recorded InferIndex quotes from December 2, 2026. Image builds and initial dependency installation need internet access. Application tests run on an internal Docker network with a fixture HTTP server. Only preproduction and production select the real provider.

## Request path

```text
Browser → React + shadcn/ui + Motion
          └─ GET /api/prices → Django / Gunicorn → PostgreSQL 16
                                                   └─ on cache miss, Django calls InferIndex /cheapest
```

One immutable image contains the Vite build and Django API. WhiteNoise serves local assets and fonts. Separate migration and web processes use the same image in Compose and ECS. The migration process owns DDL. Each web login gets DML access within its release schema.

InferIndex's **data API** is keyless and documents 20 anonymous requests per minute. The model picker filters complete catalog results locally. When the initial catalog is truncated, typing pauses for 400 ms before requesting a more specific search. Selected models stay available in the picker. Save and Load keep the selection on the current device. PostgreSQL caches each normalized search for 24 hours. The provider returns up to 50 matches per search, with a total count so users can narrow broad queries. Adding a model requests its quote and caches it for six hours. All workers share a budget of 16 outbound requests in a rolling minute per release schema. The first history request for a model may make one upstream call to seed history and uses that same budget. PostgreSQL row locks coalesce concurrent refreshes. An upstream failure starts a 15-minute cooldown per model, serves a marked stale quote when possible, and returns 503 when all quotes are unavailable. A partially available market still works. Editing a workload or switching between models already in the comparison causes zero provider requests. [InferIndex API](https://inferindex.dev/api)

| Endpoint | Purpose |
| --- | --- |
| `/` | Estimator and same-origin assets |
| `GET /api/models?search=…` | Search model IDs and names. The local fixture catalog contains six models. |
| `GET /api/prices?model=…` | Fetch the chosen catalog model’s quote. On first load the UI calls `GET /api/prices` once for the three starter quotes. |
| `GET /api/prices/history?model=…` | Daily price history for the selected model, or the starter models when omitted. |
| `POST /api/comparisons` | Save up to 20 models and a workload in `ledger_shared` for 30 days; 4 KB body limit, expired links purged on creation. |
| `GET /api/comparisons/<id>` | Read a shared comparison within its 30-day expiry; open `/c/<id>` to restore it. |
| `GET /healthz` | Check the selected PostgreSQL schema and quote table for readiness |

The consumer schemas live in `contracts/`. The upstream fixture server implements the same query parameters as InferIndex. A maintainer can refresh a recording deliberately with one request per tracked model, review the changed shape and update price-dependent workflow assertions together. Fixture tests verify the recorded contract. The release smoke check exercises the live integration.

## Public API and MCP

Django serves both interfaces from the same host as the app. No API key is required. Start the local stack and open [API discovery](http://localhost:8000/api/v1) for the routes, active limits and examples.

Production: https://token-ledger.havesomecode.io. User documentation lives in `docs/` (VitePress, served at `/docs/`). The app header links to the docs, Swagger UI and the official MCP Inspector web client at `/inspector/`, already connected to `/mcp` (Streamable HTTP, direct from the browser). `inspector/build.mjs` downloads the pinned `@modelcontextprotocol/inspector-client` build, checks its hash, presets it with `inspector/preset.js` and stacks it on phones with `inspector/mobile.css`; the Inspector proxy server is not hosted, because it spawns processes. The OpenAPI spec `docs/public/openapi.yaml` is served at `/docs/openapi.yaml` and rendered by Swagger UI at `/docs/swagger.html`. Update both when a route or tool changes. Preview with `cd docs && npm ci && npm run dev`.

```sh
curl 'http://localhost:8000/api/v1/models?search=deepseek'
curl 'http://localhost:8000/api/v1/prices?model=deepseek/deepseek-v3.2'
curl 'http://localhost:8000/api/v1/prices'
curl 'http://localhost:8000/api/v1/prices/history?model=deepseek/deepseek-v3.2'
```

Search first to discover a model ID. The prices endpoint returns the cheapest quoted provider for that model, or the starter comparison when called without a model. Each offer includes input, cached-input and output rates in USD per million tokens, its check time and a stale flag. The versioned GET routes support cross-origin browser reads.

For an MCP client, choose **Streamable HTTP** and enter `http://localhost:8000/mcp` locally or `https://<railway-domain>/mcp` after deployment. The read-only tools are `search_models` (optional string `search`), `get_prices` and `get_price_history` (both optional string `model`). They use the same pricing service and PostgreSQL caches as the web UI. The server returns JSON over HTTP with no persistent session or background polling.

### Request limits

The versioned API, web UI API aliases and MCP share fixed-window limits. All Gunicorn workers using the same release schema share one PostgreSQL counter. Limits reset at minute boundaries and midnight UTC. A rejected request receives HTTP 429 and a `Retry-After` delay in seconds.

| Web service variable | Default | Scope |
| --- | ---: | --- |
| `PUBLIC_PEER_PER_MINUTE` | 30 (120 with `APP_ENV=test`, where the browser suite runs from one address) | Immediate connection IP. Visitors behind the same reverse proxy can share this allowance. |
| `PUBLIC_TOTAL_PER_MINUTE` | 120 | All public clients in the release |
| `PUBLIC_TOTAL_PER_DAY` | 2,500 | All public clients in the release |

Static assets and health checks are outside these counters. A new release schema starts fresh counters. Cached reads count toward the public limit. Only upstream calls use the separate 16-per-minute InferIndex budget.

### Hermes deployment routing

Publish the Railway HTTPS domain as the API and MCP base URL. Traffic to that domain goes straight to Railway and consumes zero Cloudflare Worker invocations. For a branded address, attach a dedicated hostname to Railway and use a DNS-only record at Cloudflare. If you already proxy that hostname through Cloudflare under a wildcard Worker route, configure a more specific no-script route for the entire hostname, such as `ledger.example.com/*`. Verify the deployed discovery URL, a starter quote, and an MCP initialization using that hostname. Origin rate limits act after routing, so a Worker placed in front would still receive the requests. [Cloudflare Worker route matching](https://developers.cloudflare.com/workers/configuration/routing/routes/#matching-behavior)

## Test toolkit

| Command | Coverage |
| --- | --- |
| `make test` | Build and type-check the frontend, Ruff, migration drift, Python units, PostgreSQL and HTTP integration, contracts, React component tests, Playwright Chromium on desktop and a mobile viewport |
| `make infra-check` | Terraform format, locked provider initialization, validation and mocked plans for both environments |
| `make workflow-check` | GitHub Actions workflow linting in Docker |
| `make ci` | All three gates; the `Linux` job of the hosted CI runs exactly this |

The browser exercises the shipped UI through Gunicorn, validates input, selects a different quote, updates the estimate, and resets the workload. It also checks for horizontal overflow and external browser requests. CI creates a unique Compose project and ephemeral PostgreSQL storage, then removes its containers. Developers can run the web layer interactively with `cd frontend && npm ci && npm run dev` while the Compose API is on port 8000.

### Native checks without Docker (Windows or Linux)

The `Windows` CI job runs the same backend, frontend and browser tests natively. To reproduce it, install [uv](https://docs.astral.sh/uv/), Node 22 and PostgreSQL 16 with a `ledger` superuser (password `local-only-ledger`) owning a `ledger` database, then set these variables (PowerShell: `$env:APP_ENV="test"` and so on):

| Variable | Value |
| --- | --- |
| `APP_ENV` | `test` |
| `DJANGO_SECRET_KEY` | `test-only` |
| `DB_HOST` / `DB_PASSWORD` | `localhost` / `local-only-ledger` |
| `RELEASE_SCHEMA` | `ledger_tests` (tests) or `ledger_local` (running app) |
| `PROVIDER_BASE` | `http://127.0.0.1:8081` |

1. Start the fixture provider in its own terminal: `uv run --no-project python mock/server.py`.
2. In `frontend/`: `npm ci`, `npx prettier --check src tests`, `npm test`, `npm run build`.
3. In `docs/`: `npm ci`, `npm run build`, then copy `docs/.vitepress/dist` to `frontend/dist/docs`.
4. In `backend/`: `uv sync --frozen`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run python manage.py makemigrations --check --dry-run`, `uv run python -m unittest discover -s tests -v`.
5. Browser tests: with `RELEASE_SCHEMA=ledger_local`, run `uv run python migrate.py` and `uv run python manage.py runserver 127.0.0.1:8000` in `backend/`, then `npx playwright install chromium` and `npm run e2e` in `frontend/`.

## Contribuer

L'équipe travaille avec GitHub Copilot, sans connaissance de Git en ligne de commande. Une règle : **on ne modifie jamais `main` directement**. Chaque changement passe par une demande de fusion (pull request).

1. **Décrire le besoin.** Ouvrez une issue (onglet *Issues* › *New issue*) avec ce que vous voulez voir changer. Vous pouvez l'assigner à Copilot, qui prépare lui-même la pull request.
2. **Ou faire le changement vous-même.** Sur github.com, ouvrez le fichier, cliquez sur le crayon, modifiez, puis *Commit changes…* › *Create a new branch for this commit and start a pull request*. Dans VS Code, demandez à Copilot Chat : « crée une branche, fais le changement et ouvre une pull request ».
3. **Remplir la pull request.** Le modèle demande trois choses : ce qui change, comment le vérifier, et une case à cocher par point de contrôle.
4. **Attendre les vérifications.** Deux contrôles automatiques tournent seuls : `Linux` et `Windows` (5 à 15 minutes). Copilot relit aussi la pull request et laisse ses remarques. Une croix rouge ? Ouvrez *Details*, ou demandez à Copilot dans la pull request : « corrige l'échec de la CI ».
5. **Fusionner.** Quand les deux contrôles sont verts, cliquez sur *Squash and merge*. La branche est supprimée automatiquement.

Les instructions détaillées pour les agents (structure, commandes, règles) sont dans `.github/copilot-instructions.md`.

### Releases

The release owner deploys a reviewed SHA to preproduction and promotes the same SHA to production with **Release or roll back**. Either environment also accepts any reviewed repository branch. The workflow records its resolved SHA and publishes an immutable ECR tag. Rollback uses that environment's previously verified release record. When two migration leaves reach `main`, reconcile their operations and add a Django merge migration where appropriate.

## Migrations and branch rollback

PostgreSQL holds a reproducible pricing cache. Workload inputs stay in the browser. Each deployed commit gets a schema named `ledger_<40-character-git-sha>` inside its environment's database, with a separate Django migration history and runtime login. A new SHA warms its cache after the first request. Reusing the SHA reuses its cache.

At startup the migration container acquires a PostgreSQL advisory lock, prepares the selected schema, applies the image's migrations, grants runtime access, and exits. Web startup depends on migration success. ALB readiness checks the new schema before routing traffic. Two sibling branches can both contain an incompatible `0002`. CI builds such a pair and verifies their different physical columns coexist. CI also reverses and reapplies the shipped migration in a disposable schema, and fails when any migration operation has no reverse (a `RunPython` without `reverse_code` or a `RunSQL` without `reverse_sql`). Use `migrations.RunPython.noop` or `migrations.RunSQL.noop` when the reverse has nothing to undo.

### Shared data (`ledger_shared`)

Price history lives in a shared schema owned by no release. It has one linear Django migration history, migrated forward only. Never retire or drop it, and never run `migrate shared zero`. The `ledger_shared_rw` NOLOGIN group grants release web roles DML and sequence usage, not schema CREATE; retiring a release role does not retire shared data. Two branches adding shared migrations must rebase into a single linear sequence before release; do not make shared merge migrations.

1. **Add (expand):** N+1 ships only additive migrations (new table, nullable column or column with `db_default`, index). Its code writes old and new columns and reads new-or-old. N continues reading and writing.
2. **Copy (backfill):** N+2 ships a `RunPython` with `reverse_code=migrations.RunPython.noop`, copying old to new where missing; it may make the old column nullable. Its code stops reading and writing the old column. From here rollback targets must be N+1 or later.
3. **Remove (contract):** N+3 drops the old column only when no serving release or retained rollback target references it; retire older releases first. Declare module-level `CONTRACT = "<why it is safe>"`.

For a local branch-switch rehearsal, choose a distinct schema per checkout. Schema identifiers start with `ledger_` and contain lowercase letters, digits or underscores.

```sh
RELEASE_SCHEMA=ledger_branch_a make up
# Switch to branch B, then start the same services with B's code and schema.
RELEASE_SCHEMA=ledger_branch_b make up
# Check out the original A revision before returning to its schema.
RELEASE_SCHEMA=ledger_branch_a make up
# Remove branch B from the database once you no longer need it.
docker compose -p token-ledger run --rm --no-deps migrate python retire.py ledger_branch_b
```

To generate a migration after editing the models, run `uv run python manage.py makemigrations ledger` in `backend/` with the native variables above. With Docker only, run the following from the repository root (Linux and macOS; on Windows drop the `--user` option and use `${PWD}`), then rebuild and run CI.

```sh
docker compose run --rm --no-deps -v "$PWD/backend:/source" \
  -w /source --user "$(id -u):$(id -g)" migrate /app/.venv/bin/python manage.py makemigrations ledger
```

**Cloud rollback** uses the manual release workflow, the `rollback` operation, the target environment and its prior full SHA. It reloads the successful digest from SSM and selects the corresponding schema. Existing rows and migration history remain available for the rollback window. No reverse DDL runs against the serving release. ECS can automatically return to a previous healthy deployment when a new one fails to start. A failed post-deployment pricing smoke check flags the release and requires the owner to dispatch a rollback. Inspect the migration and web logs under `/ecs/ledger-<environment>`. [ECS circuit breaker](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html)

Keep the ECR image, schema, runtime login and SSM success record together for every supported rollback target. After the rollback window and a verified RDS backup, the AWS manual release workflow's `retire` operation takes the environment and full SHA. It refuses serving ECS deployments and the latest healthy marker, runs retirement in a private task, removes the marker and retains the shared ECR tag if the other environment still references it. The current PRIMARY image must contain `retire.py` before using this operation. Coordinate releases across environments when retiring a shared tag: their workflow locks are separate.

Locally and on Railway, `retire.py` runs with the migration credentials already present in the service. It drops the schema with its tables and migration history, drops the `_web` login, then checks `pg_namespace` and `pg_roles` and lists the remaining `ledger_` schemas:

```sh
docker compose -p token-ledger run --rm --no-deps migrate python retire.py ledger_branch_b
railway ssh -s web -- python retire.py ledger_<sha>
```

It refuses the shared schema (`SHARED_SCHEMA`, `ledger_shared` by default), the schema its own service is configured to serve, names in `KEEP_SCHEMAS` (comma-separated), and any schema whose runtime login still has a connected session. Railway only switches traffic after the health check passes, so the serving schema is also the last healthy one; keep the previous deployment's schema while you may still redeploy it. Retiring an absent schema succeeds and changes nothing. RDS backups cover database recovery. Data that must outlive a release belongs in `ledger_shared` (see above).

## Hosting the example

AWS is the reference architecture for another project using this stack. `make ci` checks its Terraform with mocked providers. Running locally or hosting this example on Railway does not create AWS resources.

**For a persistent example**, run the app container and private PostgreSQL in one Railway project. The Dockerfile already builds React into the Django image. A single Railway domain serves the UI, API and assets. Railway meters the app, database, volume and egress against your workspace plan. Check remaining included usage and set a usage limit before provisioning. [Railway pricing](https://docs.railway.com/pricing/plans) · [Cost control](https://docs.railway.com/pricing/cost-control)

1. Select the demo project and environment. Use a dedicated demo PostgreSQL database with permission to create schemas and runtime roles. Keep it on the private network. The examples below assume the database service is named `Postgres`.
2. Create the web service from the repository root. Set these **web service variables**. Generate distinct random values for the two secrets and store them as Railway variables. `DB_PASSWORD` is the migration credential. The web start command switches to the release-specific DML login.

   | Variable | Value |
   | --- | --- |
   | `APP_ENV` | `preproduction` |
   | `DB_HOST` | `${{Postgres.RAILWAY_PRIVATE_DOMAIN}}` |
   | `DB_PORT` | `5432` |
   | `DB_NAME` | `${{Postgres.PGDATABASE}}` |
   | `DB_USER` | `${{Postgres.PGUSER}}` |
   | `DB_PASSWORD` | `${{Postgres.PGPASSWORD}}` |
   | `DJANGO_SECRET_KEY`, `RUNTIME_PASSWORD` | Two independent random secrets |
3. For a GitHub-linked release, Railway supplies `RAILWAY_GIT_COMMIT_SHA`. For a CLI upload, set `RELEASE_SCHEMA=ledger_<full-tested-commit-sha>` and upload the clean, tested checkout. The root `railway.json` selects the Dockerfile, runs migrations before deployment, starts Gunicorn on the platform port, and checks `/healthz`. Use manual deploys or disable auto-deploy on push to keep releases deliberate. [Railway pre-deploy commands](https://docs.railway.com/deployments/pre-deploy-command)
4. Generate a Railway domain for the web service. Open the catalog, search for a model, add it and confirm the estimate is labeled **Provider prices**. Verify `/healthz` returns 200. The Railway hostname is automatically allowlisted. For a Cloudflare-managed hostname, add a custom domain to Railway, enter the DNS records Railway shows in Cloudflare, and add the hostname to `ALLOWED_HOSTS`. [Railway public networking](https://docs.railway.com/networking/public-networking)
5. To roll back, restore the previous Railway deployment and its release schema. Retain the old schema and runtime role during the rollback window, then remove them with `railway ssh -s web -- python retire.py ledger_<old-sha>`. Rehearse this once on the demo environment.

**For a temporary, fixture-only preview**, run `make up`, then `cloudflared tunnel --url http://127.0.0.1:8000 --http-host-header localhost`. Share the generated HTTPS URL. Stop the tunnel with Ctrl-C. The link needs the local machine and Docker running. Only the web service is exposed. [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

## AWS reference deployment

Terraform has two roots. `infra/bootstrap` owns the private versioned state bucket, DynamoDB state lock, immutable ECR repository and optional GitHub release roles. `infra/app` provisions one environment per state key. Each environment gets a two-AZ VPC, public TLS ALB, ACM certificate, Route 53 record, private Fargate tasks, NAT egress, encrypted private PostgreSQL 16, RDS backups, Secrets Manager and CloudWatch logs. Production uses two tasks, Multi-AZ RDS and a NAT gateway in each AZ.

The local equivalent is the same web image, Postgres major version, role separation, migration ordering and HTTP adapter. Compose supplies development-only credentials and publishes a loopback port. AWS handles TLS termination, IAM, secrets injection, routing and availability.

When ready to provision AWS:

1. Select the AWS account and region, an existing public Route 53 zone, and two distinct hostnames. Bootstrap with `terraform -chdir=infra/bootstrap init`, review the plan, then apply it. Secure the resulting bootstrap state with restricted access and backup. Application states use the bootstrap bucket with keys `preproduction/terraform.tfstate` and `production/terraform.tfstate`. State contains generated runtime secrets.
2. Provide an account-approved AWS deployment role per environment. The bootstrap root can create the roles from `github_oidc_provider_arn` and `release_identities`. Supply the exact GitHub repository/environment OIDC subject and an approved permissions policy for each. Scope the policy to that environment's Terraform managed resources, state key, lock table, ECR image publication and deletion, SSM release markers (read, write, delete, and read of the other environment's marker for the same SHA), `ecs:RunTask`/`ecs:DescribeTasks` for retirement, and passing the ECS execution role. Use the repository's actual OIDC subject format. [GitHub OIDC for AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)
3. On GitHub, create `preproduction` and `production` Environments. Set `AWS_REGION`, `DEPLOY_ROLE_ARN`, `STATE_BUCKET`, `APP_HOSTNAME`, and `HOSTED_ZONE_ID` in each. Restrict the workflow dispatch branch to the protected default branch. The candidate branch is a separate workflow input. For production, configure an independent environment reviewer when supported by the plan. On plans without that control, use an organizational AWS release approval or restrict the production role to the release owner. [GitHub environment protection](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)
4. Run **Release or roll back** from the default branch. Select `deploy`, the target environment and the reviewed candidate branch or SHA. The candidate CI/build job has read-only GitHub access. The protected release job uses the default branch's tooling, authenticates with OIDC, publishes or reuses the immutable image, locks and applies the environment plan, checks the active ECS revision, then smoke-tests the live API. The first run creates billable AWS resources.
5. Record the SHA shown in the job summary. The next environment can reuse the same ECR digest. Release jobs serialize per environment. Verify the first preproduction deployment and perform a rollback drill there before relying on cloud recovery.

AWS account permissions, DNS ownership, GitHub protection rules, and the first live rollout require the account owner's configuration. All local checks run without AWS credentials.