# Validation

Field verification, latency, data-quality and prospective feature validation artifacts.


## ka90005 production read-only unit validation

Use `tools/capture_ka90005_production_readonly.py` only for non-demo unit verification.

Safety constraints:

- production base URL is fixed to `https://api.kiwoom.com`
- only ka90005 is permitted
- endpoint must be marked read-only and SPEC_VERIFIED
- execution remains permanently disabled
- explicit `--ack-read-only-production` flag is required
- credential source defaults to `EnvironmentSecretProvider` (`KIWOOM_APP_KEY` / `KIWOOM_APP_SECRET`)
- `WindowsCredentialManagerSecretProvider` is available only with explicit `--secret-provider windows-credential-manager` selection; there is no fallback between providers
- provider construction does not read credential values; actual key/secret reads occur when the OAuth token issuer requests them after the explicit Production acknowledgment
- credentials/tokens are never printed or persisted in request context
