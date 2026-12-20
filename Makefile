.SHELL := /usr/bin/bash
.DEFAULT_GOAL := help

COMPOSE ?= docker compose
API := cd apps/api && uv run
WEB := cd apps/web && bun

help: ## Show commands
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS=":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

setup: ## Install local dependencies
	cd apps/api && uv sync --extra dev
	cd apps/web && bun install
	cd packages/sdk-python && uv sync --extra dev

dev: ## Run API + web locally (infra must be running)
	@echo "Start infra: make infra-up"
	@echo "Then run: make api-dev (terminal 1) and make web-dev (terminal 2)"

infra-up: ## Start postgres/redis (and optional profiles via COMPOSE_PROFILES)
	$(COMPOSE) up -d postgres redis

infra-down: ## Stop infra
	$(COMPOSE) down

api-dev: ## Run API dev server
	cd apps/api && uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

worker-dev: ## Run Celery worker
	cd apps/api && uv run celery -A app.workers.celery_app:celery_app worker --loglevel=INFO

web-dev: ## Run web dev server
	cd apps/web && bun run dev --host 0.0.0.0

lint: ## Lint backend and frontend
	cd apps/api && uv run ruff check .
	cd apps/api && uv run ruff format --check .
	cd apps/web && bun run lint

format: ## Format code
	cd apps/api && uv run ruff format .
	cd apps/api && uv run ruff check --fix .

typecheck: ## Type check
	cd apps/api && uv run mypy app
	cd apps/web && bun run typecheck

test: ## Run backend + frontend unit tests
	cd apps/api && uv run pytest -q -m "not integration"
	cd apps/web && bun run test

test-integration: ## Run backend integration tests (requires postgres+redis)
	cd apps/api && uv run pytest -q -m integration

e2e: ## Run Playwright e2e tests (requires running stack)
	cd apps/web && bun run test:e2e

build: ## Build frontend and docs
	cd apps/web && bun run build
	cd apps/docs && bun run build

migrate: ## Run DB migrations
	cd apps/api && uv run alembic upgrade head

seed: ## Seed demo data
	cd apps/api && uv run python -m app.scripts.seed_demo

benchmark: ## Run benchmarks
	cd apps/api && uv run python -m app.scripts.benchmark

security: ## Run local security checks (known no-fix orjson PYSEC advisories documented/ignored)
	cd apps/api && uv run ruff check .
	cd apps/api && uv run pip-audit --skip-editable --ignore-vuln PYSEC-2026-4403 --ignore-vuln PYSEC-2026-4404 --ignore-vuln PYSEC-2026-4405 --ignore-vuln PYSEC-2026-4406
	cd apps/web && bun audit

verify: ## Run all release verification gates
	bash scripts/verify.sh

clean: ## Remove caches/build artifacts
	find . -type d -name '__pycache__' -prune -exec rm -rf {} +
	rm -rf apps/web/dist apps/docs/dist .pytest_cache .mypy_cache .ruff_cache
