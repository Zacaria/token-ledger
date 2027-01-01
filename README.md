<div align="center">

<img src="docs/img/hero.png" alt="Token Ledger: the cost workbench with a monthly estimate and a model comparison" width="100%">

# Token Ledger

**Price your LLM workload on every model before you pick one.**

Enter your token volumes, read each model's monthly cost. In the browser, over HTTP or through MCP.

[![Live](https://img.shields.io/badge/live-token--ledger.havesomecode.io-d5f786?labelColor=243a2f)](https://token-ledger.havesomecode.io)
[![HTTP API](https://img.shields.io/badge/HTTP%20API-%2Fapi%2Fv1-d5f786?labelColor=243a2f)](docs/api.md)
[![MCP](https://img.shields.io/badge/MCP-Streamable%20HTTP-d5f786?labelColor=243a2f)](docs/mcp.md)
[![Runs on](https://img.shields.io/badge/runs%20on-Windows%20%C2%B7%20macOS%20%C2%B7%20Linux-d5f786?labelColor=243a2f)](#run-it-yourself)

[Run it](#run-it-yourself) · [Features](#features) · [API & MCP docs](docs/index.md) · [Architecture](ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md) · [Deploy](DEPLOY.md)

</div>

## Run it yourself

The live app is at **https://token-ledger.havesomecode.io**. To run your own copy you need [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine with Compose v2):

```sh
docker compose up --build    # open http://localhost:8000, Ctrl+C to stop
```

One image serves the app, the HTTP API (`/api/v1`), the MCP endpoint (`/mcp`), the docs (`/docs/`) and an MCP Inspector (`/inspector/`). Locally, prices come from 6 recorded InferIndex quotes (December 2, 2026); only preproduction and production call the real provider. Ports, hot reload, tests and native checks without Docker: [CONTRIBUTING.md](CONTRIBUTING.md).

## Features

<img src="docs/img/demo.gif" alt="Adding DeepSeek R1 from the catalog, inspecting GPT-OSS 120B, then raising daily requests to 25,000" width="100%">

<sub>Every visual in this README shows recorded fixture prices from the local stack, not live quotes.</sub>

### See the monthly bill, not a rate card

The workbench turns your workload into one monthly figure per model and ranks them side by side. Price history shows how that bill moved since the first recorded day.

<img src="docs/img/feature-compare.png" alt="Estimated monthly cost of $102.24 for DeepSeek V3.2, a three-model comparison and a falling price history" width="100%">

### Compare any model in the catalog

Search the InferIndex catalog by name or model ID and tick what you want to compare. Save a selection on your device and load it back later.

<img src="docs/img/feature-catalog.png" alt="The comparison picker filtered on deepseek, with DeepSeek V3.2 and DeepSeek R1 ticked" width="100%">

### Your workload, priced with real rates

Set input and output tokens, daily requests and the cached share of input. Cached tokens use each provider's cache-read rate, and every rate shows its provider and the date it was checked.

<img src="docs/img/feature-rates.png" alt="Model rates in USD per million tokens next to the workload form" width="100%">

### Share a comparison in one link

Copy link saves the models and the workload and gives a link anyone can open for 30 days.

<img src="docs/img/feature-share.png" alt="A copied share link with its expiry date above the estimate" width="100%">

### Ask from code or from an agent

The same prices answer over a public HTTP API and an MCP endpoint with three tools: `search_models`, `get_prices` and `get_price_history`. Both share one budget of 30 requests per minute per IP.

```sh
curl 'https://token-ledger.havesomecode.io/api/v1/prices?model=deepseek/deepseek-v3.2'
```

<img src="docs/img/feature-mcp.png" alt="The MCP Inspector calling get_prices for DeepSeek V3.2" width="100%">

Routes, limits and client setup: [HTTP API](docs/api.md) · [MCP](docs/mcp.md) · [Swagger UI](https://token-ledger.havesomecode.io/docs/swagger.html).

## Contributing

Every change goes through a pull request; `main` only accepts squash merges with the `Linux` and `Windows` checks green. The team workflow (in French), the test commands and the native setup are in [CONTRIBUTING.md](CONTRIBUTING.md). Rules for coding agents: [AGENTS.md](AGENTS.md).

## Contributors

[![Contributors](https://raw.githubusercontent.com/Zacaria/token-ledger/contributors/contributors.svg)](https://github.com/Zacaria/token-ledger/graphs/contributors)

<div align="center"><sub>Pricing data by <a href="https://inferindex.dev/api">InferIndex</a>.</sub></div>
