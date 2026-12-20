---
title: Setup
description: Install and run RAG Workspace.
---

## System requirements

- Docker Engine + Docker Compose v2 (recommended path)
- 4 GB RAM minimum (8 GB recommended)
- Ports available: `5173` (web), `8000` (API), `5432` (Postgres), `6379` (Redis)
- For source/dev: Python 3.12+ with `uv`, Bun 1.3+, Node 20+

## Quick start (Docker Compose, from source)

```bash
cp .env.example .env
docker compose up --build -d
```

Open:
- Web: http://localhost:5173
- API: http://localhost:8000 (`/healthz`, `/readyz`, `/docs`)

Then complete the first-run setup in the web UI.

## Quick start (published GHCR images)

Use the prebuilt images (no local build):

```bash
cp .env.example .env
RAG_TAG=v0.1.0-rc.1 docker compose -f compose.yaml -f compose.ghcr.yaml up -d --no-build --pull always
```

Images (published for the prerelease tag):
- `ghcr.io/hendra/rag-workspace-api:<tag>`
- `ghcr.io/hendra/rag-workspace-web:<tag>` (also used by worker)

> The prerelease is experimental (`GO_WITH_EXCEPTIONS`). Review security limitations before exposing it.

## Local development (source)

1. Copy `.env.example` to `.env` and set secrets.
2. Start infra: `make infra-up`
3. Apply migrations: `make migrate`
4. Start API: `make api-dev`
5. Start worker: `make worker-dev`
6. Start web: `make web-dev`

## Python SDK install

From this repo (development):

```bash
cd packages/sdk-python
uv sync
uv build
```

The release also publishes SDK wheel/sdist artifacts on the GitHub release page.

## Verification

```bash
make verify
```

`make verify` runs lint/typecheck/unit tests, real Postgres/Redis integration tests, migrations, Docker clean startup, Playwright E2E, security checks, benchmarks, SDK build, and docs build.
