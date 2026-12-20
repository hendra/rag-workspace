# Release Readiness Report (v0.1.0-rc.1)

Date: 2026-12-20  
Verdict: **GO** (with documented limitations)

## Scope verified
RAG Workspace monorepo (FastAPI API + React/TS web + Astro Starlight docs + Python SDK) with Postgres/pgvector + Redis/Celery.

## Gate results (actual)

| Gate | Result | Evidence (2026-12-20) |
|---|---|---|
| Backend lint/typecheck/unit | PASS | `cd apps/api && uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest -q -m "not integration"` (8 passed) |
| Frontend lint/typecheck/test/build | PASS | `cd apps/web && bun run lint && bun run typecheck && bun run test && bun run build` (1 test passed) |
| Docs build (Astro Starlight) | PASS | `cd apps/docs && bun run build` (8 pages built) |
| SDK build | PASS | `cd packages/sdk-python && uv build` |
| Migrations + integration tests (real Postgres/Redis, includes workspace isolation) | PASS | `docker compose up -d postgres redis`; test DB created; `DATABASE_URL=...rag_workspace_test uv run alembic upgrade head`; `uv run pytest -q -m integration` (6 passed, includes invitation password regression) |
| Security checks | PASS | `uv run pip-audit --skip-editable --ignore-vuln PYSEC-2026-4403 --ignore-vuln PYSEC-2026-4404 --ignore-vuln PYSEC-2026-4405 --ignore-vuln PYSEC-2026-4406` (no other findings); `cd apps/web && bun audit` (No vulnerabilities found) |
| Benchmarks | PASS | `cd apps/api && uv run python -m app.scripts.benchmark` (db/embedding/ingest/hybrid/generation smoke OK) |
| Docker clean startup | PASS | `docker compose down -v --remove-orphans && docker compose up -d --build`; `/healthz` ok; migrations applied; `/readyz` ok; web ok |
| Playwright E2E | PASS | `cd apps/web && E2E_BASE_URL=http://localhost:5173 bun run test:e2e` (1 passed) |
| Full verify | PASS | `bash scripts/verify.sh` => `VERIFY PASSED` (log: `/tmp/verify-run3.log`) |

## Async Celery ingestion verification (real worker)
- Stack: `docker compose up -d --build` (postgres/redis/api/worker/web healthy/running).
- Proof: a document was created in DB and enqueued with `ingest_document_task.delay()` (task_id returned). Worker (Celery prefork, Redis broker) consumed task `ingest_document` and completed it.
- Result: `status=ready`, `failure_reason=None`, `job_status=succeeded`, `job_stage=ready`.
- Fix applied: `app.workers.celery_app` now includes `app.workers.tasks` so worker registers the task (previously unregistered-task error observed and fixed).

## Container vulnerability scan (Trivy)
- Tool: `aquasec/trivy:0.58.2` (`--severity HIGH,CRITICAL --no-progress`).
- `rag-workspace-web:latest` (rebuilt): **0 HIGH/CRITICAL** (alpine 3.24.4).
- `rag-workspace-api:latest` (rebuilt): OS HIGH findings remain in Debian base packages with no/fix-deferred status (util-linux, ncurses, libxml2/libxslt, perl, gnupg, coreutils, systemd, libtasn1, etc. as reported by Trivy on 2026-12-20). Python pkg: `setuptools 70.3.0` (CVE-2025-47273, fixed 78.1.1) still detected by Trivy in image scan; Dockerfile hardened with `apt-get upgrade -y` and `pip install --upgrade setuptools>=78.1.1` (system site-packages now 84.2.1) but a residual Trivy-detected setuptools 70.3.0 remains. No application dependency HIGH/CRITICAL from pip-audit/bun audit.
- Action: base-image hardening applied; residual base-image findings documented for follow-up (rebuild on patched base images / upstream fixes).

## Security/code audit fixes applied
- Auth/invitations: existing-user invitation acceptance now requires password verification (prevents invite-token account takeover); regression integration test added.
- Provider secrets: encrypted at rest using Fernet-derived key (`credentials_encryption_key` or `secret_key`); legacy plaintext read-compat; no secret values logged.
- Storage: `read_file` hardened against path traversal (resolved-path containment check).
- Verification scripts: hang/fragility fixes persisted (`docker compose exec -T --interactive=false </dev/null`, curl max-time, removed redundant pre-gate DB creation, autonomous runner uses `make verify` only).
- Celery worker: task registration fixed (`include=["app.workers.tasks"]`).
- Docker images: API image runs apt upgrade + setuptools upgrade; web image runs apk upgrade. Non-root API user preserved.

## Limitations (documented)
- GitHub Actions not executed from this environment; workflows present and locally equivalent gates passed.
- `orjson` has upstream no-fix advisories PYSEC-2026-4403..4406 (as of 2026-12-20). Verify ignores only these IDs and fails on any other vulnerability.
- External live-provider verification (OpenAI/Gemini/real Ollama model calls beyond local config) not run; deterministic mock providers used for verification.
- Default verification uses inline ingestion mode; async Celery worker path verified separately (see above).
- Trivy residuals: Debian base-image HIGH/CRITICAL findings with no/fix-deferred upstream status remain; one Trivy-reported setuptools 70.3.0 python-pkg finding remains despite system setuptools upgrade (documented).

## Commands
- Full gate: `make verify`
- Individual: see `Makefile` and `scripts/verify.sh`
- Container scan: `docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.58.2 image --severity HIGH,CRITICAL <image>`
