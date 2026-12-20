---
title: Setup
description: Local setup for RAG Workspace.
---

## Prerequisites

- Docker + Docker Compose
- Python 3.12+ and `uv`
- Bun

## Local development

1. Copy `.env.example` to `.env` and set secrets.
2. Start infra: `make infra-up`
3. Apply migrations: `make migrate`
4. Start API: `make api-dev`
5. Start web: `make web-dev`
6. Open `http://localhost:5173` and complete first-run setup.

## Docker Compose

```bash
docker compose up -d --build
```

API: `http://localhost:8000` (`/healthz`, `/readyz`, `/docs`)

## Verification

```bash
make verify
```

`make verify` runs lint/typecheck/unit tests, real Postgres/Redis integration tests, migrations, Docker clean startup, Playwright E2E, security checks, benchmarks, SDK build, and docs build.
