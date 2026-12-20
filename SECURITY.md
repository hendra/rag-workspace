# Security Policy

## Supported versions

This project is in pre-release (`v0.1.0-rc.x`). Security fixes will be applied to the latest development branch and release candidate.

## Reporting a vulnerability

Please report vulnerabilities privately to the maintainers. Do not open a public GitHub issue for suspected vulnerabilities.

Include:
- affected component and version/commit
- reproduction steps or proof of concept
- impact assessment
- any suggested mitigation

We will acknowledge reports as soon as practical and work on a fix and coordinated disclosure.

## Security design notes

- Workspace-scoped authorization is enforced on data access paths.
- Passwords are hashed with Argon2id.
- Provider credentials are encrypted at rest.
- Uploaded files are validated and processed with limits.
- Retrieved document content is treated as untrusted input to the LLM.
- SSRF protections apply to configurable provider endpoints.

See `docs/security/threat-model.md` for details and known limitations.
