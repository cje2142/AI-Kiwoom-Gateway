# N2-E Provider Installation Attestation Contract v1

Status: **DESIGN CONTRACT — no installer/backend/root selected or implemented**  
Date: 2026-11-27

## 1. Actors and trust separation

- **Build process:** produces a wheel and locked dependency/environment artifact.
- **Artifact signer:** signs release metadata under a protected release-signing key. This key is not the Writer Manifest key.
- **Installer:** obtains artifacts only from approved sources, hashes bytes before installation, checks release signature/attestation and policy, installs into an identified deployment.
- **Deployment provenance service:** stores a signed immutable installation receipt and exposes it read-only to the runtime.
- **Writer runtime:** verifies the receipt against a separately provisioned release trust root before loading the Provider.
- **Consumer runtime:** does not inherit Writer trust; it has its own Manifest verification trust source.

The Provider package itself must not be allowed to declare its own trust root, approved hash, or installation identity.

## 2. Required signed receipt payload

Canonical encoding must be fixed and versioned. Recommended format is canonical JSON (UTF-8, sorted keys, compact separators, no duplicate keys, no floating-point values) or deterministic CBOR; the final serialization must be chosen before implementation.

Required fields:

- `schema_version`: exact integer schema version
- `issuer_id`: installer/provenance authority identity
- `audience`: exact deployment/runtime identity
- `issued_at`, `not_before`, `expires_at`: timezone-aware UTC timestamps
- `receipt_id`: globally unique immutable ID
- `installation_id`: unique installation transaction/instance ID
- `deployment_id`: immutable deployment ID
- `environment_id`: immutable environment identity
- `distribution_name`: canonical package name
- `distribution_version`: exact version string
- `wheel_filename`: exact artifact filename
- `wheel_sha256`: lowercase SHA-256 of the downloaded wheel bytes before installation
- `source_id`: approved repository/index/artifact origin identifier
- `entry_point_group`, `entry_point_name`, `entry_point_value`: exact expected registration
- `lock_digest_algorithm`, `dependency_lock_sha256`: digest of the exact approved lock/build dependency closure
- `build_id`, `build_commit`: immutable build provenance
- `policy_id`, `policy_revision`: authenticated deployment policy identity and monotonic revision
- `sequence`: monotonic installer receipt sequence scoped to issuer/deployment
- `signature_algorithm`, `signing_key_id`, `signature`: signature envelope over the canonical payload excluding signature

Optional fields may include SBOM digest, vulnerability policy result, transparency-log inclusion proof and platform/architecture constraints. Optional fields cannot weaken mandatory fields.

## 3. Installer algorithm

1. Resolve a policy snapshot from a separately trusted source.
2. Verify policy signature, authority, freshness, revision and deployment audience.
3. Download exact named artifact from approved source.
4. Compute SHA-256 over the wheel bytes **before installation**.
5. Compare digest to signed release metadata or approved policy. Reject mismatch.
6. Verify release signature/attestation and build provenance under a separate release root.
7. Verify exact package version, wheel filename, platform constraints and dependency lock digest.
8. Install only the verified wheel and locked dependency set into the designated deployment.
9. Generate unique installation/deployment IDs and monotonic sequence.
10. Sign canonical receipt with installer/provenance signing key protected outside the Provider package.
11. Persist receipt in protected, immutable or append-only deployment provenance storage.
12. Expose the receipt to Writer through an authenticated read-only adapter. Installer API must not be reachable as a runtime write path.

No installation may become eligible for Writer signer discovery before receipt publication and verification.

## 4. Writer runtime verification algorithm

Before EntryPoint.load():

1. Read receipt and policy through an authenticated read-only adapter.
2. Verify receipt signature using a release/provenance public root provisioned out-of-band.
3. Require exact issuer, audience, deployment ID and environment ID.
4. Check receipt schema, validity, issuance time, expiration, source approval and exact policy revision.
5. Enforce strictly monotonic sequence and reject rollback, duplicate receipt ID or stale state.
6. Compare receipt's package name/version/entry-point identity to actual EntryPoint metadata and deployment policy.
7. Compare actual runtime installation ID and environment identity to receipt. These values must come from a deployment-owned channel, not package metadata or Provider code.
8. Verify wheel digest is the digest recorded by the installer before installation; do not claim a runtime digest of site-packages is equivalent to wheel identity.
9. Verify dependency lock digest / deployment environment identity.
10. Only after all checks pass, call EntryPoint.load() and factory.
11. Record safe audit evidence: receipt ID, deployment ID, package/version, digest, source, lock digest, policy revision, key ID, verification outcome and failure category. Never log private keys, secret values, or raw key handles.

## 5. Rotation and revocation

- Receipt-signing keys use key IDs, algorithm allowlist, validity windows and immutable revocation records.
- Release-signing and Writer Manifest-signing keys are separate roles and separate trust roots.
- Rotation: publish successor trust record first, allow an explicit bounded overlap, switch receipt signing, then revoke predecessor. Do not permit unbounded overlap.
- Revocation: authenticated higher-revision trust snapshot; deny immediately after a valid revocation update is observed. Freshness ceiling and offline fail-closed behavior must be policy-defined.
- Rollback: persist highest accepted revision/sequence in protected monotonic state external to package files; reject lower revisions, even if otherwise correctly signed.
- Emergency recovery requires a separately controlled higher-authority recovery procedure with auditable approval.

## 6. Deployment decisions still required

The repository does not establish the actual installer, package source, release signer, provenance service, key custody, deployment ID source, immutable state store or runtime adapter. These are deployment-owner decisions. They must be selected and threat-modelled before implementation. Do not assume GitHub Actions, GitHub Secrets, environment variables, a specific cloud vendor, HSM or OS credential vault.

## 7. Verification and acceptance

Synthetic tests must cover tampered receipt, invalid signature, wrong audience/deployment, wrong wheel hash, wrong package/version/entry point, wrong lock digest, stale/expired receipt, future-issued receipt, duplicate receipt ID, lower revision/sequence, revoked signing key, unavailable registry and adapter tampering. All negative cases must prove EntryPoint.load() and factory are not called.

Deployment acceptance requires a signed receipt generated by the actual controlled installer, a public verification root provisioned independently, read-only runtime retrieval, freshness/anti-rollback evidence and audit records. Test fixtures are not deployment proof.


## Implementation status addendum — verifier interface branch (2026-11-27)

The separate branch `codex/n2e-provider-installation-verifier-20261127` adds a synthetic-testable interface and enforcement path:
- Immutable typed receipt envelope and runtime deployment context.
- Exact v1 canonical JSON payload schema with wheel and dependency-lock SHA-256 digests.
- Ed25519 receipt signature verification against a separately injected public-key trust interface.
- Issuer, audience, deployment, environment, installation, source, policy revision, package/version, Entry Point and lock digest binding.
- Issued/not-before/expiry and maximum-age checks.
- Monotonic sequence check via a deployment-owned anti-rollback state interface.
- Signed receipt authentication happens before Entry Point discovery; installed Entry Point metadata is then matched before EntryPoint.load() and factory invocation.
- CLI composition inputs are explicit and have no default production backend.

Not implemented and not proven:
- Actual pre-install wheel hashing, release signature verification and installer receipt issuance.
- Protected/read-only receipt publication and actual deployment identity source.
- Concrete independent receipt-signing key trust root or monotonic state backend.
- Local Python execution or Windows validation. This interface is source-authored only until owner-run tests pass.

The implementation deliberately does not claim that a wheel digest can be re-derived from installed metadata. The digest's authority remains the controlled pre-install Installer receipt and its independent signature root.
