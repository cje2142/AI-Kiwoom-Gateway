# Writer Manifest Signer Provider Trust Policy

## 1. Purpose and boundaries
This policy governs installation and use of the external Provider registered under `ai_kiwoom_gateway.writer_manifest_signer_provider`. It does not provision production keys and does not establish operational N2-E acceptance.

## 2. Trust roles
- Provider: holds or brokers access to a protected private key and exposes a signing operation.
- Writer: requests a signature and verifies Provider operation using a separately trusted public-key record.
- Consumer: independently verifies each Manifest with its own pinned public keys and revocation state. Consumer verification is authoritative for acceptance.

## 3. Writer self-check
1. Resolve exactly one approved Provider distribution and factory.
2. Obtain a signer and non-empty key_id.
3. Resolve key_id against an independently trusted trust registry.
4. Check algorithm is Ed25519, key is active, within validity, and not revoked.
5. Generate a fresh cryptographically random challenge with a domain-separated prefix and sufficient entropy.
6. Ask the signer to sign the challenge.
7. Verify the signature using the trusted registry public key.
8. Fail closed on any error, mismatch, invalid signature, unknown key, revoked key, or policy violation.
9. Do not accept public-key material supplied solely by the Provider as its own trust anchor.

The challenge is for Provider health/integrity checking only. It does not replace the Consumer's verification of the actual canonical Manifest payload.

## 4. Package installation and provenance
- Install only from an explicitly approved package source or controlled deployment artifact.
- Pin Provider distribution name and exact version.
- Record and verify the approved artifact hash (and signature/attestation where the distribution process supports it).
- Pin transitive dependencies through the deployment lock artifact.
- Permit exactly one Entry Point in the designated group.
- Record distribution name/version, factory entry-point value, artifact digest, installation source, and deployment identity.
- Reject duplicate Entry Points, unexpected distributions, unapproved versions/hashes, non-callable factories, and factory exceptions.
- Do not treat Entry Point metadata alone as proof that the Provider is trusted.

## 5. Key registry and lifecycle
Each trust record must contain:
- key_id (unique and immutable)
- algorithm (Ed25519 only for this contract)
- public key (32-byte raw Ed25519 public key)
- status (active, inactive, revoked)
- not_before and not_after timestamps with timezone
- provenance / approving authority
- rotation predecessor/successor references where applicable

Unknown, inactive, not-yet-valid, expired, or revoked keys fail closed.
Rotation must register the successor key before cutover, define a bounded overlap period, and preserve audit history.
Revocation blocks new manifest acceptance immediately according to the Consumer's trusted revocation update policy.
No private-key bytes are stored in this registry.

## 6. Manifest verification
- Consumer checks exact signature envelope fields and Ed25519 algorithm.
- Consumer resolves key_id from its independently provisioned trust set.
- Consumer checks validity and revocation.
- Consumer verifies the canonical Manifest payload signature.
- Consumer validates payload safety fields and physical DB identity after signature verification.
- Only then may Consumer mint VerifiedDatabaseIdentity.
- Writer self-check does not grant Consumer trust and does not bypass Consumer verification.

## 7. Fail-closed conditions
Fail before credentials, HTTP transport, SQLite open, or collection when Writer trust validation fails.
Consumer must reject the Manifest and must not mint VerifiedDatabaseIdentity when signature or key policy fails.

## 8. Audit
Record Provider distribution/version/hash, entry-point identity, key_id, trust-record version, challenge verification outcome, and error category. Never log private keys, secret handles, or challenge signing internals that expose key material.

## 9. Non-goals and outstanding proof
This policy does not demonstrate that a production HSM/keystore exists, that a production Provider is installed, or that Writer and Consumer use the same operational SQLite file. Those remain NOT PROVEN until separate authorized evidence is collected.
