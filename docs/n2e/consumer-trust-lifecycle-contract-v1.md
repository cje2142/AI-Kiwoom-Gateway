# Consumer Manifest Trust Lifecycle Contract v1

## Authority separation
Consumer independently obtains public trust records from its own authenticated source. Writer's startup challenge or local registry must never grant Consumer acceptance.

## Verification sequence
1. Parse an exact Manifest signature envelope; reject unknown/missing envelope fields.
2. Read key_id and algorithm from the envelope.
3. Load an authenticated, fresh, non-rollbacked Consumer trust snapshot.
4. Resolve exactly one matching key record.
5. Check Ed25519, 32-byte public key, ACTIVE status, validity window, revocation, provenance, and snapshot freshness.
6. Verify canonical Manifest payload signature.
7. Validate Manifest safety fields and Writer database identity fields.
8. Only then mint `VerifiedDatabaseIdentity`.
9. On any failure, reject without creating the verified identity.

## Lifecycle
- Provision a successor key and confirm its fingerprint independently before use.
- Define a bounded overlap period with UTC start/end and explicit old/new key acceptance.
- Revocation takes precedence over overlap.
- Expiration is evaluated against a trusted UTC clock; clock uncertainty must fail closed or use a separately approved bounded tolerance.
- Registry snapshot revisions must be monotonic; stale and rolled-back snapshots are rejected.
- Trust refresh failure behavior and maximum stale duration must be configured by the deployment security owner.

## Required synthetic tests
Valid key; unknown key; wrong key; unsupported algorithm; bad key length; inactive; not-yet-valid; expired; revoked; stale snapshot; revision rollback; duplicate key IDs; valid rotation overlap; overlap end; immediate revocation; malformed envelope; signature tampering; and no VerifiedDatabaseIdentity minting on all rejected cases.

## Compatibility
Retain canonical Manifest schema and existing Windows physical DB identity validation unless separately approved. Do not let path equality replace physical identity. Do not let Writer self-check bypass Consumer verification.

## Status
Design contract only. Consumer runtime integration and tests remain NOT IMPLEMENTED.
