# RAG Workspace v0.1.0-rc.1 (Release Notes Draft)

Date: 2026-12-20
Status: RC preparation (not published/tagged)

## Summary
RAG Workspace v0.1.0-rc.1 is a self-hosted document intelligence platform with:
- FastAPI backend, React/TypeScript web UI, Astro Starlight docs, Python SDK
- Postgres + pgvector + Redis + Celery
- Workspace-scoped auth/RBAC, API keys, invitations, audit logs
- Document ingestion (PDF/DOCX/TXT/MD/CSV/HTML), chunking, embeddings, retrieval
- Hybrid search (pgvector + Postgres FTS + RRF), cited RAG chat (SSE), evaluations
- Docker Compose local stack and CI/security/SBOM workflows

## Verified (local)
- `make verify` passed (backend lint/typecheck/unit, frontend lint/type/test/build, docs build, SDK build, real Postgres/Redis migrations+integration tests, security checks, benchmarks, Docker clean startup, Playwright E2E).
- Real asynchronous Celery ingestion verified: task enqueued to Redis broker, worker processed `ingest_document`, document/job reached ready/succeeded.
- Trivy (updated DB): web image 0 HIGH/CRITICAL; API image 59 HIGH / 0 CRITICAL / 0 python-pkg. Remaining HIGHs are Debian trixie OS packages with no upstream fix/fix-deferred status (documented in `docs/security/container-exceptions.md`).
- Base image comparison (measured): trixie-slim selected (59 HIGH/0 CRITICAL) over bookworm-slim (88 HIGH/2 CRITICAL). Base image pinned by digest in Dockerfile.

## Security fixes included in RC prep
- Dependabot npm advisories fixed in PR: vite 6.4.6, vitest 4.1.12, zod 4.6.7.
- Removed unused `orjson` (PYSEC-2026-4403..4406 verified via OSV; no fix available in 3.13.0). pip-audit passes with no ignores.
- Provider secrets encrypted at rest (Fernet `enc:v1:`), production key validation, rotation fallback, migration script.
- Invitation acceptance for existing users requires password verification.
- Storage path traversal guard; provider URL SSRF validation; request body size limit.
- API image: multi-stage runtime, non-root, minimal packages, pinned base digest, `.dockerignore`.

## Known limitations / exceptions
- GitHub Actions green on PR; merge/publish requires explicit maintainer authorization.
- 59 HIGH Debian base OS package findings remain (no fix/fix-deferred upstream). See `docs/security/container-exceptions.md`. Verdict is GO_WITH_EXCEPTIONS.
- External live-provider verification not run; deterministic mock providers used.
