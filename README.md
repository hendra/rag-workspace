# RAG Workspace

[![CI](https://github.com/hendra/rag-workspace/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/hendra/rag-workspace/actions/workflows/ci.yml)
[![Security](https://github.com/hendra/rag-workspace/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/hendra/rag-workspace/actions/workflows/security.yml)
[![Release](https://img.shields.io/github/v/release/hendra/rag-workspace?include_prereleases&label=release)](https://github.com/hendra/rag-workspace/releases/tag/v0.1.0-rc.1)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Self-hosted document intelligence workspace for uploading documents, hybrid retrieval (pgvector + Postgres FTS), and cited RAG chat.

> **Status:** experimental prerelease (`v0.1.0-rc.1`, `GO_WITH_EXCEPTIONS`). Not production-ready. See [Security limitations](#security-limitations).

## Product overview

RAG Workspace is a monorepo application (FastAPI + React/TypeScript + Postgres/pgvector + Redis/Celery) that lets you:

- Upload documents (PDF, DOCX, TXT, Markdown, CSV, HTML) into workspace-scoped knowledge bases.
- Ingest asynchronously: parse, normalize, chunk, embed, and index.
- Search with semantic vectors, PostgreSQL full-text, or hybrid (RRF) retrieval.
- Chat with documents using RAG responses that include source citations.
- Run retrieval evaluation datasets/runs/metrics.
- Run locally with Docker Compose using deterministic mock AI providers by default (no paid API keys required for verification).

## Screenshots

| Login / Setup | Workspace |
|---|---|
| ![Login](docs/assets/app-login.png) | ![Workspace](docs/assets/app-workspace.png) |

## Architecture

```mermaid
flowchart LR
  U[User / Browser] --> W[Web App\nReact + TypeScript]
  W -->|REST + SSE| A[API\nFastAPI]
  A --> P[(PostgreSQL + pgvector)]
  A --> R[(Redis)]
  A --> S[(Storage\nLocal / S3-compatible)]
  A --> Q[Celery Worker]
  Q --> P
  Q --> S
  Q --> E[Embedding Provider\nMock / OpenAI-compatible / Ollama]
  A --> G[Generation Provider\nMock / OpenAI-compatible / Gemini / Ollama]
```

## System requirements

- Docker Engine + Docker Compose v2 (recommended)
- 4 GB RAM minimum (8 GB recommended)
- Ports: `5173` (web), `8000` (API), `5432` (Postgres), `6379` (Redis)
- Source/dev: Python 3.12+ with `uv`, Bun 1.3+, Node 20+

## Quick start (Docker Compose, from source)

```bash
git clone https://github.com/hendra/rag-workspace.git
cd rag-workspace
cp .env.example .env
docker compose up --build -d
```

Open:
- Web: http://localhost:5173
- API: http://localhost:8000 (`/healthz`, `/readyz`, `/docs`)

Complete the first-run setup in the web UI.

## Install from published GHCR images

Published prerelease images (no local build):

```bash
cp .env.example .env
RAG_TAG=v0.1.0-rc.1 docker compose -f compose.yaml -f compose.ghcr.yaml up -d --no-build --pull always
```

Images:
- `ghcr.io/hendra/rag-workspace-api:<tag>`
- `ghcr.io/hendra/rag-workspace-web:<tag>`

The worker uses the API image. Images are published by the `Container Images` workflow; verify availability on the package pages before relying on a tag.

## Python SDK

Local build/install from source:

```bash
cd packages/sdk-python
uv sync
uv build
```

Release artifacts (wheel/sdist) are attached to the [GitHub prerelease](https://github.com/hendra/rag-workspace/releases/tag/v0.1.0-rc.1).

## Configuration

Copy `.env.example` to `.env`. Key settings:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Session/signing key (required strong value in production) |
| `CREDENTIALS_ENCRYPTION_KEY` | Provider-secret encryption key (required in production) |
| `POSTGRES_*` / `DATABASE_URL` | Postgres connection |
| `REDIS_URL` / `CELERY_*` | Redis + worker |
| `STORAGE_BACKEND` | `local` (default) or `s3` |
| `MAX_UPLOAD_MB` | Upload limit |
| `CORS_ORIGINS` | Allowed web origins |

See [docs: Configuration](apps/docs/src/content/docs/configuration.md) and [`.env.example`](.env.example) for the full list.

## Security limitations

- **Experimental prerelease; not production-ready.**
- Container scan (Trivy, updated DB, 2026-12-20): web image 0 HIGH/CRITICAL; API image 59 HIGH / 0 CRITICAL / 0 python-pkg. Remaining HIGHs are Debian base OS packages with no upstream fix/fix-deferred status at scan time.
- Full per-finding register: [`docs/security/container-exceptions.md`](docs/security/container-exceptions.md).
- Default verification uses deterministic mock AI providers; no live external-provider claims.
- Do not expose to untrusted networks without review. See [`SECURITY.md`](SECURITY.md).

## Documentation

- Docs site (Astro Starlight): `apps/docs/` (`cd apps/docs && bun install && bun run dev`)
- [Setup](apps/docs/src/content/docs/setup.md)
- [Configuration](apps/docs/src/content/docs/configuration.md)
- [Architecture](apps/docs/src/content/docs/architecture.md)
- [Security](apps/docs/src/content/docs/security.md)
- [Operations](apps/docs/src/content/docs/operations.md)

## Verification

```bash
make verify
```

Runs lint/typecheck/unit tests, real Postgres/Redis integration tests, Docker clean startup, Playwright E2E, security checks, benchmarks, SDK build, and docs build.

## Repository

- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Code of conduct](CODE_OF_CONDUCT.md)
- [Changelog](CHANGELOG.md)
- [License (Apache-2.0)](LICENSE)

## License

Apache-2.0. See [LICENSE](LICENSE).
