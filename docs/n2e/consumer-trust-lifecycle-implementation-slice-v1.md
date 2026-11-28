# N2-E Consumer Trust Lifecycle — implementation slice

Date: 2026-11-28

## Scope

This Draft branch implements a synthetic-verifiable Consumer trust boundary and startup composition hook. It does not provision production trust material or prove production deployment integration.

## Implemented on this branch

### Consumer trust snapshot and model validation

- Canonical JSON encoding, duplicate JSON-key rejection and domain-separated Ed25519 Snapshot signature verification.
- Registry, authority, audience, issuance/expiry, maximum age and clock-skew validation.
- Exact type/range validation for directly constructed Snapshot fields, record timestamps, key bytes, identifiers and policy durations.
- Duplicate key ID, Ed25519 algorithm, ACTIVE/INACTIVE/REVOKED state and validity-window checks.
- Validated record mappings are exposed read-only.
- Revision persistence uses one injected atomic `accept_revision(registry_id, audience, revision)` CAS call. Replay, rollback or stale concurrent updates fail closed.

### Application and Manifest wiring

- `ConsumerTrustContext` requires an injected Snapshot source, independent Trust Root, policy and revision-state adapter.
- Context reads one typed Snapshot, authenticates it and exposes the verified Snapshot/records to its caller.
- `consumer/app.py:create_app(..., trust_context=...)` accepts that context at startup and reports `VERIFIED` or `UNAVAILABLE` in health.
- Missing/invalid Consumer trust context keeps the Market Capture diagnostic/ingest capability disabled.
- `verify_writer_manifest(..., trust_context=...)` can use the context to authenticate the Snapshot and gets the matching revision-state adapter before accepting a Writer Manifest.
- Existing direct synthetic dependency injection remains for focused verifier tests; no production default/static-pin fallback was introduced.
- Existing poller still requires `VerifiedDatabaseIdentity` and performs physical SQLite main-file HANDLE comparison at initial open and each reopened batch connection.

## Test coverage added/retained

- Consumer Snapshot signature/domain prefix, registry/authority/audience, freshness, key validity and duplicate JSON.
- Direct dataclass type failures and invalid policy durations/identifiers.
- Snapshot source read, typed result, missing trust root/revision-state and read failure.
- Consumer app startup without trust context reports UNAVAILABLE and disables Market Capture ingest diagnostics.
- Consumer app startup with synthetic signed context reports VERIFIED.
- Manifest positive/tampering/wrong key/revoked key/rotation and no identity on trust failure.
- Revision replay and CAS rejection.
- Same/different physical SQLite file, missing identity and read-only WAL regression tests.

## Deployment gates not completed

1. The production startup/hosting composition has not been identified and wired to a real authenticated `ConsumerTrustSnapshotSource`; the repository app factory hook is present, but no production caller supplies it.
2. No production Trust Root identifier/public key, registry, authority, audience, key issuance/rotation/revocation process or protected distribution mechanism has been provisioned.
3. No durable protected revision-state adapter exists. Only the synthetic in-memory adapter is tested. The production adapter must provide atomic compare-and-set, crash durability, access control, backup/restore rollback protection and audit evidence.
4. No production signing private key was accessed or validated for HSM/TPM/OS-keystore custody. No key export, production signature or signing operation was performed.
5. Physical SQLite identity code and synthetic Windows tests are present, but no live Writer process and Consumer process were opened against the authorized production DB. No production DB/WAL/SHM was accessed.
6. The poller receives a verified identity and then checks its actual SQLite HANDLE. This verifies the consumer-side opened file against the signed Writer identity; it does not alone prove an independently observed live Writer handle in the production runtime.

These are owner/deployment acceptance gates. Do not fill in production values with test keys, environment guesses, ordinary mutable config files or local databases.

## Windows owner-run validation

Run in a separate PR verification worktree on the exact latest PR Head:

```powershell
$ErrorActionPreference = 'Stop'
$env:PYTHONPATH = '04_Core/src'

git rev-parse HEAD
git status --short --branch

python -m py_compile `
  04_Core/src/ai_kiwoom_gateway/consumer/trust_snapshot.py `
  04_Core/src/ai_kiwoom_gateway/consumer/app.py `
  04_Core/src/ai_kiwoom_gateway/capture/manifest_signing.py `
  08_Tests/unit/consumer/n2e_manifest_test_support.py `
  08_Tests/unit/consumer/test_consumer_trust_snapshot.py `
  08_Tests/unit/consumer/test_consumer_app_trust_startup.py `
  08_Tests/unit/consumer/test_manifest_signing.py `
  08_Tests/unit/consumer/test_writer_consumer_database_identity.py

python -m pytest -q `
  08_Tests/unit/consumer/test_consumer_trust_snapshot.py `
  08_Tests/unit/consumer/test_consumer_app_trust_startup.py `
  08_Tests/unit/consumer/test_manifest_signing.py `
  08_Tests/unit/consumer/test_writer_consumer_database_identity.py

git fetch origin codex/n2e-provider-installer-writer-integration-20261128
git diff --check origin/codex/n2e-provider-installer-writer-integration-20261128...HEAD
```

The Manifest/physical identity tests use Windows SQLite handle identity. The test output must be recorded against the exact PR Head SHA. Do not infer success from an unconditional `Write-Host`; check pytest exit code and final pass/fail count.

## Safety boundaries

- PR #133 and `main` are not modified.
- No GitHub Actions run.
- No production private keys, credentials, Gateway/Consumer process, operational database/WAL/SHM, `runtime_data`, REST, live capture, Collector/Scheduler, account or order operation.
- Overall N2-E acceptance remains **NOT PROVEN**.
