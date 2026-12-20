# Changelog

All notable changes to this project will be documented in this file.

## [0.1.0-rc.1] - Unreleased (RC prep)

### Added
- Monorepo: FastAPI API, React/TS web, Astro Starlight docs, Python SDK, Docker Compose stack.
- Auth: setup/login/logout, Argon2id, session+CSRF, RBAC workspaces, invitations, hashed API keys, audit logs.
- Ingestion: PDF/DOCX/TXT/MD/CSV/HTML parsing, chunking, embeddings, pgvector indexing, Celery async worker path.
- Retrieval/RAG: pgvector semantic + Postgres FTS hybrid (RRF), cited chat with SSE, conversation history/export.
- Evaluation: datasets/cases/runs, Precision@K/Recall@K/MRR/nDCG, JSON/CSV export.
- Ops: health/ready/metrics, request IDs, OTEL hooks (off by default), Prometheus profile, CI/security/SBOM workflows.

### Security
- Removed unused `orjson` (OSV-verified PYSEC-2026-4403..4406; no fixed upstream release) and removed pip-audit ignore flags.
- Encrypted provider secrets at rest (Fernet, `enc:v1:`), production key validation, rotation fallback, migration script.
- Invitation acceptance for existing users requires password verification.
- Storage path traversal guard; SSRF base-URL validation for providers.
- Container hardening: multi-stage API image, non-root runtime, minimal packages, `.dockerignore`, pinned base image digest.
- Trivy (updated DB): web 0 HIGH/CRITICAL; API 59 HIGH / 0 CRITICAL / 0 python-pkg (Debian base OS no-fix/fix-deferred; documented exceptions).

### Verification
- `make verify` PASS (lint/type/unit/integration/security/benchmarks/docker clean startup/Playwright E2E).
- Real async Celery ingestion verified (task registered and processed to ready/succeeded).
