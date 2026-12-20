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
- `make verify` passed (backend lint/type/unit, frontend lint/type/test/build, docs build, SDK build, real Postgres/Redis migrations+integration tests, security checks, benchmarks, Docker clean startup, Playwright E2E).
- Real asynchronous Celery ingestion verified: task enqueued to Redis broker, worker processed `ingest_document`, document/job reached ready/succeeded.
- Container vulnerability scan executed with Trivy (web image 0 HIGH/CRITICAL; API image has base-image no-fix/fix-deferred HIGH findings and a residual Trivy-reported setuptools 70.3.0 finding despite image hardening).

## Security fixes included in RC prep
- Invitation acceptance for existing users now requires password verification (prevents invite-token account takeover).
- Provider secrets encrypted at rest (Fernet-derived key; legacy plaintext read-compat).
- Storage read path hardened against path traversal.
- API Docker image hardened (apt upgrade + setuptools upgrade); web image hardened (apk upgrade).

## Known limitations
- GitHub Actions not executed from this environment; workflows are present.
- `orjson` has no-fix upstream advisories (PYSEC-2026-4403..4406) as of 2026-12-20; verify ignores only these IDs.
- External live-provider verification not run (OpenAI/Gemini/real Ollama model calls); deterministic mock providers used for verification.
- Default mode uses inline ingestion for deterministic local behavior; async Celery path is supported and verified.

## Artifacts
- Source: `hendra/rag-workspace`
- Docs: `apps/docs` (Astro Starlight build)
- SDK: `packages/sdk-python` (`uv build`)
- SBOM: CI workflow (`.github/workflows/sbom.yml`)
