#!/usr/bin/env bash
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

log() { printf '\n==> %s\n' "$*"; }
FAILURES=()
run_gate() {
  local name="$1"; shift
  log "$name"
  if "$@"; then
    echo "[PASS] $name"
  else
    echo "[FAIL] $name"
    FAILURES+=("$name")
  fi
}

gate_backend() {
  cd "$ROOT/apps/api"
  uv run ruff check . &&
  uv run ruff format --check . &&
  uv run mypy app &&
  uv run pytest -q -m "not integration"
}

gate_frontend() {
  cd "$ROOT/apps/web"
  [ -d node_modules ] || bun install
  bun run lint &&
  bun run typecheck &&
  bun run test &&
  bun run build
}

gate_docs() {
  cd "$ROOT/apps/docs"
  [ -d node_modules ] || bun install
  bun run build
}

gate_sdk() {
  cd "$ROOT/packages/sdk-python"
  uv run python -m compileall src/rag_workspace_sdk >/dev/null &&
  uv build >/tmp/sdk-build.log && tail -n 2 /tmp/sdk-build.log
}

gate_infra_migrations_integration() {
  cd "$ROOT"
  docker compose up -d postgres redis
  for i in $(seq 1 45); do
    pg=$(docker inspect --format='{{.State.Health.Status}}' rag-workspace-postgres-1 2>/dev/null || true)
    rd=$(docker inspect --format='{{.State.Health.Status}}' rag-workspace-redis-1 2>/dev/null || true)
    if [ "$pg" = "healthy" ] && [ "$rd" = "healthy" ]; then break; fi
    sleep 2
    if [ "$i" -eq 45 ]; then echo "infra not healthy"; docker compose ps; return 1; fi
  done
  docker compose ps
  docker compose exec -T --interactive=false postgres \
    psql -X -w -U rag -d rag_workspace \
    -c "CREATE DATABASE rag_workspace_test;" </dev/null >/dev/null 2>&1 || true
  cd "$ROOT/apps/api"
  DATABASE_URL=postgresql+psycopg://rag:rag@localhost:5432/rag_workspace_test uv run alembic upgrade head &&
  DATABASE_URL=postgresql+psycopg://rag:rag@localhost:5432/rag_workspace_test uv run pytest -q -m integration
}

gate_security() {
  cd "$ROOT/apps/api" && uv run ruff check .
  local a1=$?
  # Known no-fix upstream advisories (orjson 3.13.0, checked 2026-12-20). Do not mask other findings.
  uv run pip-audit --skip-editable     --ignore-vuln PYSEC-2026-4403     --ignore-vuln PYSEC-2026-4404     --ignore-vuln PYSEC-2026-4405     --ignore-vuln PYSEC-2026-4406
  local a2=$?
  cd "$ROOT/apps/web" && bun audit
  local b=$?
  if [ $a1 -ne 0 ] || [ $a2 -ne 0 ] || [ $b -ne 0 ]; then return 1; fi
  return 0
}

gate_benchmarks() {
  cd "$ROOT/apps/api" && uv run python -m app.scripts.benchmark
}

gate_docker_clean_startup() {
  cd "$ROOT"
  # Fresh bring-up for this project stack only (removes project volumes).
  docker compose down -v --remove-orphans
  docker compose up -d --build
  for i in $(seq 1 90); do
    if curl --max-time 5 -fsS http://localhost:8000/healthz >/tmp/healthz.json 2>/dev/null; then break; fi
    sleep 2
    if [ "$i" -eq 90 ]; then echo "api did not become healthy"; docker compose ps; docker compose logs --tail=100 api; return 1; fi
  done
  curl --max-time 10 -fsS http://localhost:8000/healthz &&
  docker compose exec -T --interactive=false api uv run alembic upgrade head </dev/null &&
  curl --max-time 10 -fsS http://localhost:8000/readyz &&
  curl --max-time 10 -fsS http://localhost:5173/ >/dev/null && echo "web ok"
}

gate_e2e() {
  cd "$ROOT/apps/web"
  if ! ls "$HOME"/.cache/ms-playwright/chromium-* >/dev/null 2>&1; then
    bunx playwright install chromium
  fi
  E2E_BASE_URL=http://localhost:5173 bun run test:e2e
}

run_gate "Backend lint/typecheck/unit" gate_backend
run_gate "Frontend lint/typecheck/test/build" gate_frontend
run_gate "Docs build" gate_docs
run_gate "SDK build" gate_sdk
run_gate "Migrations + integration tests (real Postgres/Redis)" gate_infra_migrations_integration
run_gate "Security checks" gate_security
run_gate "Benchmarks" gate_benchmarks
run_gate "Docker clean startup" gate_docker_clean_startup
run_gate "Playwright E2E" gate_e2e

log "SUMMARY"
if [ ${#FAILURES[@]} -eq 0 ]; then
  echo "VERIFY PASSED"
  exit 0
else
  echo "VERIFY FAILED:"
  for f in "${FAILURES[@]}"; do echo " - $f"; done
  exit 1
fi
