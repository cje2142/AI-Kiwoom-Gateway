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


## N2-E canonical registry and dependency disposition — 2026-11-26

### Canonical implementation path
- Current implementation candidate chain: PR #125 (SQLite actual-handle identity + signed Writer manifest) -> #126 (Writer CLI protected Provider injection) -> #127 (operational readiness gate document) -> #128 (signing-key security design) -> #129 (Provider distribution trust + Ed25519 Challenge) -> #130 (pre-import Entry Point owner/target preflight).
- PR #130 base SHA equals PR #129 head SHA; #130 is a direct descendant of #129. Keep this as the active implementation review chain.
- All PRs #125–#130 remain OPEN / DRAFT / UNMERGED. They are candidates, not Main functionality.

### Historical / overlapping work-order PRs
- PR #119: earlier local-validation work order; retain as historical execution record.
- PR #120 and #122: overlapping implementation work orders and code candidates for Consumer Poller/SQLite identity. They are divergent from one another and from the later PR #125 implementation. Do not merge either into #125–#130; preserve as superseded historical branches unless a unique change is proven necessary by a separate review.
- PR #123: blocked/design report on the same implementation files; code overlap with #120/#122, but its stop findings are historical design evidence. Preserve the report; do not merge its code branch.
- PR #121: final SQLite identity design decision. Retain as historical design rationale; it does not supersede the implemented APSW path in #125.
- PR #124: offline wheelhouse procurement guidance. This remains a separate prerequisite document, not an implementation PR. Its candidate wheel versions are not package approval and must not be treated as approved intake.

### Artifact folder roles
- `artifacts/n2e_local_validation_20261126/`: PR #125 synthetic Windows/SQLite identity and signing validation evidence.
- `artifacts/n2e_writer_cli_signer_20261126/`: PR #126 Writer CLI Provider wiring and synthetic signing evidence.
- `artifacts/n2e_operational_readiness_20261126/`: canonical operational gate and signing-key architecture/readiness record.
- `artifacts/n2e_provider_trust_challenge_20261126/`: active PR #129/#130 Provider trust implementation and focused verification record.
- Preserve the older folders and source PRs as history. Avoid creating another summary folder; update this gate and the Provider Trust records instead.

### PR #130 verification boundary
- Verification was run against the exact full PR #130 HEAD `ce3c54979f7a5e5432794fee281665fb5ee7ab34`, checked out in a fresh detached worktree; HEAD matched exactly.
- Focused pytest: **27 passed in 0.43s** (exit 0).
- `py_compile` for Provider trust source and focused test: **PASS** (exit 0).
- `git diff --check`: **PASS** (exit 0).
- Worktree clean before and after verification.
- Existing Python 3.12.10 environment and dependencies used; no package installation or environment modification.
- GitHub Actions: **NOT USED**.
- This verification predates subsequent documentation/evidence-only commits. Current PR #130 branch HEAD is `0e597806103c1409c0755ef993af74db4b4b7b3d`; current source/test blobs remain identical to the baseline files, but no fresh pytest or py_compile was run at this HEAD.
- Verification scope is the focused Provider trust test file and static checks, not a full repository test suite.

### PR #129 / #130 evidence ownership
- #129 is the Provider trust/Challenge feature baseline; its 21-pass focused test is a local Codex-reported result scoped only to #129.
- #130 is a direct child of #129 at base SHA `9271ddd46e5826b9b5532a0d0837db8187207979`; it adds exact Entry Point target and distribution-installation preflight before load/factory.
- The two PRs share implementation/test and cumulative evidence paths because #130 modifies #129's code. These are sequential changes, not duplicate independent implementations.
- #130's 27-pass result is direct execution evidence for baseline `ce3c54979f7a5e5432794fee281665fb5ee7ab34`; current HEAD `0e597806103c1409c0755ef993af74db4b4b7b3d` has identical source/test blobs but was not freshly executed.
- Current ancestry compare: #129 -> #130 = 45 ahead / 0 behind. Main -> #130 = 82 ahead / 4 behind.
- The branch inventory contains 222 branch names but explicitly does not yet contain SHA/PR/tag mapping for all 222; no branch cleanup can be based on it alone.

### Merge / close / delete disposition
- No PR merge or close is authorized by this registry. Do not merge #120/#122/#123 into active code; they are overlapping divergent candidates.
- Do not delete N2-E branches solely by naming convention. Confirm branch SHA, PR association, ancestry, unique commits, tags/releases, and repository use before any deletion.
- Keep PR #130 OPEN / DRAFT / UNMERGED. Keep Main unchanged and do not use GitHub Actions.

### Overall operational acceptance
- Original wheel archive SHA-256 + publisher/build provenance: NOT IMPLEMENTED / NOT PROVEN.
- Approved Production Provider deployment: NOT PROVEN.
- Production signing-key custody/provisioning: NOT AUTHORIZED / NOT PROVEN.
- Immutable Writer build identity: NOT PROVEN.
- Independently pinned Consumer public-key deployment: NOT PROVEN.
- Live Writer–Consumer actual SQLite handle identity: NOT PROVEN / NOT AUTHORIZED.
- Overall N2-E operational acceptance: **NOT PROVEN**.


### Inventory freshness note — 2026-11-27
- The branch inventory's #130 row is corrected to current PR API HEAD `0e597806103c1409c0755ef993af74db4b4b7b3d`; its former `4f6a917...` value was stale.
- PR #129 and #130 are both OPEN / DRAFT / UNMERGED. No merge, close, branch delete, force update, Main write or Actions run occurred.


### Latest remote audit snapshot — 2026-11-27
- PR #130 current API HEAD after inventory/gate updates: `b977c065b4d229966f47cfe61c1c28cab219075f` (OPEN / DRAFT / UNMERGED).
- Base remains exactly PR #129 HEAD `9271ddd46e5826b9b5532a0d0837db8187207979`.
- The previous `0e597806...` value was the preceding documentation snapshot, not a test execution SHA.
- Source/test identicality is unchanged; latest HEAD has not been freshly executed by pytest or py_compile.
- The 222-branch name count is not evidence of an all-branch SHA/PR/tag/worktree audit.



## 2026-11-27 inventory reconciliation
- Current remote branch listing observed 223 branch names (100 + 100 + 23; terminal page empty). Previous 222 counts are historical snapshots.
- All-223 branch SHA, PR, Issue, tag and local-worktree mapping is NOT COMPLETE; the automated ref query exceeded the connector call limit.
- Provider branch roles and PR #129/#130 sequential relationship are documented in the canonical branch inventory. No deletion/merge/close decision follows from this partial reconciliation.
- N2-E overall acceptance remains NOT PROVEN.
