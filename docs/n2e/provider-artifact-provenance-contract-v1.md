# Provider Artifact Provenance Contract v1

## Purpose
Define the runtime/deployment boundary for trusting the installed Writer Manifest Signer Provider. This is a contract only; it does not approve or install a real Provider.

## Trust inputs
A deployment policy must bind:
- normalized Python distribution name;
- exact normalized distribution version;
- Entry Point group `ai_kiwoom_gateway.writer_manifest_signer_provider`;
- exact Entry Point name and target value;
- SHA-256 of the approved wheel/artifact;
- approved package source/repository identifier;
- deployment lock/provenance manifest revision;
- verifier identity and policy revision.

## Required order
1. Installer obtains the wheel from the approved source.
2. Installer verifies the wheel SHA-256 and approved provenance/signature/attestation before installation.
3. Installer writes a signed or otherwise deployment-authenticated provenance record bound to distribution/version/entry point/hash/source/deployment ID.
4. Runtime verifies the provenance record against a trust root delivered independently by deployment control.
5. Runtime enumerates the designated Entry Point group, requires exactly one candidate, and compares its distribution metadata and exact Entry Point identity to the authenticated policy.
6. Only then may runtime call `EntryPoint.load()` and invoke the factory.
7. Provider signer key_id is separately resolved through ManifestTrustRegistry and verified with a fresh challenge.

## Fail-closed cases
Missing or unauthenticated policy, missing provenance record, invalid attestation, digest mismatch, unapproved source, normalized-name mismatch, version mismatch, entry-point mismatch, duplicate candidates, missing distribution metadata, load/factory error, or policy rollback must prevent factory invocation and all later side effects.

## Important distinction
Runtime re-hashing an installed package directory is not equivalent to verifying the original wheel artifact hash. The deployment installer must verify the wheel before installation and produce an authenticated attestation. Runtime verifies that attestation and the installed distribution metadata are bound to the approved artifact. Do not claim stronger byte-for-byte install verification unless a reproducible install-tree manifest is also verified.

## Synthetic verification
Use synthetic package metadata and fake EntryPoint objects. Tests must assert the factory is not called on every rejected case. No real package installation, HSM/keystore, credentials, API, database, or production process is in scope.

## Status
Design contract only. Runtime enforcement and deployment attestation tooling remain NOT IMPLEMENTED.
