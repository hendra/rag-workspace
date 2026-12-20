---
title: Architecture
description: System architecture and data flow.
---

## Overview

```mermaid
flowchart LR
  U[User / Browser] --> W[Web App
React + TypeScript]
  W -->|REST + SSE| A[API
FastAPI]
  A --> P[(PostgreSQL + pgvector)]
  A --> R[(Redis)]
  A --> S[(Storage
Local / S3-compatible)]
  A --> Q[Celery Worker]
  Q --> P
  Q --> S
  Q --> E[Embedding Provider
Mock / OpenAI-compatible / Ollama]
  A --> G[Generation Provider
Mock / OpenAI-compatible / Gemini / Ollama]
```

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
