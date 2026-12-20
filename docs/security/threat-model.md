# Threat Model (v0.1.0-rc.1)

## Assets
- User accounts, sessions, API keys.
- Workspace documents and derived chunks/embeddings.
- Provider credentials and encrypted secrets.
- Chat history, feedback, and evaluation data.

## Trust boundaries
- Browser <-> API (cookie session + CSRF for mutating requests).
- API client/SDK <-> API (workspace-bound API key bearer auth).
- API <-> Postgres/Redis/Storage (internal trusted infra, credentials from env).
- API/Worker <-> external AI providers (configurable outbound HTTP).
- Uploaded files/parsing pipeline (untrusted input).

## Key risks and mitigations

| Risk | Mitigation | Evidence / notes |
|---|---|---|
| Cross-workspace data leakage | Workspace-scoped queries on every read/write; RBAC dependency checks | Integration tests: `test_workspace_isolation.py`, `test_auth.py` |
| Malicious uploads (parser abuse/path traversal) | Extension allowlist, size limit, SHA-256 dedupe, safe storage paths, bounded parsing | Upload validation in ingestion service; size limit config |
| Prompt injection via documents | Retrieved content treated as untrusted; citations validated against retrieved chunk IDs; no tool execution | RAG service validates citations before persistence |
| Credential theft | Argon2id passwords, hashed API keys, encrypted provider secrets, no secrets in repo | Unit/integration auth tests; `.env.example` placeholders only |
| SSRF via provider/base URL config | Scheme/host validation; blocks metadata/link-local/reserved/multicast/unspecified and non-loopback private IPs; localhost allowed for local providers | `_validate_provider_base_url` + unit tests |
| Brute force / abuse | Auth endpoint rate limiting; request body size limit; upload size limit | Middleware + unit tests |
| Job/resource exhaustion | Bounded uploads, queue-based ingestion, retries/backoff, cancellation endpoint | Ingestion task/service controls |
| XSS in rendered content | React default escaping; markdown rendering limited to supported content | Frontend uses React/markdown renderer; no raw HTML trust path |

## Residual limitations
- Prompt injection cannot be fully prevented; system must fail safe and cite only retrieved sources.
- Localhost is allowed for provider base URLs to support Ollama/local endpoints; operators must not expose unsafe internal services.
- Dependency scan has known no-fix upstream `orjson` advisories (PYSEC-2026-4403..4406) explicitly ignored in verify with evidence date; revisit when fixed.
- No container image vulnerability scanner is wired into local verify in this environment; CI/SBOM workflows exist.
- External-provider live tests require explicitly configured credentials and were not run.
