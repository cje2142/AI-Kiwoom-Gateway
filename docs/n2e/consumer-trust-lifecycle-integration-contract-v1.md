# N2-E Consumer Trust Lifecycle Integration Contract v1

Status: **DESIGN CONTRACT — Consumer adapter and lifecycle validation not implemented**  
Date: 2026-11-27

## 1. Existing Consumer control to preserve

The current Consumer verifies the Manifest's Ed25519 signature using `pinned_public_keys` and `revoked_key_ids`, validates signed payload safety fields and Writer database identity, and only then creates `VerifiedDatabaseIdentity`. The SQLite poller requires this verified identity and compares the physical identity of the Consumer's opened SQLite main handle with the signed Writer identity. This physical-handle check is an independent important control and must remain intact.

## 2. Gap

The current verification input lacks per-key activation/expiry windows, status, issuer/provenance, registry snapshot freshness, monotonically increasing revision and anti-rollback state. Static in-memory pins and a revocation set do not provide the complete trust lifecycle required for rotation, expiration, stale snapshot rejection or auditable revocation distribution.

## 3. Consumer-owned trust snapshot

Consumer must have its own signed trust snapshot and public verification root provisioned independently of Writer and Provider. Snapshot fields:
- schema_version, registry_id, authority_id, consumer audience/deployment ID
- revision, issued_at, expires_at
- records with key_id, algorithm, public key, status, not_before, not_after, provenance and rotation links
- signature envelope

Consumer acceptance rules:
- Verify snapshot signature against separately provisioned trust root.
- Verify audience, issuance, expiry and maximum age.
- Enforce monotonic revision using protected state external to mutable app package/config.
- Reject unavailable, invalid, stale or rolled-back snapshots.
- Require exact key_id, Ed25519, 32-byte public key, ACTIVE status and current time in [not_before, not_after).
- Apply revocation before accepting Manifest signature.
- Verify signature over the exact canonical Manifest payload.
- Validate signed Manifest fields and physical DB identity.
- Only then mint `VerifiedDatabaseIdentity`.

The Consumer is the final authority. Writer registry contents are not implicitly trusted or copied as an authoritative source. A governance process may distribute common approved public key material, but Writer and Consumer independently authenticate their own snapshots and audiences.

## 4. Rotation and revocation

1. Add successor key in a higher signed snapshot revision with approval provenance.
2. Optionally allow bounded overlap by policy with explicit start/end.
3. Deploy new signer and verify Writer challenge against Writer's own snapshot.
4. Consumer independently receives and authenticates successor record before Manifest use.
5. Revoke predecessor in a subsequent higher revision. Revocation overrides overlap immediately after Consumer observes the signed higher revision.
6. A stale Consumer snapshot beyond max age fails closed; do not silently fall back to expired cache.
7. Protect highest accepted revision against rollback. Recovery must require a separately audited higher-authority procedure.

## 5. API compatibility strategy

Do not silently replace pinned-key call sites without inventory. Introduce an explicit `ConsumerManifestTrustSource` / immutable snapshot contract, then route the single verification/minting path through it. During migration, legacy static pins may only be accepted in a clearly identified offline-test adapter, never as a production fallback. Preserve the invariant that no `VerifiedDatabaseIdentity` is minted before trust snapshot, Manifest signature, payload and identity checks all succeed.

## 6. Required synthetic tests

- active valid key accepts valid signed Manifest
- unknown/inactive/revoked/not-yet-valid/expired key rejected
- unsupported algorithm or malformed key rejected
- invalid trust snapshot signature, wrong audience, stale/future snapshot rejected
- duplicate key ID and malformed record rejected
- revision rollback/replay rejected
- successor and predecessor bounded overlap behaves exactly as policy specifies
- revocation overrides overlap
- Consumer registry outage fails closed
- forged Manifest signature fails closed
- failed trust/signature/payload check does not mint `VerifiedDatabaseIdentity`
- after signature passes, wrong physical SQLite handle identity still fails closed
- poller rechecks identity after every connection reopen

No production DB/process is required; use ephemeral keys and synthetic SQLite fixtures only.
