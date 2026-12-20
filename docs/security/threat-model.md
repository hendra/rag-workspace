# Threat Model (Initial)

## Assets
- User accounts, sessions, API keys.
- Workspace documents and derived chunks/embeddings.
- Provider credentials and encrypted secrets.
- Chat history and evaluation data.

## Trust boundaries
- Browser <-> API (authenticated).
- API <-> Postgres/Redis/Storage (internal).
- API/Worker <-> external AI providers (configurable, outbound).
- Uploaded files/parsing pipeline (untrusted input).

## Key risks and mitigations

| Risk | Mitigation |
|---|---|
| Cross-workspace data leakage | Workspace-scoped queries on every read/write; integration tests for isolation |
| Malicious uploads (parser abuse/path traversal) | Strict type/size checks, safe filenames, bounded parsing, isolated storage paths |
| Prompt injection via documents | Treat retrieved content as untrusted, structured prompts, citation ID validation, no tool execution |
| Credential theft | Argon2id passwords, hashed API keys, encrypted provider secrets, redacted logs |
| SSRF via provider/base URL config | Allowlist/scheme/host validation; block private/link-local ranges by default; explicit local-endpoint opt-in |
| Job abuse/resource exhaustion | Size/time limits, queue concurrency limits, retries with backoff, cancellation |
| XSS in chat/docs rendering | Markdown sanitization/escaped rendering, CSP headers (planned) |

## Known limitations
- Prompt injection cannot be fully prevented; system must fail safe and cite only retrieved sources.
- Local endpoint allowances (e.g., Ollama) require careful SSRF policy configuration.
- Scanner availability does not equal security certification.
