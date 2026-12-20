# Release Readiness Report (v0.1.0-rc.1)

Date: 2026-12-20  
Verdict: **GO_WITH_EXCEPTIONS** (no blocking critical/high app/runtime findings; documented upstream base-image exceptions)

## Scope verified
RAG Workspace monorepo (FastAPI API + React/TS web + Astro Starlight docs + Python SDK) with Postgres/pgvector + Redis/Celery.

## Verification gates (actual, 2026-12-20)

| Gate | Result | Evidence |
|---|---|---|
| Backend lint/typecheck/unit | PASS | `ruff check . && ruff format --check . && mypy app && pytest -q -m "not integration"` (11 passed) |
| Frontend lint/typecheck/test/build | PASS | `bun run lint && bun run typecheck && bun run test && bun run build` (1 passed) |
| Docs build (Astro Starlight) | PASS | `cd apps/docs && bun run build` (8 pages) |
| SDK build | PASS | `cd packages/sdk-python && uv build` |
| Migrations + integration tests (real Postgres/Redis) | PASS | Alembic upgrade + `pytest -q -m integration` (6 passed; includes workspace isolation + invitation-password regression) |
| Security checks | PASS | `uv run pip-audit --skip-editable` (no known vulnerabilities); `bun audit` (No vulnerabilities found) |
| Benchmarks | PASS | `python -m app.scripts.benchmark` (db/embedding/ingest/hybrid/generation smoke OK) |
| Docker clean startup | PASS | `docker compose down -v --remove-orphans && docker compose up -d --build`; healthz/readyz/web OK; migrations applied |
| Playwright E2E | PASS | `cd apps/web && E2E_BASE_URL=http://localhost:5173 bun run test:e2e` (1 passed) |
| Full verify | PASS | `bash scripts/verify.sh` => `VERIFY PASSED` (log: `/tmp/verify-run5.log`) |

## Dependabot alerts (GitHub CLI, 2026-12-20)

All 12 open alerts on `main` were investigated. All affect `apps/web/package.json` (npm) and are fixed in this PR by dependency upgrades already present in lockfile:

| Alert | Pkg | Severity | Scope | Patched | PR version | Status in PR |
|---|---:|---:|---:|---:|---:|---|
| #12 GHSA-p4f5-76q4-ffq7 / CVE-2026-140097 | vite | critical | dev | 6.4.6 | 6.4.6 | fixed |
| #11 GHSA-mrhx-c7xc-m3w5 / CVE-2023-54404 | zod | high | runtime | 4.6.6 | 4.6.7 | fixed |
| #10 GHSA-9jrq-w75r-8gcw / CVE-2026-112945 | vite | low | dev | 6.4.4 | 6.4.6 | fixed |
| #9 GHSA-rq7h-c2jc-7f22 / CVE-2026-112946 | vite | medium | dev | 6.4.4 | 6.4.6 | fixed |
| #8 GHSA-r825-w8mm-5pxw / CVE-2026-112944 | vite | medium | dev | 6.4.4 | 6.4.6 | fixed |
| #7 GHSA-587h-7wmj-h5pm / CVE-2026-112942 | vite | high | dev | 6.4.4 | 6.4.6 | fixed |
| #6 GHSA-698v-4r3x-3vcv / CVE-2026-112943 | vite | medium | dev | 6.4.4 | 6.4.6 | fixed |
| #5 GHSA-82fw-gwwq-j7x9 / CVE-2026-84373 | vitest | medium | dev | 4.1.11 | 4.1.12 | fixed |
| #4 GHSA-v6wh-96g9-6wx3 / CVE-2026-53632 | vite | medium | dev | 6.4.3 | 6.4.6 | fixed |
| #3 GHSA-fx2h-pf6j-xcff / CVE-2026-53571 | vite | medium | dev | 6.4.3 | 6.4.6 | fixed |
| #2 GHSA-5xrq-8626-4rwp / CVE-2026-47429 | vitest | critical | dev | 3.2.6 | 4.1.12 | fixed |
| #1 GHSA-4w7w-66w2-5vf9 / CVE-2026-39365 | vite | medium | dev | 6.4.2 | 6.4.6 | fixed |

Notes: alerts remain open on GitHub because they are calculated against `main` (not this PR branch). No dismissals/suppressions. No other manifests affected.

## Python dependency advisories (orjson / PYSEC)

- Verified against OSV (`api.osv.dev`): PYSEC-2026-4403 (GHSA-8w9h-qcf8-jg86/CVE-2026-111182), PYSEC-2026-4404 (GHSA-gxwc-9pfr-x84p/CVE-2026-111186), PYSEC-2026-4405 (GHSA-xx49-6mph-j9xm/CVE-2026-111189), PYSEC-2026-4406 (GHSA-x24x-6cph-g679/CVE-2026-120506) affect orjson <= 3.13.0 with no fixed version listed (last_affected 3.13.0).
- orjson was **not used** by application code (`apps/api/app` has no orjson import). It was removed from `apps/api/pyproject.toml` and `uv.lock`.
- `pip-audit --skip-editable` now passes with **no ignored advisories**.

## Container scan (Trivy 0.58.2, HIGH/CRITICAL, updated DB, rebuilt images)

- `rag-workspace-web:latest`: **0 HIGH/CRITICAL** (Alpine 3.24.4).
- `rag-workspace-api:latest` (trixie, pinned digest): **59 HIGH, 0 CRITICAL, 0 python-pkg** findings. All remaining are Debian base OS packages with `affected`/`fix_deferred` and no fixed version available at scan time.
- **setuptools CVE-2025-47273 (HIGH) resolved:** previous single-stage image reported python-pkg `setuptools@70.3.0` (no PkgPath, layer metadata; no matching file in final filesystem). After multi-stage refactor Trivy reports 0 python-pkg findings.

### Base image comparison (actual measurements)

| Candidate | HIGH | CRITICAL | Size (bytes) | Import/start smoke | Notes |
|---|---:|---:|---:|---|---|
| `python:3.12-slim` (trixie, selected) | 59 | 0 | 539637514 | `create_app()` OK (~5.8s container run) | Current stable Debian 13; lowest findings |
| `python:3.12-slim-bookworm` | 88 | 2 | 534414965 | `create_app()` OK (~5.8s container run) | Older Debian 12; worse vulns incl. 2 CRITICAL |

Selected: `python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14` (index digest; amd64 manifest `sha256:c0f2c86...`). Pinned in `infrastructure/docker/api.Dockerfile`. Update process: `docker buildx imagetools inspect python:3.12-slim`, update digest + comment, rebuild, run `make verify` + Trivy scan, update docs.

## Credential encryption / auth hardening

- Provider secrets encrypted at rest with Fernet (`enc:v1:` prefix), key derived from dedicated `CREDENTIALS_ENCRYPTION_KEY` (or `SECRET_KEY` in dev only).
- Production guard: startup fails if `SECRET_KEY` is default/short or `CREDENTIALS_ENCRYPTION_KEY` missing/short in production.
- Key rotation: `CREDENTIALS_ENCRYPTION_KEY_PREVIOUS` supported for decrypt fallback; `app.scripts.migrate_provider_secrets` re-encrypts stored secrets with current key.
- Plaintext migration: legacy non-prefixed values are readable and re-encrypted on upsert; migration script available for explicit rotation.
- Redaction: API never returns provider secrets; only `has_secret` boolean. No secrets logged.
- Regression tests: encrypt/decrypt round-trip, wrong-key rejection, rotation fallback, production-key validation.
- Invitation acceptance for existing users requires password verification (regression integration test).

## GitHub security / branch protection (verified/applied)

- Repo security features: secret scanning enabled, push protection enabled, Dependabot security updates enabled, private vulnerability reporting enabled.
- Not enabled (unavailable/unchanged): secret scanning non-provider patterns, secret scanning validity checks (remained disabled after API attempt).
- Ruleset `OSS baseline - default branch` (id 30038580, main) preserved and updated: requires PR (0 approving reviews, no code-owner review, no last-push approval, conversation resolution required) + required status checks (`backend`, `frontend`, `docs-sdk`, `scan`, `Analyze (actions)`, `Analyze (javascript-typescript)`, `Analyze (python)`). No independent reviewer approval required (solo maintainer).
- Tag ruleset `OSS baseline - release tags` preserved.
- Legacy branch protection endpoint: not used as source of truth.

## CI / PR

- PR: https://github.com/hendra/rag-workspace/pull/1 (`release/v0.1.0-rc.1-prep`, not merged)
- Latest CI checks: all green (CI backend/frontend/docs-sdk, Security scan, CodeQL Analyze actions/js/python).

## Security exceptions (justified, not blocking release gate execution)

| Exception | Severity | Why accepted temporarily | Mitigation | Review by |
|---|---:|---|---|---|
| Debian base-image OS HIGH CVEs (no fix/fix-deferred) in `rag-workspace-api` | HIGH | Upstream packages have no fixed release in current Debian trixie image; no CRITICAL; no python/app dep vulns; runtime is non-root/minimal packages | Rebuild regularly; track base image updates; monitor advisories; re-scan in CI | 2027-01-20 |

## Release decision

- **GO_WITH_EXCEPTIONS** for RC prep: all verification gates pass, no critical findings, no unresolved app/runtime dependency vulnerabilities, all actionable code/image findings remediated.
- Not an unconditional GO because 59 HIGH base-image OS findings remain unresolved upstream (documented exception above).
- No merge/publish without explicit owner authorization.
