---
title: API Reference
description: API summary and OpenAPI.
---

Interactive OpenAPI is served by the API at `/docs` (Swagger UI) and `/openapi.json`.

A generated OpenAPI snapshot is also included in this docs build: [`openapi.json`](/openapi.json).

## Main endpoints

### Health
- `GET /healthz`
- `GET /readyz`
- `GET /metrics` (Prometheus)

### Auth / workspaces
- `POST /api/v1/auth/setup`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`
- `POST /api/v1/auth/password/change`
- `GET/POST /api/v1/auth/workspaces`
- `POST /api/v1/auth/workspaces/{id}/invitations`
- `GET /api/v1/auth/workspaces/{id}/invitations`
- `POST /api/v1/auth/invitations/accept`
- `GET/POST/DELETE /api/v1/auth/workspaces/{id}/api-keys`

### Knowledge bases / ingestion
- `GET/POST /api/v1/workspaces/{id}/knowledge-bases`
- `GET /api/v1/workspaces/{id}/knowledge-bases/{kb}/documents`
- `POST /api/v1/workspaces/{id}/knowledge-bases/{kb}/documents` (multipart)
- `POST /api/v1/workspaces/{id}/documents/{doc}/reindex`
- `POST /api/v1/workspaces/{id}/documents/{doc}/cancel`

### Retrieval / RAG
- `POST /api/v1/workspaces/{id}/knowledge-bases/{kb}/search`
- `POST /api/v1/workspaces/{id}/chat`
- `POST /api/v1/workspaces/{id}/chat/stream` (SSE)
- `GET /api/v1/workspaces/{id}/conversations`
- `GET /api/v1/workspaces/{id}/conversations/{cid}/messages`
- `GET /api/v1/workspaces/{id}/conversations/{cid}/export`
- `POST /api/v1/workspaces/{id}/messages/{mid}/feedback`

### Evaluations / providers / admin
- `GET/POST /api/v1/workspaces/{id}/evaluations/datasets`
- `GET/POST /api/v1/workspaces/{id}/evaluations/datasets/{ds}/cases`
- `GET/POST /api/v1/workspaces/{id}/evaluations/runs`
- `GET/POST /api/v1/workspaces/{id}/providers`
- `POST /api/v1/workspaces/{id}/providers/test`
- `GET /api/v1/workspaces/{id}/jobs`
- `GET /api/v1/workspaces/{id}/audit-logs`

## Auth

- Browser: session cookie (`HttpOnly`) + CSRF token for mutating requests.
- API: `Authorization: Bearer <api-key>` (workspace-bound, hashed at rest).
