# N2-E Provider Provenance — Code Review

Date: 2026-11-27  
Reviewed branch: `codex/n2e-provider-provenance-20261127`  
Reviewed commit: `dec483418bdc018cff5285ec71b6696366e77be9`  
Base: `b29a14d001835840cd325d0e37218296395f9a86`

## Review conclusion

**Code-level gate: PARTIAL PASS. Deployment provenance: NOT PROVEN.**

The local R7 evidence supplied by the repository owner reports:
- Python 3.12.10 compile check: PASS
- focused synthetic pytest: 37 passed
- `git diff --check`: PASS

This review did not execute code or Actions. It is a source review of the remote branch, plus the owner-provided local R7 output.

## Positive findings

1. `load_manifest_signer_provider()` requires policy, installer attestation, and verifier; missing inputs fail closed.
2. Exactly one Entry Point is required.
3. Entry Point group/name/value, owning distribution name/version, attestation identity fields, SHA-256 lexical form, source/installation IDs, and positive non-boolean policy revision are checked.
4. Attestation verification happens before `EntryPoint.load()` and factory invocation.
5. Writer signer self-check uses a fresh random challenge with domain separation and verifies the signature against a separately supplied Ed25519 trust record.
6. Writer trust lookup fails closed for unknown, inactive/revoked, not-yet-valid, expired, malformed, or mismatched records.
7. The CLI requires an explicitly injected Writer trust registry and does not silently load trust anchors from environment variables or ordinary configuration.
8. Production key material remains external to the repository code.

## Findings requiring correction or deployment completion

### R1 — Installed artifact is not cryptographically bound to the runtime installation (HIGH)

The attestation carries `artifact_sha256`, source ID, installation ID, and policy revision. The current runtime verifies the digest's syntax and delegates a boolean decision to an external verifier, but it has no runtime-observed authenticated installation receipt or independently measured installation identity to compare against the attestation. Package metadata proves name/version/Entry Point metadata only; it does not prove the installed wheel bytes match that digest.

**Required:** deployment-owned installer verifies wheel bytes before install, records immutable artifact digest, emits a signed installation receipt, binds receipt to the target deployment and installation instance, and writes it to a protected/read-only provenance channel. Runtime verifies the receipt's signature, target/deployment identity, package/version/entry-point, digest, installation ID, issuance time, policy revision, expiry/freshness and anti-rollback sequence before loading the Entry Point. The actual deployment root must be provisioned outside the Provider package. Do not self-hash an already-installed mutable package and call that proof of its originating wheel.

### R2 — Policy does not bind dependency lock or complete dependency provenance (MEDIUM)

The plan mentions transitive dependency pinning, but `ProviderArtifactPolicy` contains only Provider distribution/version and Entry Point identity. The attestation has no lockfile digest or dependency-set identity.

**Required:** include deployment lock digest and immutable deployment/build identity in the signed receipt, or define a separately authenticated deployment-level lock receipt. Explicitly define whether the Provider's entire dependency closure or the complete application environment is covered.

### R3 — Policy fields are not fully validated at object construction (LOW)

The policy validates non-empty strings but does not validate version syntax, distribution canonicalization policy, or whitespace normalization consistently; `canonical_distribution_name()` accepts a non-string at runtime only by failing through its own guard, which is acceptable, but Entry Point strings are only nonempty.

**Required:** define strict canonical serialization and validation for signed policy and reject ambiguous or whitespace-padded values. Avoid silently normalizing security-sensitive target strings.

### R4 — Writer trust record is not revisioned or provenance-bearing in code (HIGH for lifecycle)

`ManifestTrustRecord` carries key ID, algorithm, public key, status and validity. It lacks issuer/provenance, immutable record revision, registry revision, freshness metadata, predecessor/successor references, and authenticated snapshot identity. This is adequate for an injected test registry but not a deployable lifecycle contract.

**Required:** signed registry snapshot metadata with authority ID, monotonically increasing revision, issued/expiry timestamps, record provenance, rotation links, and authenticated transport/storage. Writer deployment adapter must reject stale or rollback snapshots and be read-only.

### R5 — Consumer currently has pinned keys and revoked IDs only (HIGH for lifecycle)

`verify_writer_manifest()` uses `pinned_public_keys` and `revoked_key_ids`. It does not enforce per-key validity windows, active/inactive status, trust provenance, snapshot freshness or monotonic revision. The physical SQLite identity check after successful signature validation is a valuable separate control and must be preserved.

**Required:** a Consumer-owned trust source and immutable trust snapshot; validate the signature key's status/algorithm/validity/revocation/freshness/revision before signature acceptance and before minting `VerifiedDatabaseIdentity`. Consumer remains independent final authority.

### R6 — Production CLI cannot compose trust roots itself (BLOCKING deployment)

The CLI accepts injected registry, policy, attestation and verifier objects, while standalone `__main__` does not provision them and fails closed. This is intentional fail-closed behavior but is not a usable deployment composition root.

**Required:** deployment-owned composition package/service, configured out-of-band with separate public trust roots and read-only adapters. Do not wire through ordinary config/env variables or create fake defaults.

## No-change safety

- No PR was merged, approved, closed, or retargeted.
- `main`, PR #125, PR #126 and PR #132 were not modified.
- No Actions, credentials, production keys, live API, Gateway/Consumer process, operational SQLite DB/WAL/SHM or runtime_data were accessed.
- No production acceptance is claimed.

## Acceptance

Provider provenance remains **PARTIAL — runtime contract implemented, deployment-origin proof not implemented** until R1/R2 and R6 are satisfied and verified with an authenticated installer receipt in an isolated deployment validation.
