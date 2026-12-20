# RAG Workspace - Implementation Plan

## Scope
Build a production-oriented, self-hosted document intelligence platform (v0.1.0-rc.1) with hybrid retrieval, cited RAG answers, multi-provider AI, evaluation, and operational tooling. This plan prioritizes a coherent, verifiable end-to-end system over speculative breadth.

## Guiding Decisions
- Monorepo: `apps/api` (FastAPI), `apps/web` (React+TS), `apps/docs` (Astro Starlight), `packages/sdk-python`, `infrastructure`, `tests`.
- Single Postgres (pgvector) + Redis + Celery worker. No extra services by default.
- Default local/dev mode works with deterministic mock providers (no paid APIs, no large model downloads).
- Ollama/local OpenAI-compatible endpoints supported via explicit config; SSRF protections enforced.
- Storage abstraction: local filesystem default, S3-compatible optional.
- Auth: server-side sessions (HttpOnly cookie) + workspace RBAC + hashed API keys.
- Retrieval: pgvector cosine + Postgres FTS + RRF fusion; optional reranker adapter (no-op default).
- Citations: server-generated citation IDs mapped to retrieved chunks; validated before persistence/stream completion.
- Ingestion: async Celery pipeline with idempotent state transitions, retries/backoff, timeouts, cancellation.
- Observability: structured JSON logs, request IDs, Prometheus metrics, OpenTelemetry hooks; Grafana/Prometheus optional compose profile.
- Security: Argon2id, CSRF for cookie-auth mutating routes, rate limits, strict upload validation, encrypted provider secrets, audit logs.

## Milestones & Deliverables

### M0 - Foundation
- Repo scaffold, AGENTS/README/LICENSE/community docs, .env.example, Makefile, compose.yaml.
- uv/bun projects, lint/type/test tooling config, CI skeleton, basic scripts.
- Docs: architecture overview, ADR-0001 (stack/monorepo), progress tracker.
- Exit: `make lint`/basic checks run on scaffold.

### M1 - Backend Foundation
- FastAPI app factory, config (pydantic-settings), structured logging, request IDs, error model.
- DB engine/session (SQLAlchemy 2.x async), Alembic, pgvector enablement migration.
- Redis client, Celery app, health/ready/metrics endpoints.
- Exit: app boots, migrations run on fresh Postgres, health checks pass.

### M2 - Auth & Workspaces
- Models: users, sessions, workspaces, memberships, invitations, api_keys, audit_logs.
- First-run setup, login/logout/me, password change, invitation accept.
- Argon2id hashing, secure session cookies, CSRF, brute-force/rate limiting.
- RBAC + workspace-scoped dependencies; API key auth (hashed, expiring, revocable).
- Exit: unit+integration tests for auth/RBAC/isolation.

### M3 - Document Ingestion
- Models: knowledge_bases, documents, document_versions, chunks, jobs, index_configs.
- Upload endpoint (multipart), size/type/content validation, SHA-256 dedupe, local storage.
- Parsers: PDF/DOCX/TXT/MD/CSV/HTML; normalization; metadata extraction.
- Chunkers: recursive, paragraph, markdown-heading, token-based; config persisted.
- Celery ingestion task: validate->store->parse->normalize->chunk->embed->index->ready.
- Idempotency, retries w/ backoff+jitter, timeouts, cancellation, safe reindex, cleanup on delete.
- Exit: integration tests with real Postgres/Redis/Celery-eager path.

### M4 - Retrieval Engine
- Embedding storage in pgvector (dimension/model tracked per index).
- FTS tsvector + GIN index; semantic vector search; hybrid RRF fusion.
- Filters (kb/document/tag), configurable top-k/candidates/threshold, dedupe, token-aware context assembly.
- Search API + retrieval playground API responses include scores/locations/latency.
- Exit: tests for keyword/vector/hybrid ranking and workspace isolation.

### M5 - AI Generation & RAG
- Provider interfaces/adapters: mock (default), OpenAI-compatible, Gemini, Ollama; embedding adapters same + optional sentence-transformers (guarded).
- Provider config/secret storage (encrypted), test-connection endpoint.
- RAG pipeline: validate->retrieve->fuse->(optional rerank)->context->generate->validate citations->persist.
- SSE streaming chat endpoint, conversations/messages/citations persistence, feedback/regenerate/stop/export.
- Prompt-injection mitigations (untrusted context framing, citation validation, no tool execution).
- AI Gateway compatibility via OpenAI-compatible adapter config examples.
- Exit: deterministic e2e chat with mock provider; citation validation tests.

### M6 - Frontend
- Vite React TS app, Tailwind + shadcn/ui, TanStack Query, Router, RHF+Zod.
- Pages: setup/login, dashboard, knowledge bases/docs/upload, chat (3-panel), retrieval playground, evaluations, providers/settings, admin/jobs/audit/health.
- Typed API client from OpenAPI, auth/session handling, dark/light, accessible components, loading/empty/error states.
- Exit: build passes; vitest component tests; Playwright smoke flows.

### M7 - Evaluation
- Datasets/cases/runs/results models + API.
- Metrics: Precision@K, Recall@K, MRR, nDCG@K, citation validity/coverage, latency, token/cost (known only).
- Runner compares vector/keyword/hybrid and chunk configs; deterministic fixtures for local runs.
- Dashboard charts + JSON/CSV export.
- Exit: reproducible fixture evaluation runs without external APIs.

### M8 - Security & Observability
- Threat model doc, security hardening review, SSRF-safe endpoint validation, upload limits/sandboxing notes.
- Prometheus metrics + /metrics, OTEL instrumentation hooks, request correlation.
- Audit log coverage, secret redaction, dependency/container scan configs.
- Exit: negative security tests pass.

### M9 - SDK & Docs
- Python SDK (httpx) + typed models, streaming support.
- Examples + sample documents + expected eval fixtures.
- Astro Starlight docs site, README, API reference, architecture diagrams, troubleshooting, backup/restore.
- Exit: docs build, sdk builds.

### M10 - CI/CD & Performance
- GitHub Actions workflows (lint/type/test/build/e2e/scan/sbom/release-dry).
- Docker multi-stage images, non-root, healthchecks.
- Benchmark scripts with recorded methodology/output format.
- Exit: local CI-equivalent commands pass.

### M11 - Release Readiness
- Full verification, fresh compose bring-up, migration/backup-restore checks.
- Browser/manual smoke verification, accessibility pass.
- Release readiness report, changelog, v0.1.0-rc.1 prep.
- Exit: Definition of Done checklist satisfied or gaps explicitly documented.

## Risk Controls
- No fabricated metrics/screenshots/live-provider claims.
- No destructive git operations; no pushes/publishes.
- External-provider live tests only when credentials explicitly configured.
- Keep default stack lightweight; optional heavy integrations guarded.

## Verification Strategy
Per milestone: run targeted tests/lint/typecheck/build. Before release: run full `make verify` (or equivalent), docker compose clean start, e2e, and document results in `docs/release-readiness-report.md`.
