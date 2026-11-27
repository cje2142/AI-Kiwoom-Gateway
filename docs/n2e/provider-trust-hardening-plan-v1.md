# N2-E Provider Trust Hardening — Isolated Follow-up Plan

## Status
- Work type: isolated follow-up to PR #126
- Base: PR #126 HEAD `7e552e4c7df0f146c4041621cd87f53c8cdac5c1`
- This branch must not change PR #126, PR #125, or `main`.
- Production signing-key provisioning and live Writer–Consumer identity remain NOT PROVEN.
- No live capture, credentials, operational SQLite DB/WAL/SHM, Gateway/Consumer processes, or GitHub Actions are in scope.

## Scope
1. Verify a Provider-returned signature with a separately trusted Ed25519 public key, not merely a 64-byte length check.
2. Define Provider package provenance, version/hash pinning, entry-point policy, and key lifecycle trust configuration.
3. Add synthetic-only tests for provider discovery, signer verification, and explicit/partial output paths.
4. Reconcile the locally modified Writer capture script against the exact PR #126 file without overwriting local files.
5. Submit a separate draft PR only after code and local-diff review.

## Design decisions
- Writer self-check: generate a fresh random challenge, sign it through the provider, and verify it with a public key obtained from an independently trusted key registry/configuration.
- Do not trust a public key merely because the Provider returns it. Provider key_id must resolve to an independently provisioned trust record.
- Consumer remains the final authority: verify the signed Manifest against its own pinned key set and revocation policy before minting VerifiedDatabaseIdentity.
- A missing, duplicate, malformed, revoked, expired, unknown, or mismatched key fails closed before credentials, transport, SQLite, or collection setup.
- Never load private key material from repository source, ordinary config, command line, or environment variables.
- Entry-point group: `ai_kiwoom_gateway.writer_manifest_signer_provider`; exactly one approved distribution and factory are allowed.
- Provider distribution must be pinned by exact version and approved artifact hash in deployment lock/provenance records. Installation must be from an approved source; package metadata alone is not an authenticity guarantee.
- Key registry records need key_id, algorithm, public-key bytes, activation status, validity window, revocation status, and audit provenance. Rotation requires controlled overlap; revocation blocks new acceptance immediately.
- Do not change Manifest schema or Source-Time 300-second policy in this follow-up absent separate design approval.

## Synthetic-only test matrix
- zero Entry Points => fail closed
- exactly one valid Entry Point => accepted
- two Entry Points => fail closed
- non-callable factory => fail closed
- factory load/creation exception => fail closed
- missing Provider method / signer method => fail closed
- signer raises => fail closed
- 64-byte but cryptographically invalid signature => fail closed
- signature verified by wrong public key => fail closed
- key_id unknown, revoked, inactive, or outside validity => fail closed
- explicit DB + Manifest paths => use both, no default runtime_data directory
- DB only => DB explicit, Manifest default in isolated temp working directory
- Manifest only => Manifest explicit, DB default in isolated temp working directory
- neither explicit => both default paths in isolated temp working directory
- all negative cases assert no credentials, HTTP transport, SQLite open, or collector side effects before signer validation

## Writer capture script reconciliation
- Compare exact local working file against PR #126 blob `8e82e33790c01c13e859683aa98c247876ee19ba`.
- Classify hunks as already represented by PR #125, already represented by PR #126, local-only functional change, or formatting/line-ending-only.
- Do not overwrite, reset, stage, or delete local worktree content.
- Do not infer exact equality from a different Git baseline or matching semantic behavior.

## Acceptance gates
- Provider trust design reviewed.
- Tests run only against ephemeral keys, mocked transport/issuer/collector, and temporary synthetic SQLite files.
- Changed-file compile and diff checks pass.
- Exact local-vs-remote residual diff classified.
- Separate PR remains draft until independent review.
- Overall N2-E remains NOT PROVEN until operating key protection/provisioning and separately authorized live Writer–Consumer database identity evidence are completed.

## Implementation status — 2026-11-27

### Added on isolated branch
- `ManifestTrustRecord`: key_id, Ed25519 algorithm, 32-byte public key, ACTIVE status, timezone-aware validity bounds.
- `ManifestTrustRegistry.get_record(key_id)` read-only protocol.
- Writer signer self-check uses a fresh 32-byte random challenge with a domain-separated prefix and verifies it against the independently supplied registry public key.
- Unknown key, registry failure, revoked/inactive status, invalid validity window, wrong key, and forged 64-byte signature fail closed.
- CLI `run()` and `main()` require a trust registry; no implicit or environment-loaded trust registry is introduced.
- Synthetic tests cover valid verification, forged 64-byte signature, inactive/revoked key, unknown key, wrong public key, duplicate Entry Points, non-callable factory, and four output-path modes.

### Current limitation
- GitHub connector can read/write repository text but cannot execute pytest or py_compile in the user's local Windows environment. No test execution is claimed.
- Path tests mock SQLite/transport/collector and intercept Manifest writes under tmp_path. They are not proof of real production I/O behavior.
- Provider distribution provenance (exact distribution/version/hash) is documented as policy but not yet enforced by runtime code.
- Consumer currently uses its existing pinned-key/revocation interface; adapting Consumer to the richer time-bounded trust record is a separate integration item and must be done before this is considered complete.
- No production provider, production key, credentials, live API, runtime_data, operational SQLite DB/WAL/SHM, processes, or Actions were accessed.
