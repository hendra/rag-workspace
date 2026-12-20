# Progress

## Status
- Current milestone: M11 release readiness (complete)
- State: done (GO, with documented limitations)
- Last updated: 2026-12-20

## Completed / Verified
- M0 scaffold: monorepo, env/make/compose/dockerfiles, docs skeleton, CI workflow files.
- M1 backend foundation: FastAPI app/config/logging/request IDs/errors, async DB/Redis, Alembic + pgvector migrations, health/ready/metrics, Celery app.
- M2 auth/workspaces: setup/login/logout/me, Argon2id sessions + CSRF, workspace RBAC, hashed API keys, password change, invitation create/list/accept, basic auth rate limiting.
- M3 ingestion: upload validation, SHA-256 dedupe, local storage, PDF/DOCX/TXT/MD/CSV/HTML parsing, chunking strategies, inline ingest + Celery task, reindex/cancel endpoints.
- M4 retrieval: pgvector semantic + Postgres FTS + hybrid RRF search endpoint, workspace-scoped.
- M5 RAG/chat: mock deterministic generation, provider registry/adapters + provider config/test endpoints, cited chat persistence, SSE endpoint, conversations/messages/export/feedback.
- M6 frontend: tabbed UI for Dashboard, Knowledge Bases, Search & Chat, Evaluations, Providers, Admin/jobs/audit/health; dark mode toggle; API client with credentials/CSRF.
- M7 evaluation: dataset/case/run APIs, Precision@K/Recall@K/MRR/nDCG, JSON/CSV export, UI run/list.
- M8 security/observability: OTEL wiring (best-effort, no-op unless enabled), Prometheus metrics, request IDs, audit logs, SSRF provider URL validation hardened, request body size limit, threat model documented. Dependency audits pass (bun audit clean; pip-audit clean except explicitly ignored no-fix orjson advisories documented).
- M9 docs/sdk: Astro Starlight docs site builds; generated OpenAPI snapshot included; Python SDK builds.
- M10 CI/CD/perf: CI/security/SBOM/release-dry workflows present and fixed for Astro docs; local CI-equivalent verify script passes; Docker multi-stage images build and start cleanly; benchmark script runs.
- M11 release readiness: full `make verify` passed on 2026-12-20.

## Verification Log (actual)
- 2026-12-20: Backend lint/typecheck/unit PASS (`ruff check .`, `ruff format --check .`, `mypy app`, `pytest -q -m "not integration"` = 8 passed).
- 2026-12-20: Frontend lint/typecheck/test/build PASS (`bun run lint/typecheck/test/build`, vitest 1 passed).
- 2026-12-20: Docs build PASS (Astro Starlight, 8 pages).
- 2026-12-20: SDK build PASS (`uv build`).
- 2026-12-20: Real Postgres/Redis integration PASS (6 passed) including workspace isolation and invitation-password regression.
- 2026-12-20: Benchmarks PASS (`python -m app.scripts.benchmark`).
- 2026-12-20: Docker clean startup PASS (`docker compose down -v --remove-orphans && docker compose up -d --build`, healthz/readyz/web OK, migrations applied).
- 2026-12-20: Playwright E2E PASS (1 passed).
- 2026-12-20: Security checks PASS (`bun audit` no vulnerabilities; `pip-audit` no findings except explicitly ignored no-fix orjson PYSEC-2026-4403..4406).
- 2026-12-20: Real async Celery ingestion PASS (worker registered task after fix; enqueued task processed to ready/succeeded).
- 2026-12-20: Container scan PASS/RECORDED (Trivy; web 0 HIGH/CRITICAL, API has base-image/residual findings documented).
- 2026-12-20: Full `bash scripts/verify.sh` PASS (VERIFY PASSED).

## Limitations / Non-blocking notes
- GitHub Actions were not executed from this environment at time of local verification; workflows are present/fixed and local CI-equivalent verify passed. Remote CI must be monitored on PR.
- Trivy container scan executed: web image 0 HIGH/CRITICAL; API image has Debian base-image HIGH/CRITICAL no-fix/fix-deferred findings and a residual Trivy-reported setuptools 70.3.0 finding despite image hardening. No app-dependency HIGH/CRITICAL from pip-audit/bun audit.
- External live-provider verification (OpenAI/Gemini/Ollama remote) not run (no credentials / out of scope for deterministic default verify).
- `orjson` has no-fix upstream advisories (PYSEC-2026-4403..4406) as of 2026-12-20; verify ignores only these specific IDs and fails on any other finding.
- Default verify uses inline ingestion mode; real async Celery worker ingestion was separately verified (task registered/processed to ready).

## Exact Next Actionable Task
Monitor PR GitHub Actions to green; address any remote CI failures; obtain human authorization before merging PR or publishing/tagging release.
