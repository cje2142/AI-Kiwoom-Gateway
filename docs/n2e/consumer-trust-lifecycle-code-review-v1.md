# N2-E Consumer Trust Lifecycle — implementation review

Date: 2026-11-28

## Branch

`codex/n2e-consumer-trust-lifecycle-implementation-20261128`

## Verified repository paths

- `consumer/trust_snapshot.py`: typed Consumer Snapshot/records, strict policy/model checks, domain-separated Ed25519 authentication, source/context protocols and atomic revision-state contract.
- `consumer/app.py`: injected ConsumerTrustContext startup hook; status is VERIFIED only after Snapshot authentication; otherwise UNAVAILABLE. Market Capture diagnostics remain DISABLED without verified trust.
- `capture/manifest_signing.py`: `verify_writer_manifest()` accepts the Consumer context, gets its verified Snapshot/records and revision backend, then verifies the Manifest and signed payload before CAS and identity mint.
- `storage/sqlite_identity.py`: `VerifiedDatabaseIdentity` remains protected by private token.
- `consumer/market_rest_bridge.py`: poller requires VerifiedDatabaseIdentity and compares actual opened SQLite main-file HANDLE at schema validation and each batch connection reopen.
- Consumer test support and test modules provide synthetic roots, Writer keys and in-memory CAS state only.

## Acceptance flow now represented in code

1. Hosting/composition code injects a ConsumerTrustContext into app startup.
2. Context reads one typed signed Snapshot from its injected source and authenticates it with the independently injected trust root and policy.
3. Manifest verifier resolves the exact ACTIVE Writer key from that verified Snapshot.
4. Manifest signature and signed payload safety/DB identity fields are checked.
5. One atomic revision CAS is required.
6. Only then is VerifiedDatabaseIdentity created/returned.
7. Poller verifies the real Consumer SQLite opened HANDLE against this signed Writer identity at initial open and on every reopened batch connection.

## Remaining production gaps

### P1 — Production startup caller not yet wired

The FastAPI factory has an explicit injection point and synthetic startup tests. The production hosting/CLI composition that invokes `create_app()` has not been identified and updated to supply the real ConsumerTrustContext. The app factory hook and synthetic tests exist, but the deployment caller remains NOT wired.

### P2 — Trust Root / lifecycle authority absent

No production root ID/key, approved authority/audience/registry values, snapshot distribution source, rotation/revocation operations or independent root-custody evidence is selected. Only ephemeral synthetic keys are used in tests.

### P3 — Durable protected anti-rollback store absent

The interface demands one atomic CAS operation. There is no protected persistent backend, crash-consistency demonstration, backup/restore rollback control or audit evidence.

### P4 — Production signing-key custody NOT PROVEN

No production private key, HSM/TPM/OS keystore, signing host, ACL, non-exportability, recovery, rotation or audit configuration was accessed. Cannot state production signing-key protection is proven.

### P5 — Live Writer–Consumer database identity NOT PROVEN

Existing Windows SQLite HANDLE identity checks remain and synthetic tests exercise same-file/mismatch and reopened connections. No simultaneous authorized live Writer/Consumer handles or operational DB/WAL/SHM were inspected. No production physical identity is claimed.

## Windows validation

The current PR Head still requires fresh owner-run validation after these follow-up commits. Required: py_compile on changed Core/test files, focused four-module pytest, and PR-base git diff --check. Prior PR #134 result `26 passed` applies only to earlier Head `0ddea5c3de5209641aa4e8850f34dd82f4bd5815`; it must not be carried forward to this changed Head.

## Disposition

**Continue Draft. No merge, no production enablement, no N2-E acceptance.**

PR #133 and `main` remain untouched. No Actions or production key/credential/process/DB/live capture/order access.
