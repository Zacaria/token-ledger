# Token Ledger

Live LLM inference prices, in USD per million tokens, for any model in the catalog. Read them over plain HTTP or from an AI assistant through MCP. No account, no API key.

```sh
curl 'https://token-ledger.havesomecode.io/api/v1/prices?model=deepseek/deepseek-v3.2'
```

```json
{
  "offers": [
    {
      "id": "deepseek/deepseek-v3.2",
      "name": "DeepSeek V3.2",
      "provider": "DeepInfra",
      "input": 0.26,
      "cache_read": 0.13,
      "output": 0.38,
      "checked_at": "2026-12-02T18:30:53.784Z",
      "stale": false
    }
  ],
  "unavailable": 0,
  "source": "live"
}
```

- [HTTP API](./api.md): three GET routes, JSON out.
- [MCP](./mcp.md): `https://token-ledger.havesomecode.io/mcp`, tools `search_models`, `get_prices` and `get_price_history`.
- [Swagger](https://token-ledger.havesomecode.io/docs/swagger.html): try every route in the browser. Raw spec: [`openapi.yaml`](https://token-ledger.havesomecode.io/docs/openapi.yaml).

## Limits

HTTP and MCP share one budget:

| Scope | Limit |
| --- | --- |
| Per connection address | 30 requests / minute |
| Whole service | 120 requests / minute |
| Whole service | 2,500 requests / UTC day |

Over a limit, you get HTTP 429 and a `Retry-After` header in seconds. Live values are in [`/api/v1`](https://token-ledger.havesomecode.io/api/v1).

## Where prices come from

Quotes come from [InferIndex](https://inferindex.dev/api): the cheapest listed provider for each model. A quote is cached for six hours. If the source fails, you get the last known quote with `stale: true`.
