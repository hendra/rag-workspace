---
title: Architecture
description: System architecture and data flow.
---

## Monorepo

- `apps/api` - FastAPI, SQLAlchemy, Alembic, Celery
- `apps/web` - React + TypeScript + Vite
- `apps/docs` - Astro Starlight docs
- `packages/sdk-python` - Python SDK
- `infrastructure/docker` - container images

## Core services

- **Postgres + pgvector**: primary data, vector embeddings, FTS (`tsvector` + GIN)
- **Redis**: Celery broker/result backend
- **Celery worker**: async ingestion/indexing
- **Local storage**: uploaded files under `storage/` (default)

## Ingestion flow

Upload -> validate (type/size) -> SHA-256 dedupe -> store -> parse -> normalize -> chunk -> embed -> index (pgvector + FTS) -> ready.

State is tracked on documents/jobs; failures record errors; cancellation is supported.

## Retrieval flow

Query -> embed (semantic) + FTS query -> hybrid RRF fusion -> workspace-scoped results with scores/locations/latency.

## RAG flow

Validate -> retrieve -> fuse -> build context -> generate (mock/OpenAI-compatible/Gemini/Ollama adapters) -> validate citations -> persist conversation/messages/citations -> SSE stream.
