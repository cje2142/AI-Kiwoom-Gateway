# N2-E Trust Lifecycle Follow-up Plan

## Status and guardrails
- Isolated follow-up branch based on PR #132 source head `b29a14d001835840cd325d0e37218296395f9a86`.
- PR #132 remains Draft. Do not modify PR #125, PR #126, or `main`.
- No GitHub Actions, merge, live capture, production credentials, production private key, process lifecycle operation, or operational SQLite DB/WAL/SHM access.
- User-run R4 synthetic validation on commit `f8d048de45eb2f1b7626cf5c0802a6b04334f6af`: py_compile PASS, 19 passed, git diff --check PASS. This is not production evidence.

## Ordered workstreams

### 1. Provider package provenance enforcement — implementation required
Current code calls `importlib.metadata.entry_points(group=...)`, requires exactly one entry point, loads it and checks the factory/provider interface. It does not enforce the owning distribution, exact version, approved package source, wheel/artifact SHA-256, dependency lock, or deployment provenance.

Implementation contract:
- Introduce a typed, deployment-owned `ProviderArtifactPolicy`/record that pins the expected distribution name, normalized exact version, entry-point group/name/value, artifact SHA-256, approved source identifier, and policy revision.
- Validate the selected EntryPoint's distribution metadata and exact entry-point identity before invoking `load()` or the factory.
- Verify the installed distribution artifact against an installation-time verified provenance manifest. Do not pretend the installed package directory can always be re-hashed into the original wheel digest; the installer/deployment must verify and attest the wheel before installation, and runtime must verify the attestation/policy binding.
- Reject missing policy, missing attestation, multiple candidates, wrong distribution, wrong version, wrong entry point, wrong digest, source mismatch, malformed policy, and metadata lookup failures. Fail closed before provider factory invocation, credentials, HTTP, SQLite, and collection.
- Never use Provider-returned public keys, ordinary config, or untrusted environment values as provenance roots.
- Add fake-metadata tests for allowed and rejected distribution/version/entry-point/hash/source cases and prove the factory is never invoked on failure.
- Supply a deployment contract/schema and sample containing only synthetic hashes/names; no real provider package is created or installed in this workstream.

Acceptance:
- Exact artifact policy and authenticated attestation verifier are code-reviewed.
- Reproducible installer creates the attestation from the wheel hash and verified source.
- Negative tests prove no factory or later side effect occurs.

### 2. Production Trust Registry and Writer deployment wiring — adapter contract and deployment-specific integration
Current Writer `run()` and `main()` require explicit `ManifestTrustRegistry` injection. Standalone `__main__` has no registry factory and intentionally fails closed.

Implementation contract:
- Keep the core Protocol read-only and injectable; do not add private keys to the registry.
- Define a registry adapter contract with authenticated source identity, signed/versioned trust-set snapshot, monotonic version or anti-rollback marker, freshness/maximum-staleness, audit provenance, and explicit error semantics.
- Registry records must include key_id, Ed25519 algorithm, 32-byte public key, ACTIVE/INACTIVE/REVOKED status, timezone-aware not_before/not_after, approver/provenance, and rotation predecessor/successor metadata.
- Registry authenticity must be rooted outside the registry data itself (e.g. deployment-controlled trust bundle or authenticated control plane); do not self-authenticate a bundle using a key delivered in that same bundle.
- Deployment injection must be explicit and typed. No environment variable, CLI argument, repository config, or ordinary mutable file may become a root of trust.
- Add synthetic tests for valid authenticated snapshot, tampering, unknown/expired/revoked keys, stale snapshot, rollback, duplicate key IDs, malformed record, and registry outage.
- The standalone CLI must continue to fail closed until a separately reviewed deployment factory is explicitly supplied. No implicit development fallback.

Deployment decision still required:
- Select the actual production trust service or protected deployment trust bundle, authentication mechanism, operator/approver identity, availability/staleness policy, and revocation propagation objective. These cannot be guessed from the repository.

### 3. Consumer trust lifecycle integration — implementation required
Current Consumer calls `verify_writer_manifest(..., pinned_public_keys, revoked_key_ids)`. Writer has a new `ManifestTrustRecord` with status and validity bounds, but Consumer does not consume that contract. The Consumer must remain an independent authority.

Implementation contract:
- Add an independent read-only `ConsumerManifestTrustSource`/snapshot contract; do not trust Writer-supplied registry data.
- Before signature verification or minting `VerifiedDatabaseIdentity`, validate exact envelope, key ID, Ed25519 algorithm, 32-byte public key, ACTIVE status, not-before/not-after validity, revocation, trust snapshot freshness, and anti-rollback revision.
- Preserve existing canonical payload and Windows physical database identity checks. Do not weaken `VerifiedDatabaseIdentity` constructor gating.
- Rotation: successor key is independently provisioned and tested before cutover; bounded overlap is explicit; old key acceptance ends at the approved cutoff; revocation overrides overlap immediately.
- Add synthetic tests for valid key, future key, expired key, inactive key, revoked key, unknown key, wrong algorithm/length, stale/rollback snapshot, successful rotation overlap, overlap end, immediate revocation, and no identity mint on failure.
- Verify that Writer's self-check never grants Consumer acceptance by itself.

Deployment decision still required:
- Consumer trust snapshot distribution/update mechanism, anti-rollback state location, refresh cadence, outage policy, maximum staleness, and urgent revocation propagation target.

### 4. Production key custody and Writer–Consumer physical DB identity — separate operator authorization and evidence only
This is not closed by source edits or synthetic tests.

Required separately authorized evidence:
- Key custody: approved HSM/keystore product/type and deployment identity; key non-exportability or documented protection control; access-control policy and authorized principals; rotation/revocation procedure; audit-log evidence showing provisioning and authorized sign operations without exposing key bytes or secrets.
- Provider provenance: exact installed distribution/version, source, wheel SHA-256, attestation verification result, deployment identifier.
- Writer/Consumer DB identity: each process independently reports the approved Windows SQLite main HANDLE identity (volume serial + file index + method), captured from the already-open connection; compare exact identity keys and record process/build/deployment identifiers and timestamps.
- Evidence must be bounded, redacted, read-only, and approved before collection. Do not query private keys, dump credentials, inspect DB contents, copy WAL/SHM, start/restart services, or run live capture without separate explicit authorization.
- A matching path is not proof of physical identity. A matching identity must be collected independently by both processes from their own already-open main DB handle.

## Current evidence / limits
- PR #132 has 19 user-run Windows synthetic tests passing and changed-file compile/diff checks passing at its recorded test commit.
- No production Provider package, production trust registry, production key, HSM/keystore, operational database, live process, or live capture has been exercised in this follow-up.
- Overall N2-E operational acceptance remains **NOT PROVEN**.

## Work acceptance order
1. Implement and synthetic-test Provider provenance contract; separately review the installer/attestation root.
2. Select and implement independently authenticated Writer trust-registry adapter and explicit deployment injection.
3. Implement Consumer independent lifecycle-aware trust source and synthetic lifecycle tests.
4. Only after separately authorized bounded evidence is gathered, assess production key custody and live physical DB identity.
5. Keep PR #132 Draft until all required code and deployment reviews are complete. This plan branch is not permission to merge or operate production.
