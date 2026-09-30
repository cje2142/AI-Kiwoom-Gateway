# Security and Secrets v0.1

- Never commit App Key, App Secret, access token, account number, password, certificate or private account data.
- Keep secrets in local OS credential storage or environment-specific secret storage.
- Bind OpenAPI+ local bridge to localhost by default.
- Remote access requires an explicit secure transport such as Tailscale or TLS with authentication.
- Raw account/order data must not be exported to GitHub.
- Logs and validation artifacts must be sanitized before upload.
- Execution/order functions remain disabled until separately authorized and validated.


## Ops audit

The operational security audit is:

`10_Ops/scripts/audit_security.ps1`

It must not print matched secret values. Findings contain only file path, scope
and rule identifiers. Process/User/Machine credential checks expose presence
booleans only.

Runtime Raw/log evidence remains Git-ignored. Synthetic credential literals used
by `08_Tests/` are classified separately from operational leak findings.

2026-09-30 Batch C audit result: PASS with zero operational tracked findings,
zero runtime findings, zero credential-environment presence and zero tracked
sensitive key/certificate files.
