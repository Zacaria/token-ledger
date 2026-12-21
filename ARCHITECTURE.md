# How Token Ledger works

Product overview: [README](README.md). Public API and MCP: [`docs/`](docs/index.md).

```text
Browser → React + shadcn/ui + Motion
          └─ /api/… → Django / Gunicorn → PostgreSQL 16 (cache)
                                          └─ on cache miss → InferIndex
```

One Docker image holds the React build, the Django API, the MCP endpoint and the docs. WhiteNoise serves the static files.

## The estimate

Monthly cost = 30 × daily requests × (input tokens × input rate + output tokens × output rate), with rates in USD per million tokens. The cached share of input tokens uses the cache-read rate, or the regular input rate when the provider publishes none. The comparison starts with DeepSeek V3.2, GPT-OSS 120B and Llama 3.3 70B.

## Caching and provider budget

[InferIndex](https://inferindex.dev/api) is keyless and allows 20 anonymous requests per minute.

| What | Rule |
| --- | --- |
| Catalog search | Cached 24 h per search term. Up to 50 matches plus a total count. |
| Model quote | Cached 6 h. Concurrent refreshes wait on one PostgreSQL row lock. |
| Upstream failure | 15 min cooldown per model; serves the last quote marked `stale`; 503 only when no quote exists. A partial answer still works. |
| Outbound budget | 16 requests per rolling minute, shared by all workers of a release. The first history request for a model uses it too. |
| Workload edits, switching between shown models | Zero provider requests. |

The picker filters the catalog in the browser. When the catalog is truncated, it waits 400 ms after typing, then searches the server. Save and Load keep a selection on the current device.

## Endpoints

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

## Contracts and fixtures

- `contracts/` holds the JSON schemas the tests check answers against.
- `mock/server.py` accepts the same query parameters as InferIndex.
- To refresh a recording: request each tracked model once, review the new shape, update the price-dependent assertions in the same change.
- The release smoke check tests the live provider.

## Docs and MCP inspector

The app header links to the docs, Swagger UI (`/docs/swagger.html`, reading `docs/public/openapi.yaml`) and the MCP Inspector (`/inspector/`).

- `/inspector/` is the official MCP Inspector web client, already connected to `/mcp` from the browser.
- `inspector/build.mjs` downloads the pinned `@modelcontextprotocol/inspector-client` build and checks its hash. `inspector/preset.js` sets the connection; `inspector/mobile.css` stacks it on phones.
- The Inspector proxy server is not hosted, because it spawns processes.

Route or tool change → update `docs/` and `openapi.yaml` in the same PR.
