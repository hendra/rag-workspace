---
title: Operations
description: Run, troubleshoot, and observe RAG Workspace.
---

## Health checks

- API liveness: `GET /healthz`
- API readiness: `GET /readyz` (checks DB + Redis)
- Metrics: `GET /metrics`

## Common issues

### DB not ready
Check containers and run migrations:

```bash
docker compose ps
make migrate
```

### Worker not processing
Set `INGEST_INLINE=false` and run `make worker-dev`. Confirm Redis is healthy.

### Upload rejected
Check extension and `MAX_UPLOAD_MB`.

### Reset local stack

```bash
docker compose down --remove-orphans
# add -v to remove project volumes
```

## Observability

- Structured JSON logs with request IDs.
- Prometheus metrics endpoint.
- OpenTelemetry instrumentation hooks are enabled for FastAPI/HTTPX/SQLAlchemy when configured by the runtime environment.
