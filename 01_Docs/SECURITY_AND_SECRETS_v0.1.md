# Security and Secrets v0.1

- Never commit App Key, App Secret, access token, account number, password, certificate or private account data.
- Keep secrets in local OS credential storage or environment-specific secret storage.
- Bind OpenAPI+ local bridge to localhost by default.
- Remote access requires an explicit secure transport such as Tailscale or TLS with authentication.
- Raw account/order data must not be exported to GitHub.
- Logs and validation artifacts must be sanitized before upload.
- Execution/order functions remain disabled until separately authorized and validated.
