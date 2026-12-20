# Contributing to RAG Workspace

Thanks for your interest in contributing.

## Development setup

1. Install prerequisites: Python 3.12+, uv, Bun, Docker, Docker Compose.
2. Clone the repo and copy env:
   ```bash
   cp .env.example .env
   make setup
   make infra-up
   make migrate
   ```
3. Run services:
   - `make api-dev`
   - `make worker-dev`
   - `make web-dev`

## Quality checks

Before opening a PR, run:

```bash
make lint
make typecheck
make test
make build
```

For changes affecting ingestion/retrieval/auth, also run integration/e2e checks where possible.

## Pull requests

- Keep PRs focused and small.
- Add/update tests for behavior changes.
- Update docs for user-visible or operational changes.
- Do not include secrets, private data, or unrelated refactors.
- Use clear commit messages (Conventional Commits preferred).

## Reporting issues

Use GitHub issue templates. Include reproduction steps, logs (redacted), and environment details.

## Security

Do not report security vulnerabilities in public issues. See [SECURITY.md](SECURITY.md).
