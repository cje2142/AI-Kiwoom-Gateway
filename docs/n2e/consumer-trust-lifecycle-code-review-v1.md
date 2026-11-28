# N2-E Consumer Trust Lifecycle — implementation review

Date: 2026-11-28

## Branch and reviewed scope

Branch: `codex/n2e-consumer-trust-lifecycle-implementation-20261128`

The branch integrates Consumer trust-snapshot verification into the single Writer Manifest verification/minting path. It migrates the in-repository synthetic fixture and Consumer tests to use Consumer-signed trust snapshots.

## Call-path inventory

- `04_Core/src/ai_kiwoom_gateway/capture/manifest_signing.py`: sole implementation of `verify_writer_manifest()`; sole repository minting site for `_verified_database_identity()`.
- `04_Core/src/ai_kiwoom_gateway/storage/sqlite_identity.py`: identity minting is guarded by a module-private token.
- `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py`: poller requires `VerifiedDatabaseIdentity`; checks the actual SQLite main-file HANDLE during schema validation and each batch connection reopen.
- `08_Tests/unit/consumer/n2e_manifest_test_support.py`: synthetic Manifest fixture and sole test helper caller.
- `08_Tests/unit/consumer/test_manifest_signing.py`: signed Manifest acceptance, tampering, wrong/revoked key, key rotation and duplicate JSON keys.
- `08_Tests/unit/consumer/test_writer_consumer_database_identity.py`: no token on revoked key, same/different physical DB, missing identity and WAL read-only.
- `08_Tests/unit/consumer/test_consumer_trust_snapshot.py`: Consumer snapshot signature, audience/authority/registry, freshness, key status/validity, duplicate JSON and anti-rollback.
- `09_Validation/tools/capture_market_snapshot_production_readonly.py`: Writer capture CLI; not a Consumer Manifest verification caller and not modified.

This is a scoped repository source inventory over Core/Validation Python paths and known Consumer test paths. It does not prove that external deployment packages or untracked code have no callers.

## Integrated acceptance order

1. Authenticate the Consumer trust snapshot with an independent injected Ed25519 root and fixed domain prefix.
2. Enforce registry, authority, audience, time, schema and key-record constraints.
3. Resolve the exact Manifest key ID; require ACTIVE Ed25519 and current validity.
4. Verify canonical Writer Manifest signature and signed safety payload.
5. Atomically commit the authenticated snapshot revision via one compare-and-set call.
6. Only after successful revision acceptance, mint and return `VerifiedDatabaseIdentity`.
7. Consumer poller independently compares the actual opened SQLite main-file HANDLE and repeats the comparison on every reopened batch connection.

Snapshot authentication is pure and does not update revision state. A failed CAS rejects verification before identity minting/return.

## Domain-separation contract

Snapshot signatures are Ed25519 over:

`b"ai-kiwoom-gateway-consumer-trust-snapshot-v1:" + snapshot.canonical_bytes()`

The signature envelope is excluded from `canonical_bytes()`. The fixed prefix prevents accidental cross-protocol reuse of the same Ed25519 key/signature message domain.

## Remaining findings / limitations

### L1 — Deployment composition not connected

`ConsumerTrustSnapshotSource` is a protocol only. The current verifier receives an already-read typed snapshot. Consumer application startup has no selected production source/root/policy/revision adapter. Deployment integration is NOT IMPLEMENTED.

### L2 — Durable anti-rollback state absent

The interface now requires one atomic `accept_revision(registry_id, audience, revision)` operation. The in-memory test adapter is synthetic only. No durable, protected deployment backend is selected or proven.

### L3 — Strict model boundary

The parser validates field shape and key decoding; verifier validates security-critical schema, snapshot IDs, timestamps, signature metadata, record IDs, algorithm, length, status and validity. Additional defensive scalar-type checks for directly constructed dataclass instances remain a code-review item before non-test external callers are enabled.

### L4 — Physical DB check remains downstream

The existing architecture mints a cryptographically verified Writer identity token in `verify_writer_manifest()`, then the poller compares it with its actual opened SQLite handle. The poller check remains mandatory and independently fails closed; no production physical Writer–Consumer identity evidence is claimed by this PR.

## Windows validation commands

See `consumer-trust-lifecycle-implementation-slice-v1.md` for exact PowerShell commands:
- `py_compile` on the six changed Python source/test files;
- focused pytest on the three Consumer test modules;
- PR-base `git diff --check`.

These commands have **NOT RUN** on this branch in the GitHub connector session. GitHub Actions were not run.

## Safety and disposition

- PR #133 and its branch are not modified.
- No main changes, review approvals, merges, Actions, production keys/credentials, runtime processes, operational DB/WAL/SHM, live capture, REST or orders.
- No production adapters or secret values are introduced.
- **Draft PR only. N2-E acceptance and production readiness remain NOT PROVEN.**
