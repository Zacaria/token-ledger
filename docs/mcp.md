# MCP

Give your AI assistant live model prices. The server is read-only and needs no key.

| Setting | Value |
| --- | --- |
| URL | `https://token-ledger.havesomecode.io/mcp` |
| Transport | Streamable HTTP |
| Auth | None |

## Connect

**Claude Code**

```sh
claude mcp add --transport http token-ledger https://token-ledger.havesomecode.io/mcp
```

**Codex** (`~/.codex/config.toml`)

```toml
[mcp_servers.token-ledger]
url = "https://token-ledger.havesomecode.io/mcp"
```

**Claude, ChatGPT and other apps**: add a custom connector with the URL above.

Then ask: « Compare DeepSeek V3.2 and Qwen3 Coder input and output prices. »

## Try it with the MCP Inspector

Open [token-ledger.havesomecode.io/inspector/](https://token-ledger.havesomecode.io/inspector/): it is the official [MCP Inspector](https://modelcontextprotocol.io/docs/2026-07-28/tools/inspector) web client, already set to Streamable HTTP with a direct connection to `/mcp`. Press **Connect**, open **Tools**, pick `search_models`, type `deepseek v3.2` and press **Run Tool**.

To run it on your own machine instead: `npx -y @modelcontextprotocol/inspector --server-url https://token-ledger.havesomecode.io/mcp --transport http`.

## Tools

### `search_models`

Search the catalog by name or model ID.

| Argument | Type | Required |
| --- | --- | --- |
| `search` | string, ≤ 100 chars | no |

Returns the same JSON as [`GET /api/v1/models`](./api.md#search-models).

### `get_prices`

USD per million tokens for one catalog model, or the three starter models when `model` is omitted.

| Argument | Type | Required |
| --- | --- | --- |
| `model` | string, ≤ 255 chars, a catalog `id` | no |

Returns the same JSON as [`GET /api/v1/prices`](./api.md#get-prices).

### `get_price_history`

Daily price history for one catalog model, or the three starter models when `model` is omitted.

| Argument | Type | Required |
| --- | --- | --- |
| `model` | string, ≤ 255 chars, a catalog `id` | no |

Returns the same JSON as [`GET /api/v1/prices/history`](./api.md#price-history).
You can call this tool before `get_prices`. It can fetch a quote and older prices within the
shared provider budget. If the budget runs out, it returns any points already recorded.

A prior `search_models` call is not required when you already know the exact catalog ID. A first lookup may use the shared provider request budget. All three tools return their result as one JSON text block. `isError` is `true` when no data is available or the rate limit is reached.

## Raw JSON-RPC

```sh
curl -s https://token-ledger.havesomecode.io/mcp \
  -H 'content-type: application/json' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_prices","arguments":{"model":"deepseek/deepseek-v3.2"}}}'
```

Protocol versions `2025-11-25` and `2025-06-18` are supported. If a client proposes `2025-03-26` during initialization, the server selects `2025-11-25`; clients must agree on a supported version and use it in subsequent protocol-version headers. JSON-RPC batches are not supported. The server is stateless and returns plain JSON, never a stream. Messages are capped at 16 KiB. Browser requests from another origin are refused. MCP calls count against the [same limits](./index.md#limits) as the HTTP API.
