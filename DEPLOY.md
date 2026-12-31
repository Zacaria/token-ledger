# Deploying Token Ledger

For running and testing locally, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Contents

1. [How releases are isolated](#how-releases-are-isolated)
2. [Migrations](#migrations)
3. [Shared data (`ledger_shared`)](#shared-data-ledger_shared)
4. [Retire an old release](#retire-an-old-release)
5. [Request limits](#request-limits)
6. [Usage counting](#usage-counting)
7. [Host on Railway](#host-on-railway)
8. [Release on AWS](#release-on-aws)

## How releases are isolated

- Each deployed commit gets its own PostgreSQL schema `ledger_<40-character-git-sha>`, with its own migration history and runtime login (`<schema>_web`).
- PostgreSQL only holds a rebuildable pricing cache. Workloads stay in the browser. A new SHA warms its cache on first request; reusing a SHA reuses its cache.
- The migration process owns DDL. The web login only gets DML on its release schema.
- Startup order: the migration container takes a PostgreSQL advisory lock, prepares the schema, applies migrations, grants runtime access, exits. The web service starts only if that succeeded. The readiness check (`/healthz`) tests the new schema before traffic moves.
- Compose and ECS run migration and web as two processes of the same image.

## Migrations

**Generate one** after editing models, in `backend/` with the native variables from [CONTRIBUTING.md](CONTRIBUTING.md#native-checks-without-docker-windows-or-linux):

```sh
uv run python manage.py makemigrations ledger
```

With Docker only, from the repository root (Linux/macOS; on Windows drop `--user` and use `${PWD}`), then rebuild and run CI:

```sh
docker compose run --rm --no-deps -v "$PWD/backend:/source" \
  -w /source --user "$(id -u):$(id -g)" migrate /app/.venv/bin/python manage.py makemigrations ledger
```

**Every operation must be reversible.** CI reverses and reapplies the shipped migration in a throwaway schema. It fails on a `RunPython` without `reverse_code` or a `RunSQL` without `reverse_sql`. Nothing to undo? Use `migrations.RunPython.noop` or `migrations.RunSQL.noop`.

**Sibling branches can conflict.** Two branches can each ship an incompatible `0002`; CI builds such a pair and checks both schemas coexist. When two migration leaves reach `main`, reconcile them and add a Django merge migration where needed.

**Rehearse a branch switch locally** with one schema per checkout (`ledger_` + lowercase letters, digits or underscores):

```sh
RELEASE_SCHEMA=ledger_branch_a make up
# Switch to branch B
RELEASE_SCHEMA=ledger_branch_b make up
# Check out branch A again before going back to its schema
RELEASE_SCHEMA=ledger_branch_a make up
# Drop branch B's schema when done
docker compose -p token-ledger run --rm --no-deps migrate python retire.py ledger_branch_b
```

## Shared data (`ledger_shared`)

Price history and share links live in `ledger_shared`, a schema no release owns.

- One linear migration history, forward only. Never retire or drop it. Never run `migrate shared zero`.
- Release web logins get DML and sequence usage through the `ledger_shared_rw` NOLOGIN group, never `CREATE`. Retiring a release login leaves shared data alone.
- Two branches adding shared migrations: rebase into one linear sequence before release. No shared merge migrations.

Changing a shared column takes three releases:

1. **Add (N+1):** additive migrations only (new table, nullable column or column with `db_default`, index). Code writes old and new columns, reads new-or-old. N keeps working.
2. **Copy (N+2):** a `RunPython` with `reverse_code=migrations.RunPython.noop` copies old to new where missing; it may make the old column nullable. Code stops using the old column. Rollback targets must now be N+1 or later.
3. **Remove (N+3):** drop the old column once no serving release or kept rollback target uses it; retire older releases first. Declare `CONTRACT = "<why it is safe>"` at module level.

## Retire an old release

`retire.py` drops a release schema (tables and migration history) and its `_web` login, checks `pg_namespace` and `pg_roles`, and lists the remaining `ledger_` schemas. It uses the migration credentials already in the service.

```sh
docker compose -p token-ledger run --rm --no-deps migrate python retire.py ledger_branch_b   # local
railway ssh -s web -- python retire.py ledger_<sha>                                          # Railway
```

It refuses:

- the shared schema (`SHARED_SCHEMA`, default `ledger_shared`);
- the schema its own service serves;
- names listed in `KEEP_SCHEMAS` (comma-separated);
- a schema whose runtime login still has a connected session.

Retiring a schema that does not exist succeeds and changes nothing. Keep the previous deployment's schema as long as you may redeploy it. RDS backups cover database recovery. Data that must outlive a release belongs in `ledger_shared`.

## Request limits

The public API (`/api/v1`), the app's `/api` routes and MCP share fixed-window limits, counted in PostgreSQL across all Gunicorn workers of a release. Over a limit: HTTP 429 with `Retry-After` in seconds.

| Web service variable | Default | Counts |
| --- | ---: | --- |
| `PUBLIC_PEER_PER_MINUTE` | 30 (120 with `APP_ENV=test`, where the browser suite runs from one address) | Per connection IP. Visitors behind one reverse proxy share it. |
| `PUBLIC_TOTAL_PER_MINUTE` | 120 | All clients of the release |
| `PUBLIC_TOTAL_PER_DAY` | 2,500 | All clients of the release |

- Windows reset on the minute and at midnight UTC. A new release schema starts at zero.
- Cached reads count. Static files and `/healthz` do not.
- Upstream InferIndex calls have their own budget: 16 per minute.

`/api/v1` lists the live values.

## Usage counting

Set `USAGE_URL` on the web service to count public calls. Production uses `https://havesome-feedback.havesomecode.io/v1/usage`. Unset (local, CI, your own copy), nothing is sent.

- Counted: a successful `GET /api/v1/…` route (not the `/api/v1` index) and a successful MCP tool call. The web app's own `/api/…` requests are not.
- Skipped: callers naming themselves a bot, crawler, spider, probe or scanner, and browser names sent without the `Sec-Fetch-Site` header real browsers add.
- Sent: the project name and whether it was HTTP or MCP. No address, no User-Agent, no model name.

## Host on Railway

One Railway project runs the app container and a private PostgreSQL. The image already contains the React build, so one Railway domain serves the UI, API and assets. Running locally or on Railway creates no AWS resources.

Railway bills the app, database, volume and egress against your plan. Check remaining usage and set a usage limit first. [Railway pricing](https://docs.railway.com/pricing/plans) · [Cost control](https://docs.railway.com/pricing/cost-control)

1. **Database.** Pick the demo project and environment. Use a dedicated PostgreSQL, on the private network, allowed to create schemas and roles. Below, its service is named `Postgres`.
2. **Web service.** Create it from the repository root with these variables. `DB_PASSWORD` is the migration credential; the start command switches to the release's DML login. Generate the two secrets randomly and store them as Railway variables.

   | Variable | Value |
   | --- | --- |
   | `APP_ENV` | `preproduction` |
   | `DB_HOST` | `${{Postgres.RAILWAY_PRIVATE_DOMAIN}}` |
   | `DB_PORT` | `5432` |
   | `DB_NAME` | `${{Postgres.PGDATABASE}}` |
   | `DB_USER` | `${{Postgres.PGUSER}}` |
   | `DB_PASSWORD` | `${{Postgres.PGPASSWORD}}` |
   | `DJANGO_SECRET_KEY`, `RUNTIME_PASSWORD` | Two independent random secrets |
   | `USAGE_URL` | Optional, see [Usage counting](#usage-counting) |

3. **Service settings.** Set these in the web service's **Settings** tab; no file in the repository carries them. Without the pre-deploy command, a release starts on a schema that was never created.

   | Setting | Value |
   | --- | --- |
   | Builder | Dockerfile, path `Dockerfile` |
   | Pre-deploy command | `python migrate.py` |
   | Start command | `sh railway-web.sh` |
   | Healthcheck path | `/healthz` |
   | Healthcheck timeout | 90 seconds |
   | Replicas | 1 |

4. **Release.** A GitHub-linked deploy gets `RAILWAY_GIT_COMMIT_SHA` automatically. For a CLI upload, set `RELEASE_SCHEMA=ledger_<full-tested-commit-sha>` and upload the clean, tested checkout. Railway builds the Dockerfile, runs migrations before deploy, starts Gunicorn and checks `/healthz`. Use manual deploys (or turn off auto-deploy) so releases stay deliberate. [Pre-deploy commands](https://docs.railway.com/deployments/pre-deploy-command)
5. **Check.** Generate a Railway domain. Search a model, add it, confirm the estimate says **Provider prices**, and that `/healthz` returns 200. The Railway hostname is allowed automatically. [Public networking](https://docs.railway.com/networking/public-networking)
6. **Roll back.** Restore the previous Railway deployment; its schema is still there. Railway switches traffic only after the health check passes, so the serving schema is the last healthy one. Remove old schemas after the rollback window with `railway ssh -s web -- python retire.py ledger_<old-sha>`. Rehearse once on the demo environment.

### Custom domain and Cloudflare

- Publish the Railway HTTPS domain as the API and MCP base URL. Traffic goes straight to Railway and costs zero Cloudflare Worker invocations.
- Branded hostname: add it as a custom domain in Railway, create the DNS records Railway shows as **DNS-only** in Cloudflare, and add the hostname to `ALLOWED_HOSTS`.
- If a wildcard Worker route already covers that hostname, add a more specific no-script route for it (for example `ledger.example.com/*`). Origin rate limits apply after routing, so a Worker in front would still receive every request. [Worker route matching](https://developers.cloudflare.com/workers/configuration/routing/routes/#matching-behavior)
- Then check, on that hostname: the `/api/v1` discovery page, a starter quote and an MCP initialization.

### Temporary preview (fixture prices only)

Run `make up`, then `cloudflared tunnel --url http://127.0.0.1:8000 --http-host-header localhost` and share the HTTPS URL it prints. Ctrl-C stops it. The link works only while your machine and Docker run, and exposes only the web service. [Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)

## Release on AWS

AWS is the reference architecture for other projects on this stack. `make ci` checks its Terraform with mocked providers; no local check needs AWS credentials.

**What Terraform creates.**

- `infra/bootstrap`: private versioned state bucket, DynamoDB state lock, immutable ECR repository, optional GitHub release roles.
- `infra/app`, one state key per environment: two-AZ VPC, public TLS ALB, ACM certificate, Route 53 record, private Fargate tasks, NAT egress, encrypted private PostgreSQL 16 with backups, Secrets Manager, CloudWatch logs.
- Production adds a second task, Multi-AZ RDS and one NAT gateway per AZ.

Locally you get the same image, Postgres major version, role split, migration order and HTTP adapter. Compose uses dev-only credentials on a loopback port; AWS adds TLS, IAM, secret injection, routing and availability.

### First setup

The account owner does these steps: AWS permissions, DNS, GitHub protection rules and the first live rollout.

1. **Bootstrap.** Choose the AWS account and region, an existing public Route 53 zone and two hostnames. Run `terraform -chdir=infra/bootstrap init`, review the plan, apply. Restrict access to the bootstrap state and back it up. Environment states live in the bootstrap bucket under `preproduction/terraform.tfstate` and `production/terraform.tfstate`; they contain generated runtime secrets.
2. **Deploy roles.** One account-approved role per environment. Bootstrap can create them from `github_oidc_provider_arn` and `release_identities`; give each the exact GitHub repository/environment OIDC subject and an approved policy. Scope it to: that environment's Terraform resources, state key and lock table; ECR publish and delete; SSM release markers (read, write, delete, plus reading the other environment's marker for the same SHA); `ecs:RunTask` and `ecs:DescribeTasks` for retirement; passing the ECS execution role. [GitHub OIDC for AWS](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)
3. **GitHub environments.** Create `preproduction` and `production`, each with `AWS_REGION`, `DEPLOY_ROLE_ARN`, `STATE_BUCKET`, `APP_HOSTNAME` and `HOSTED_ZONE_ID`. Allow dispatch only from the protected default branch (the candidate branch is a separate input). For production, add an independent reviewer if your plan supports it; otherwise use an organizational AWS approval or limit the production role to the release owner. [Environment protection](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)

### Deploy

1. Run **Release or roll back** from the default branch: `deploy`, the environment, and the reviewed branch or SHA.
2. The candidate build job has read-only GitHub access. The protected release job uses the default branch's tooling, signs in with OIDC, publishes (or reuses) the immutable ECR image, locks and applies the plan, checks the active ECS revision and smoke-tests the live API. The first run creates billable resources.
3. Note the SHA in the job summary. Promote it to the next environment; it reuses the same ECR digest. Releases serialize per environment.
4. Verify the first preproduction deploy and do a rollback drill there before relying on it.

### Roll back

- Run **Release or roll back** with `rollback`, the environment and the previous full SHA. It reloads that release's successful image digest from SSM and serves its schema again, whose rows and migration history are kept for the rollback window. No reverse DDL runs.
- ECS returns to the previous healthy deployment by itself when a new one fails to start. [ECS circuit breaker](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html)
- A failed post-deploy pricing smoke check flags the release; the owner then dispatches the rollback.
- Logs: `/ecs/ledger-<environment>` (migration and web).

For every rollback target, keep its ECR image, schema, runtime login and SSM success record together.

### Retire on AWS

After the rollback window and a verified RDS backup, run the workflow's `retire` operation with the environment and full SHA. It refuses serving ECS deployments and the latest healthy marker, runs `retire.py` in a private task, deletes the marker, and keeps the ECR tag while the other environment still uses it. The current PRIMARY image must already contain `retire.py`. Workflow locks are per environment, so coordinate when retiring a tag both environments share.
