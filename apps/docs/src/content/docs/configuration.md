---
title: Configuration
description: Environment variables and runtime configuration.
---

RAG Workspace is configured via environment variables. Copy `.env.example` to `.env` for local runs.

## Core

| Variable | Default (dev) | Notes |
|---|---|---|
| `APP_ENV` | `local` | `local`, `test`, or `production` |
| `APP_NAME` | `RAG Workspace API` | Display name |
| `APP_SECRET` | `dev-insecure-secret-change-me` | App secret; must be set to a strong value in production |
| `SECRET_KEY` | `dev-insecure-secret-change-me` | Session/signing key; production requires >= 32 chars and not default |
| `CREDENTIALS_ENCRYPTION_KEY` | (empty) | Fernet key material for provider secrets; **required in production** (>= 32 chars). In dev/test falls back to `SECRET_KEY` |
| `CREDENTIALS_ENCRYPTION_KEY_PREVIOUS` | (empty) | Optional previous key for rotation/decrypt fallback |
| `API_HOST` / `API_PORT` | `0.0.0.0` / `8000` | API bind |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed origins |

## Database / Redis

| Variable | Default | Notes |
|---|---|---|
| `POSTGRES_HOST/PORT/DB/USER/PASSWORD` | local compose values | Postgres connection |
| `DATABASE_URL` | derived | SQLAlchemy/Postgres DSN |
| `REDIS_URL` | `redis://localhost:6379/0` | App Redis |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | redis db 1/2 | Worker broker/result |

## Storage / ingestion

| Variable | Default | Notes |
|---|---|---|
| `STORAGE_BACKEND` | `local` | `local` (default) or S3-compatible |
| `STORAGE_LOCAL_PATH` | `./storage` | Local upload path |
| `S3_*` | empty | S3/MinIO settings when `STORAGE_BACKEND=s3` |
| `MAX_UPLOAD_MB` | `25` | Upload size limit |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `800` / `120` | Chunking defaults |
| `EMBEDDING_DIM` | `384` | Vector dimension (mock provider) |

## Auth / limits

| Variable | Default | Notes |
|---|---|---|
| `SESSION_COOKIE_NAME` | `rag_session` | Session cookie |
| `SESSION_TTL_HOURS` | `72` | Session lifetime |
| `RATE_LIMIT_PER_MINUTE` | `120` | API rate limit |
| `ENABLE_METRICS` | `true` | Prometheus metrics endpoint |
| `OTEL_ENABLED` | `false` | OpenTelemetry export (off by default) |

## Production notes

- Set strong unique `SECRET_KEY` and `CREDENTIALS_ENCRYPTION_KEY`.
- Use HTTPS and secure cookies behind a trusted reverse proxy.
- Do not use default secrets; the API refuses insecure production startup.
- Configure CORS to trusted origins only.
