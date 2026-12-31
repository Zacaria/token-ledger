# HTTP API

Base URL: `https://token-ledger.havesomecode.io`. Every route is `GET`, returns JSON and allows any origin (CORS `*`). Full schema: [`openapi.yaml`](https://token-ledger.havesomecode.io/docs/openapi.yaml), interactive in [Swagger](https://token-ledger.havesomecode.io/docs/swagger.html).

## Search models

`GET /api/v1/models?search=<term>`

Finds models by name or ID. `search` is optional, 100 characters max. Returns up to 50 matches plus the total count.

```sh
curl 'https://token-ledger.havesomecode.io/api/v1/models?search=qwen3-coder'
```

```json
{
  "count": 5,
  "models": [
    { "id": "qwen/qwen3-coder", "name": "Qwen: Qwen3 Coder 480B A35B" },
    { "id": "qwen/qwen3-coder-next", "name": "Qwen: Qwen3 Coder Next" }
  ],
  "stale": false
}
```

Use an exact catalog `id` as `model` below. A prior search is not required: an uncached ID is checked against the provider on first use.

## Get prices

`GET /api/v1/prices?model=<id>`

Returns the cheapest quote for that model. Without `model`, returns the three starter models.

```sh
curl 'https://token-ledger.havesomecode.io/api/v1/prices?model=qwen/qwen3-coder'
```

| Field | Meaning |
| --- | --- |
| `input` | USD per million input tokens |
| `cache_read` | USD per million cached input tokens, `null` when the provider has none |
| `output` | USD per million output tokens |
| `provider` | Provider offering that price |
| `checked_at` | When the quote was fetched |
| `stale` | `true` when the source is down and this is the last known quote |
| `unavailable` | Number of requested models with no quote |

## Price history

`GET /api/v1/prices/history?model=<id>`

Daily prices for that model, oldest first, up to 400 days. Without `model`, returns the three starter models.

```sh
curl 'https://token-ledger.havesomecode.io/api/v1/prices/history?model=deepseek/deepseek-v3.2'
```

| Field | Meaning |
| --- | --- |
| `points` | One per day: `day`, `provider`, `input`, `cache_read` (nullable), `output` |
| `change` | `input_pct` and `output_pct`: last rate vs. first, in percent (`null` when the first rate is 0). `change` is `null` with fewer than two points. |

You can request history before requesting prices. If today's point is missing, the service checks
the quote cache and may fetch a current quote to identify the provider for older prices.
Both requests share the provider budget. If it runs out or the source is unavailable, you still
get the days already recorded, which can be an empty list.

## Status codes

| Code | When |
| --- | --- |
| `200` | At least one quote, or search results |
| `400` | Search term over 100 characters |
| `404` | `model` is not in the catalog |
| `429` | Rate limit reached; wait `Retry-After` seconds |
| `503` | No quote or catalog available right now |

## Discovery

`GET /api/v1` lists the routes, field meanings, live limits and examples.
