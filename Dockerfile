FROM node:22-bookworm-slim AS web-deps
WORKDIR /src
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund && npm cache clean --force
FROM web-deps AS web
COPY frontend/ .
RUN npm run build

FROM node:22-bookworm-slim AS docs
WORKDIR /docs
COPY docs/package*.json ./
RUN npm ci --no-audit --no-fund
COPY docs/ .
RUN npm run build

FROM node:22-bookworm-slim AS inspector
WORKDIR /inspector
COPY inspector/ ./
RUN node build.mjs /out

FROM ghcr.io/astral-sh/uv:0.9.18 AS uv
FROM python:3.13-slim-bookworm AS base
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH" WEB_ROOT=/app/web PYTHONUNBUFFERED=1
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
COPY --from=web /src/dist /app/web
COPY --from=docs /docs/.vitepress/dist /app/web/docs
COPY --from=inspector /out /app/web/inspector
RUN useradd --system --uid 10001 ledger
FROM base AS backend-test
RUN uv sync --frozen --no-install-project
COPY contracts /contracts
COPY mock/snapshots /mock/snapshots
USER ledger
FROM mcr.microsoft.com/playwright:v1.56.1-noble AS browser-test
WORKDIR /src
COPY --from=web-deps /src/node_modules/ ./node_modules/
COPY frontend/ ./
FROM base AS app
USER ledger
EXPOSE 8000
CMD ["sh","-ec","python migrate.py && exec gunicorn ledger.wsgi:application --bind 0.0.0.0:8000 --workers 2 --access-logfile -"]
