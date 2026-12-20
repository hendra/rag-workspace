# ADR 0001: Stack and Monorepo

- Status: Accepted
- Date: 2026-12-20

## Context
The project needs a self-hosted, production-oriented RAG platform with strong Python AI ecosystem support, a modern typed web UI, and simple local deployment.

## Decision
- Use a monorepo with `apps/api` (FastAPI/Python), `apps/web` (React/TS/Vite), `apps/docs` (Astro Starlight), `packages/sdk-python`.
- Use PostgreSQL + pgvector for relational + vector + FTS retrieval in one operational datastore.
- Use Celery + Redis for async ingestion/evaluation jobs.
- Use Docker Compose as the default deployment/dev path.
- Use deterministic mock providers for default local/CI verification.

## Consequences
- One DB simplifies hybrid retrieval and transactional integrity.
- Celery adds operational components but gives reliable background processing.
- Mock providers enable reproducible tests without paid APIs.
- Optional providers (Ollama/Gemini/OpenAI-compatible/AI Gateway) are adapter-based.
