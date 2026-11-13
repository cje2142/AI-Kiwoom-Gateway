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


## Windows Credential Manager provider

The REST market-snapshot capture runner supports an explicit current-user Windows
Generic Credential provider. Its default targets are:

- `AI-Kiwoom-Gateway/KIWOOM_APP_KEY`
- `AI-Kiwoom-Gateway/KIWOOM_APP_SECRET`

Store each value as UTF-16LE text in a Windows Generic Credential. Select the
provider explicitly with `--credential-provider windows-credential-manager`.
The default remains the existing environment provider; there is no automatic
fallback between providers. Credential presence is checked before the runner
creates its run directory or opens SQLite. Secret values are never printed or
written to manifests. The provider does not create, modify, or provision
credentials; provisioning remains an operator-controlled local action.
