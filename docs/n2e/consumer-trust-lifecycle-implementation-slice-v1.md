# N2-E Consumer Trust Lifecycle — implementation slice

## Scope

This isolated branch implements the first Consumer trust-snapshot integration slice against the existing N2-E design. It does not select or provision a production trust root, registry, persistence backend, deployment identity or monotonic-state implementation.

## Integrated code path

- `consumer/trust_snapshot.py`
  - Typed Consumer-owned trust record and signed-snapshot models.
  - Canonical JSON payload generation and duplicate JSON-key rejection.
  - Ed25519 snapshot signature verification against an injected independent trust-root interface.
  - Fixed domain separator: `ai-kiwoom-gateway-consumer-trust-snapshot-v1:`.
  - Registry/authority/audience binding; UTC issuance/expiry and maximum-age checks.
  - Duplicate key ID, key size, algorithm, status and validity-window validation.
  - Atomic revision-state contract: one compare-and-set operation; no separate high-water read.
  - Exact Manifest key lookup requiring ACTIVE Ed25519 key and current validity interval.
- `capture/manifest_signing.py`
  - The sole `verify_writer_manifest()` path now requires a Consumer-signed trust snapshot, independent root, policy and revision-state adapter.
  - No static pinned-key fallback remains in this verification path.
  - Snapshot and signing-key checks precede Manifest signature verification.
  - Manifest signature and safety payload validation precede revision commit.
  - Failed revision CAS prevents `VerifiedDatabaseIdentity` from being returned or minted.
- Tests migrated to signed Consumer snapshots; positive, tampering, wrong/revoked key, key rotation, revision replay and physical DB identity cases retained.

## Call-path inventory boundary

Repository source scan covered operational Core and Validation Python paths plus the Consumer unit-test call sites. The direct verification callers are the test fixture helper and the Consumer Manifest/physical identity tests. The scan found one `_verified_database_identity()` minting site, inside `verify_writer_manifest()`. This is a scoped repository inventory, not proof about external or untracked deployment packages.

`ConsumerTrustSnapshotSource` remains a deployment composition interface and is not yet wired into Consumer application startup. The verifier currently accepts an already-read typed snapshot. No production trust root or persistent revision backend is implemented.

## Windows owner-run verification

Run from a clean PowerShell session at the repository root, on the PR head checkout:

```powershell
$ErrorActionPreference = 'Stop'
$env:PYTHONPATH = '04_Core/src'

# Confirm the exact branch and commit before testing.
git status --short --branch
git rev-parse HEAD

# Compile the Consumer trust, Manifest verification and related test modules.
python -m py_compile `
  04_Core/src/ai_kiwoom_gateway/consumer/trust_snapshot.py `
  04_Core/src/ai_kiwoom_gateway/capture/manifest_signing.py `
  08_Tests/unit/consumer/n2e_manifest_test_support.py `
  08_Tests/unit/consumer/test_consumer_trust_snapshot.py `
  08_Tests/unit/consumer/test_manifest_signing.py `
  08_Tests/unit/consumer/test_writer_consumer_database_identity.py

# Run the focused N2-E Consumer trust and physical identity tests.
python -m pytest -q `
  08_Tests/unit/consumer/test_consumer_trust_snapshot.py `
  08_Tests/unit/consumer/test_manifest_signing.py `
  08_Tests/unit/consumer/test_writer_consumer_database_identity.py

# Check whitespace against the PR base, not origin/main.
git diff --check codex/n2e-provider-installer-writer-integration-20261128...HEAD
```

Expected environment: Python with project dependencies including APSW and cryptography installed. `test_manifest_signing.py` is Windows-handle-specific; run on Windows. Record the exact HEAD SHA and complete command output. Do not treat this PR as validated until these commands pass on the submitted HEAD.

## Preserved safety boundaries

- No change to Writer-side trust registry or PR #133.
- No change to SQLite physical open-handle identity recheck in the poller.
- No production keys, credentials, Gateway/Consumer process, operational database/WAL/SHM, `runtime_data`, live capture, REST, orders, or Actions accessed.
- Overall N2-E remains **NOT PROVEN**.
