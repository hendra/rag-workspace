---
title: Security
description: Security controls, limitations, and reporting.
---

## Controls

- Argon2id password hashing.
- Server-side HttpOnly sessions.
- CSRF protection on mutating cookie-auth routes.
- Workspace-scoped RBAC and workspace-bound API keys (hashed at rest).
- Provider secrets encrypted at rest (Fernet `enc:v1:`) with production key validation and rotation fallback.
- Provider base URL validation blocks localhost/private/metadata endpoints (SSRF baseline).
- Upload validation (extension/size) and untrusted-content handling.
- Audit logs for key actions.
- No real secrets committed; `.env.example` contains placeholders only.

## Known limitations (v0.1.0-rc.1)

- This is an **experimental prerelease**, not production-ready.
- Container scan (Trivy, updated DB): web image 0 HIGH/CRITICAL; API image 59 HIGH / 0 CRITICAL / 0 python-pkg. Remaining HIGHs are Debian base OS packages with no upstream fix/fix-deferred status at scan time. See `docs/security/container-exceptions.md` in the repository.
- Default verification uses deterministic mock AI providers; external-provider live tests require explicitly configured credentials.
- Threat model covers primary flows but should be expanded before production exposure.

## Production requirements

- Set strong unique `SECRET_KEY` and `CREDENTIALS_ENCRYPTION_KEY` (>= 32 chars).
- Run behind HTTPS with secure cookies.
- Review and accept/track documented security exceptions before any real deployment.

## Reporting

See `SECURITY.md` for the vulnerability reporting process.
