# Architecture Overview

## System
RAG Workspace is a monorepo with:
- `apps/api`: FastAPI service (REST + SSE), SQLAlchemy models, ingestion/retrieval/generation logic.
- `apps/web`: React/TypeScript SPA.
- `apps/docs`: Astro Starlight documentation site.
- `packages/sdk-python`: Python SDK.
- `infrastructure`: Docker/Prometheus/Grafana assets.

## Runtime components
- **API**: handles auth, workspace/KB/document management, search, chat streaming, evaluations.
- **Worker (Celery)**: runs ingestion/indexing/evaluation jobs.
- **PostgreSQL + pgvector**: primary data store and vector/full-text indexes.
- **Redis**: Celery broker/result backend and rate-limit/ephemeral coordination.
- **Storage**: local filesystem by default; S3-compatible optional.

## Core flows

### Ingestion
Upload -> validate -> store original -> parse -> normalize -> chunk -> embed -> persist index -> mark ready.
State is tracked per document/job; failures are recorded with retry support.

### Query / RAG
Question -> authz -> retrieve candidates (vector/FTS/hybrid RRF) -> optional rerank -> context assembly -> generation -> citation validation -> stream/persist.

## Security boundaries
- Every query scoped by workspace membership/role.
- Provider credentials encrypted at rest; secrets never logged.
- Uploaded files treated as untrusted; parsing bounded by size/time.
- Retrieved content treated as untrusted data (prompt-injection mitigations, not a perfect defense).

## Observability
- JSON structured logs with request IDs.
- Prometheus metrics endpoint.
- OpenTelemetry instrumentation hooks (opt-in export).
