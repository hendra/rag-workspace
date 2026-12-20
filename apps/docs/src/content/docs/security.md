---
title: Security
description: Security controls and limitations.
---

## Controls

- Argon2id password hashing.
- Server-side HttpOnly sessions.
- CSRF protection on mutating cookie-auth routes.
- Workspace-scoped RBAC and workspace-bound API keys (hashed at rest).
- Provider base URL validation blocks localhost/private/metadata endpoints (SSRF baseline).
- Upload validation (extension/size) and untrusted-content handling.
- Audit logs for key actions.
- No real secrets committed; `.env.example` contains placeholders only.

## Known limitations (v0.1.0-rc.1)

- Python dependency audit reports no-fix `orjson` advisories (PYSEC-2026-4403..4406) at the time of verification; tracked and explicitly ignored only for those IDs in the verify gate.
- Threat model covers primary flows but should be expanded before production exposure.
- External-provider live tests require explicitly configured credentials and were not run in default verification.
