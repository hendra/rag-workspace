# AGENTS.md

## Project
RAG Workspace is a self-hosted document intelligence platform (FastAPI + React/TS + Postgres/pgvector + Redis/Celery).

## Working rules
- Read `docs/implementation-plan.md` and `docs/progress.md` before making changes.
- Keep changes small, verifiable, and consistent with existing structure.
- Do not fabricate test results, benchmarks, or security claims.
- Never commit secrets. Use `.env.example` for placeholders.
- Prefer deterministic mock providers for local/CI verification.

## Commands
- Setup: `make setup`
- Infra: `make infra-up`
- API dev: `make api-dev`
- Worker: `make worker-dev`
- Web dev: `make web-dev`
- Lint: `make lint`
- Typecheck: `make typecheck`
- Test: `make test`
- Build: `make build`

## Verification expectations
- Run targeted tests/lint/typecheck for touched areas.
- For milestone completion, run relevant integration/e2e/docker checks and record results in `docs/progress.md`.
- Add regression tests for bug fixes.

## Security
- Enforce workspace authorization on every data path.
- Treat uploaded documents and retrieved content as untrusted.
- Do not log secrets or raw private document contents.
