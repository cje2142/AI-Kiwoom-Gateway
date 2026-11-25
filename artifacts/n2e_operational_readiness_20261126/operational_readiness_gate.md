# N2-E Operational Readiness Gate
Date: 2026-11-26

## Status
Preparation-only document. This is not authorization to access production, start services, provision secrets, or inspect operational storage.

- PR #125 implementation candidate: synthetic Windows SQLite handle-identity checks and signed-manifest checks reported PASS.
- PR #126 Writer CLI provider wiring: 7 focused synthetic tests reported PASS.
- Production signing-key provisioning: NOT PROVEN.
- Live Writer–Consumer physical database identity: NOT PROVEN.
- Overall N2-E acceptance: NOT PROVEN.

This work order does not change Main, Source-Time policy, execution settings, Gateway processes, Consumer processes, runtime configuration, or operational databases.

## 1. Operating signing-key readiness

### Implemented interface (code fact)
Writer CLI discovers exactly one Python entry point in group:
`ai_kiwoom_gateway.writer_manifest_signer_provider`.
The factory must return a provider implementing `get_manifest_signer()`. The signer exposes a non-empty `key_id` and `sign(bytes) -> bytes`; the CLI self-check requires a 64-byte Ed25519 signature.

Consumer currently accepts one or more `--market-capture-manifest-trusted-key KEY_ID=PATH` arguments. Each file must contain exactly 32 raw Ed25519 public-key bytes. Revoked IDs are supplied separately with `--market-capture-manifest-revoked-key KEY_ID`.

### Readiness gaps (not yet operationally specified)
1. **Provider package trust** — no approved provider package/repository, immutable version, wheel hash, publisher identity, or installation approval is recorded.
2. **Private-key custody** — no selected HSM/KMS/OS-backed vault, access policy, operator separation, audit-log retention, backup/recovery, or compromise response is recorded.
3. **Public-key trust distribution** — no approved owner, out-of-band fingerprint ceremony, signed distribution record, Consumer host placement, file ACL, or immutable deployment record is recorded.
4. **Rotation/revocation** — no overlap window, activation/retirement dates, key-ID naming rule, emergency revocation owner, or Consumer restart/change approval process is recorded.
5. **Signer identity binding** — code self-check verifies signature length but not a challenge round-trip against an independently pinned public key at provider load. Before operational use, add an approved readiness check proving that the provider's active public key matches the Consumer-approved fingerprint. Do not expose private key material.
6. **Artifact/code binding** — `writer_code_identity` is a caller-supplied CLI string. A release procedure must define how it is derived from an immutable commit/build artifact and independently checked by the Consumer/reviewer.

### Key custody release checklist
- [ ] Select the managed key service/device and document its security boundary.
- [ ] Name separate key custodian, Writer deployer, Consumer trust-store approver, and emergency revocation owner.
- [ ] Define an external Provider package; pin exact distribution version and SHA-256; review its source and build provenance.
- [ ] Verify that private key export is disabled or explicitly controlled; document signing permission and audit evidence.
- [ ] Create/provision the production key only under a separately approved change window. No key should be created during this preparation task.
- [ ] Export only the raw public key; compute SHA-256 fingerprint and verify it out-of-band with two-person approval.
- [ ] Install the public key on the Consumer host using an approved protected path and restrictive ACL; record file hash, key ID, owner, and deployment timestamp.
- [ ] Test with a non-production fixture first; verify valid signature, wrong key, modified manifest, unknown key, revoked key, and rotation overlap.
- [ ] Record rotation/revocation runbook and rollback conditions.
- [ ] Obtain explicit operational authorization before enabling the production Provider or passing production acknowledgment to the Writer CLI.

## 2. Actual Writer–Consumer database identity proof

### Implemented identity mechanism (code fact)
The Writer reads `main` physical-file identity from its own APSW SQLite connection via Windows `SQLITE_FCNTL_WIN32_GET_HANDLE` and Windows file identity. The signed Writer manifest carries this identity. Consumer verifies the manifest using its pinned public key, then the Poller checks the identity of each actual read-only APSW poll connection against the verified Writer identity.

A matching canonical path alone is insufficient. Required match is the physical identity tuple from the actual open connection (including volume serial and file index), with the expected path and database name also consistent.

### Operational proof gaps
- No live evidence currently demonstrates the running Writer's open SQLite handle identity.
- No live evidence currently demonstrates the Consumer Poller's open SQLite handle identity.
- No timestamped, correlated evidence joins the Writer manifest, immutable Writer build identity, Consumer build identity, database path, physical identity tuple, and poll observation.
- No operational approval defines when a read-only Consumer poll may be performed and what process/DB owner authorizes it.

### Minimal proof package (read-only; separately authorized)
1. Freeze a change window and record the exact Writer/Consumer build commits and process identities without restarting or changing either service.
2. Writer owner obtains the identity from the already-open Writer APSW connection; do not infer it by reopening a path.
3. Writer signs the manifest using the approved external Provider. Retain only public evidence: key ID, signature verification result, manifest hash, Writer code identity, and physical identity tuple. Never log private-key data or credential values.
4. Consumer owner verifies the manifest against the independently approved pinned public key and records its own actual Poller connection identity for the same DB.
5. Compare database name, canonical path, identity method, volume serial, file index, and identity key. All required fields must match.
6. Recheck on a second observation while the approved Poller opens a new read-only connection. A mismatch, unavailable handle, unsupported VFS, missing evidence, or stale manifest is FAIL CLOSED.
7. Store a signed/tamper-evident evidence bundle with UTC timestamps, host/process/build IDs, tool versions, command transcript, and reviewer approval. Redact secrets, tokens, payload contents, and user data.
8. Stop the proof at read-only verification. No INSERT/UPDATE/DELETE, schema changes, Production capture, TR/OAuth, service control, or runtime config modification.

### Acceptance conditions
- [ ] Writer actual open-handle identity recorded.
- [ ] Consumer actual open-handle identity recorded.
- [ ] Physical identity tuple matches exactly on both sides and on repeated Consumer connection.
- [ ] Manifest signature verifies with the independently approved public key.
- [ ] Writer code/build identity is independently tied to the deployed artifact.
- [ ] Consumer build/config/key-fingerprint evidence is retained.
- [ ] Read-only boundary and absence of writes are evidenced.
- [ ] Independent reviewer approves the complete evidence bundle.

## 3. Approval gates

| Gate | Required owner/approval | Current status |
|---|---|---|
| Select external signing-key custody and Provider distribution | System/security owner | NOT READY |
| Approve key provisioning and public-key fingerprint | Key custodian + independent approver | NOT AUTHORIZED |
| Approve Writer evidence collection | Gateway/Writer owner | NOT AUTHORIZED |
| Approve Consumer read-only identity observation | Consumer/DB owner | NOT AUTHORIZED |
| Review correlated evidence bundle | Independent reviewer | NOT READY |
| N2-E overall acceptance | Project owner after all above | NOT PROVEN |

## 4. Strict execution boundary

Until every relevant approval is explicit:
- Do not generate, import, export, rotate, or revoke a production key.
- Do not install an operational Provider package or change Python environment/package metadata.
- Do not read credentials, Credential Manager, token caches, or secret stores.
- Do not start, stop, restart, reconnect, or reconfigure Adapter/Consumer.
- Do not access operational SQLite, WAL, SHM, runtime_data, or production payloads.
- Do not issue REST/OAuth/TR or perform Production capture.
- Do not enable Market Capture/Poller services or start the Consumer API.
- Do not change execution settings; no orders.
- Do not merge PR #125/#126 or modify Main.

## 5. Current conclusion
PR #125/#126 provide synthetic implementation evidence only. This document makes the operational proof steps and prerequisites explicit; it does not upgrade any NOT PROVEN item. N2-E remains NOT PROVEN until approved operating-key custody and live read-only Writer–Consumer identity evidence are independently reviewed.
