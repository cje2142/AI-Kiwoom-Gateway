# N2-E Consumer Trust Lifecycle — implementation slice

## Scope

This isolated branch implements the first code-only Consumer trust-snapshot slice from the existing contract. It does not select or provision any production trust root, registry, persistence backend, deployment identity or monotonic-state implementation.

## Added

- `consumer/trust_snapshot.py`
  - Typed Consumer-owned trust record and signed-snapshot models.
  - Canonical JSON payload generation and duplicate JSON-key rejection.
  - Ed25519 snapshot signature verification against an injected independent trust-root interface.
  - Strict registry/authority/audience binding.
  - UTC issuance/expiry and maximum-age checks.
  - Duplicate key ID, malformed record, key size and algorithm validation.
  - Injected monotonic revision state interface; rollback/replay is rejected.
  - Exact Manifest key lookup requiring ACTIVE Ed25519 key and current validity interval.
- `test_consumer_trust_snapshot.py`
  - Synthetic ephemeral Ed25519 trust root and Writer Manifest key.
  - Positive snapshot/key-resolution test.
  - Invalid signature, audience, authority, registry, expiration, future issuance and invalid revision tests.
  - Revision replay/rollback test.
  - Inactive/revoked/expired Manifest key tests.
  - Duplicate JSON-key parser test.

## Deliberately not wired yet

The existing `verify_writer_manifest()` call surface is still the active Consumer integration path on this branch. This slice adds the snapshot contract and verifier as a separately testable module, but does **not** route the Manifest verification/minting path through it yet. Before wiring, all production and test call sites must be inventoried and migrated atomically so no production static-pin fallback remains.

The `ConsumerTrustRoot`, `ConsumerTrustRevisionState`, and `ConsumerTrustSnapshotSource` are protocols only. A real deployment adapter and durable protected anti-rollback store remain owner decisions. The synthetic in-memory test adapter is not a production backend.

## Preserved safety boundaries

- No change to Writer-side trust registry or PR #133.
- No change to SQLite `VerifiedDatabaseIdentity` token or physical open-handle identity check.
- No production keys, credentials, process, database/WAL/SHM, `runtime_data`, live capture, REST, orders, or Actions accessed.
- Overall N2-E remains NOT PROVEN.
