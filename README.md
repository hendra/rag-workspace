# RAG Workspace

An open-source, self-hosted document intelligence platform with hybrid search, retrieval-augmented generation, trustworthy citations, multi-provider AI support, and comprehensive retrieval evaluation.

> Status: active development (`v0.1.0-rc.1` preparation). This repository is being built milestone-by-milestone with verification at each step.

## What it does

- Upload documents (PDF, DOCX, TXT, Markdown, CSV, HTML) into workspace-scoped knowledge bases.
- Ingest asynchronously: parse, normalize, chunk, embed, and index.
- Search with semantic vectors, PostgreSQL full-text, or hybrid (RRF) retrieval.
- Chat with your documents using RAG responses that include verifiable source citations.
- Compare retrieval strategies and run evaluation datasets/metrics.
- Run locally with Docker Compose, with optional local inference via Ollama.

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
  Q --> E[Embedding Provider]
  A --> G[Generation Provider]
  subgraph Providers
    E
    G
    M[Mock / OpenAI-compatible / Gemini / Ollama / AI Gateway]
  end
```

## Quick start (Docker)

```bash
git clone https://github.com/hendra/rag-workspace.git
cd rag-workspace
cp .env.example .env
docker compose up --build -d
```

Then open:
- Web: http://localhost:5173
- API: http://localhost:8000
- API docs: http://localhost:8000/docs

The default configuration uses deterministic mock AI providers so the stack runs without paid APIs or large model downloads.

## Local development

Prerequisites: Python 3.12+, uv, Bun, Docker, Docker Compose.

```bash
make setup
make infra-up
make migrate
make api-dev      # terminal 1
make worker-dev   # terminal 2
make web-dev      # terminal 3
```

## Verification

Run the full release gate locally:

```bash
make verify
```

This runs backend/frontend lint+typecheck+tests+build, real Postgres/Redis integration tests (including workspace isolation), migrations, Docker clean startup, Playwright E2E, security checks, benchmarks, SDK build, and docs build. See `scripts/verify.sh`.

## Configuration

See `.env.example` for all options. Key areas:
- Database/Redis/Storage
- Auth/session/registration
- AI providers (mock, OpenAI-compatible, Gemini, Ollama, AI Gateway)
- Upload limits and observability

Provider secrets are stored encrypted when configured through the app. Never commit real credentials.

## Security

Security is a core requirement (workspace isolation, Argon2id, session hardening, API key hashing, encrypted provider secrets, upload validation, SSRF protections, audit logs). See [SECURITY.md](SECURITY.md) and `docs/security/`.

## Limitations (current)

- Project is under active milestone-based implementation; see `docs/progress.md` for verified status.
- External live-provider verification requires explicit credentials and is reported separately.
- Optional OCR/S3/observability profiles are supported by design but may require environment-specific setup.

## Documentation

Docs source lives in `apps/docs` (Astro Starlight) and `docs/`. Key docs:
- `docs/implementation-plan.md`
- `docs/progress.md`
- `docs/architecture/overview.md`

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Please read [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).

## Author

Hendra Nicholas
