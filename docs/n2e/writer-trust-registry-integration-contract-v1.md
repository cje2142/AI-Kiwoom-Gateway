# N2-E Writer Trust Registry Integration Contract v1

Status: **DESIGN CONTRACT — deployment adapter not implemented**  
Date: 2026-11-27

## 1. Purpose

Provide the Writer with a read-only, independently authenticated source for Manifest signer public trust records. The Writer must not trust keys supplied by its signer Provider.

## 2. Registry snapshot

A signed snapshot contains:
- schema_version
- registry_id and authority_id
- audience/deployment_id
- revision (strictly increasing unsigned integer)
- issued_at and expires_at (UTC, timezone-aware)
- records (unique key_id values)
- signature envelope (algorithm allowlisted, signer key_id, signature)

Each record contains:
- key_id (unique, immutable)
- algorithm (Ed25519 only in v1)
- public_key (32-byte raw key)
- status: ACTIVE | INACTIVE | REVOKED
- not_before and not_after
- provenance: issuer, approval/change reference, issuance time
- predecessor_key_id / successor_key_id when rotated
- revocation reason/reference when revoked

Private key bytes must never appear in a trust record or snapshot.

## 3. Adapter and trust root

A deployment-owned adapter reads the snapshot from the selected secure source. Requirements:
- authenticated source and integrity-protected response
- read-only access from Writer runtime
- pinned registry verification public key provisioned independently of app code/config and of the Provider
- strict canonical encoding, signature and audience validation
- bounded maximum snapshot age and clock-skew policy
- monotonic revision anti-rollback state stored outside mutable app package/config
- duplicate key IDs, unknown algorithms, malformed validity, future issuance, stale/expired snapshots and rollback all fail closed
- explicit availability behavior: no valid snapshot means no signing/collection startup

The concrete source, root provisioning, cache location, anti-rollback storage and adapter implementation are deployment decisions and are intentionally unspecified here.

## 4. Writer lookup algorithm

1. Load one authenticated snapshot.
2. Check authority, audience, signature, issuance/expiry, max age and revision.
3. Compare revision to protected last-accepted revision; reject lower/equal-invalid replay.
4. Resolve exact key_id.
5. Require Ed25519, 32-byte public key, ACTIVE status, current time in [not_before, not_after).
6. Verify Provider challenge signature.
7. Continue only with exact trusted signer. Registry access must be read-only.

## 5. Rotation

- Publish successor key record and its approval provenance in a higher revision before deployment cutover.
- Permit a bounded overlap window only when policy explicitly names both keys and overlap end.
- Signer selection during overlap must be deterministic; do not accept both automatically if Provider reports an ambiguous key.
- Once old key is revoked, new manifests must not be accepted using it.
- Consumer has its own separately provisioned snapshot and may independently enforce acceptance/revocation timing.

## 6. Auditing

Record registry_id, authority_id, revision, snapshot digest, key_id, status, validity decision, challenge outcome and failure category. Do not record private-key material or raw secret handles.

## 7. Acceptance tests

Unknown/inactive/revoked/expired/not-yet-valid key, invalid registry signature, wrong audience, stale snapshot, duplicate records, future issuance, rollback revision, unavailable adapter, malformed key, and rotation overlap must fail closed as applicable. A successful Writer self-check still does not grant Consumer trust.
