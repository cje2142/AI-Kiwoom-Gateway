# N2-E Operational Signing-Key Security Design
Date: 2026-11-26
Status: Design baseline; production key provisioning is NOT AUTHORIZED.

## 1. Decision

Adopt an asymmetric signing trust model:

- Writer is the only signing principal. Its Ed25519 private key MUST remain in a separately managed protected key boundary and MUST NOT be stored in this repository, a manifest, ordinary config, environment variables, command-line arguments, or an unprotected file.
- Consumer is a verifier only. It receives the raw 32-byte Ed25519 public key through an independently approved deployment path and pins it by stable key ID plus SHA-256 fingerprint.
- Writer CLI continues to use the existing external Python entry point group `ai_kiwoom_gateway.writer_manifest_signer_provider`; production use is blocked until that Provider is separately reviewed, immutable-version pinned, hash/provenance verified, and bound to the approved public key.
- A signature is accepted only when the algorithm is Ed25519, key ID is pinned and not revoked, exact canonical manifest bytes verify, and the expected database identity passes the existing schema and physical-handle checks.

This selects the security architecture, not a specific HSM/KMS vendor or local Windows key store. No current code establishes integration with any such product. The concrete backend remains a separate security-owner decision based on availability, supported API, auditability, access controls, recovery, and operational ownership.

## 2. Trust roles and separation

| Role | Permitted responsibility | Must not do |
|---|---|---|
| Key custodian | Create/activate/disable production key in approved managed boundary; approve key metadata | Deploy Writer/Consumer code or independently approve own public-key fingerprint |
| Writer operator | Deploy approved Provider package; invoke signing under authorized service identity | Export/read private key; alter Consumer trust store |
| Consumer trust administrator | Install approved public key/fingerprint and revoked-key list | Create or possess Writer private key |
| Independent approver | Verify public-key fingerprint out-of-band; approve activation/rotation/revocation record | Handle private key material |
| Evidence reviewer | Verify manifest, build identity, timestamps and live DB identity bundle | Modify Writer/Consumer state during proof |

At least two distinct people must approve production key activation and public-key pinning. Where staffing does not permit role separation, the risk must be explicitly documented and independently accepted before activation.

## 3. Private-key custody baseline

Required properties for the selected backend:

1. Ed25519 signing operation is performed within the approved protected boundary where supported; private key bytes are non-exportable by default.
2. Writer service identity has narrowly scoped sign permission for the designated key ID only. No interactive user or unrelated process receives permission by default.
3. Provider returns a signer object implementing the existing `ManifestSigner` protocol. It must not expose private bytes, serialization methods, backup blobs, or raw provider handles to caller code.
4. Provider package performs no key generation, import, export, deletion, rotation, or fallback to a software/file key. Those lifecycle actions belong to a separate approved key-management procedure.
5. Provider fails closed on unavailable backend, denied authorization, wrong key ID, unsupported algorithm, or signing error. No fallback key or silent alternate provider.
6. Key-use audit records contain key ID, operation result, UTC timestamp, service identity and correlation ID only. Never record message payloads, private material, credentials, tokens, or full signing requests.
7. Recovery, backup, compromise reporting, disablement, and destruction are defined by the selected backend owner before production activation.

A Windows certificate store, DPAPI-protected file, or ordinary file ACL alone is not automatically equivalent to a hardware-backed non-exportable signing key. Any software-backed alternative requires explicit documented risk acceptance and must not be described as HSM-backed.

## 4. Provider package trust and runtime binding

The Writer Provider is executable code loaded through Python package entry-point metadata. Therefore entry-point uniqueness is necessary but is NOT a trust guarantee by itself.

Before production:
- Approve Provider source repository, maintainers, release process and build provenance.
- Pin exact package name/version, wheel filename, SHA-256 and Python/platform compatibility.
- Review transitive dependencies and install from an approved offline wheelhouse or controlled internal package source.
- Verify installed distribution metadata against the approved release record.
- Restrict package installation and modification rights on the Writer host.
- Confirm exactly one matching entry point exists and the loaded distribution is the approved package/version.
- Bind the Provider's active key ID to the independently approved public-key fingerprint. A 64-byte signature-length check alone does not prove key identity.
- Perform a challenge-response self-check: sign a fixed, non-secret domain-separated challenge and verify with the independently pinned public key for that key ID. This check must happen before credential-provider, transport, SQLite or collection setup. Do not log challenge signature or sensitive provider diagnostics.
- Reject mismatched key ID, wrong key, duplicate entry point, unapproved package hash, key-disabled state, or challenge verification failure.

The implementation status must be distinguished from production release evidence:
- PR #129 implements an allow-list for Provider distribution name/version and installed-module SHA-256, validates a unique Provider Entry Point and its owner, and verifies a fixed domain-separated Ed25519 Challenge against an independently supplied pinned public-key fingerprint.
- PR #130 hardens pre-import preflight by checking the exact globally discovered Entry Point target, owner distribution installation identity/location, and digest before EntryPoint.load() or factory execution. Local fixture-repair verification reported 27 focused tests passed, py_compile PASS and git diff --check PASS; these apply to a locally modified test file, not the remote test blob at that time. The repaired test file has since been committed; fresh pytest and py_compile against the current remote HEAD remain NOT RUN.
- The installed-module digest is not the original wheel archive SHA-256, release artifact hash, or publisher/build provenance. A separately approved wheel-intake record must bind the original wheel and its provenance.
- The code-level checks do not prove that an approved production Provider package/policy is deployed, that production key custody is established, that the running Writer uses an immutable approved build, or that Writer and Consumer observe the same physical database.
- Production Provider policy/key deployment and live operational proof remain NOT PROVEN; production key provisioning remains NOT AUTHORIZED.

## 5. Public-key format, pinning and deployment

Consumer's existing CLI expects `KEY_ID=PATH` where PATH contains exactly 32 raw Ed25519 public-key bytes. Preserve this format for the first operational release unless a separately reviewed code change adopts a versioned trust-store format.

The public-key deployment record MUST contain:
- stable key ID (never reused);
- algorithm: Ed25519;
- SHA-256 fingerprint of the 32 raw public-key bytes;
- raw key file SHA-256 (same bytes, so this value is the fingerprint);
- activation time and intended retirement time in UTC;
- key purpose and Writer identity;
- two-person approval references;
- deployment host/path, file ACL/owner and installation timestamp;
- approved Provider distribution version/hash;
- status: pending, active, retiring, revoked.

Public key file:
- contains public bytes only, never private bytes;
- is installed by Consumer trust administrator through the approved deployment process;
- is readable by the Consumer service identity and writable only by the trust administrator;
- is verified against the fingerprint communicated out-of-band via an independent channel;
- must not be fetched automatically from the Writer, a manifest, or an unauthenticated network endpoint.

Consumer must reject unknown IDs, revoked IDs, duplicate IDs, malformed key lengths, invalid signatures and absent trust entries. The trust administrator must preserve the last known-good trust set during an approved overlap/rollback window.

## 6. Key lifecycle

### Initial activation
1. Security owner selects backend and approves policy.
2. Key custodian provisions one Ed25519 key under a separately authorized change.
3. Public bytes and key ID are exported; private bytes remain protected.
4. Independent approver verifies fingerprint through a separate channel.
5. Provider release is pinned and installed under change control.
6. Provider challenge signature verifies against that pinned public key.
7. Consumer trust store receives the public key and key ID.
8. Synthetic fixture verifies valid signature and rejects wrong key, modified payload, unknown ID, revoked ID and wrong algorithm.
9. Operational activation requires explicit approval from key custodian, Writer owner and Consumer trust administrator.

### Rotation
- Create a new, never-reused key ID.
- Add new public key to Consumer trust while retaining old key during a bounded overlap.
- Verify the new Provider challenge and a non-production signed fixture.
- Switch Writer to the new key ID in a separately approved change.
- Confirm Consumer accepts the new key and rejects altered/unknown/revoked fixtures.
- Retire the old key after evidence and rollback window approval; remove its public key from active trust and add its ID to revoked list.
- Do not silently fall back to old key.

### Emergency compromise
- Key custodian declares compromise and disables signing in the managed backend.
- Consumer trust administrator revokes the key ID through an approved trust-store change.
- Reject all manifests signed by the compromised ID, including previously unseen manifests. Preserve historical evidence but do not treat them as newly trusted.
- Issue a new key only through the full activation process.
- Record incident timeline, affected manifests, approvals and recovery decision.

## 7. Writer build identity binding

The current `--writer-code-identity` is caller-supplied free text. For production, define a release-generated immutable identity consisting of repository full name, exact commit SHA, release artifact SHA-256, and build toolchain identity. The Writer deployment record must independently establish that the running process uses that artifact. Consumer/evidence reviewer compares manifest identity with the approved deployment record. Do not accept a manually typed commit label as sufficient proof.

## 8. Fail-closed acceptance checks

- [ ] Exactly one approved Provider entry point is installed.
- [ ] Provider distribution version, wheel hash and provenance match approved release record.
- [ ] Provider service identity is authorized only for the intended key ID.
- [ ] Provider active key ID and challenge signature match the independently pinned public-key fingerprint.
- [ ] No private-key bytes or export path are available to Writer application code.
- [ ] Consumer public key is 32 raw bytes and its SHA-256 fingerprint matches out-of-band approval.
- [ ] Unknown, revoked, duplicate, altered, malformed and wrong-algorithm signatures are rejected.
- [ ] Rotation overlap and emergency revocation are tested on synthetic fixtures.
- [ ] Writer code/build identity is tied to immutable deployment artifact.
- [ ] Audit evidence contains no secrets, credentials, payload data or private material.

## 9. Current implementation gaps to resolve before operational key use

1. **Implemented at code level in PR #129/#130:** Provider distribution name/version and installed-module digest allow-list; unique Entry Point and owner verification; independently pinned Ed25519 public-key fingerprint; Challenge signature verification before Writer side-effectful setup. The local fixture-repair test run reported 27 passed, compile PASS and diff-check PASS; current remote HEAD full focused verification: 27 passed; py_compile PASS; diff-check PASS.
2. **Still required — original wheel intake:** bind wheel filename and archive SHA-256 to source commit, controlled build provenance, dependency record and independent approval. The installed-module digest is not a substitute.
3. **Still required — approved production deployment:** select and approve the Provider package, immutable release, deployment policy and Writer host installation evidence.
4. **Still required — immutable Writer identity:** replace reliance on caller-supplied free text with release-generated immutable build metadata and independently verifiable artifact digest, then attest the running deployment.
5. **Still required — Consumer trust deployment:** define and evidence the approved public-key/revocation trust-store deployment, host ACL/ownership, service identity access and independent fingerprint approval.
6. **Still required — key custody and lifecycle:** select the protected backend, document operational ownership, access/audit/recovery/rotation/revocation procedures and two-person approvals. Production provisioning remains separately unauthorized until approved.
7. **Still required — live DB identity:** obtain an explicitly approved read-only evidence bundle proving Writer and Consumer observe the same physical database identity. No operational database was accessed in this task.

The PRs implement synthetic/code-level controls only. This document does not authorize production key provisioning, Provider deployment, runtime access or live operational evidence collection.

## 10. Non-authorization and evidence status

No production key was generated, imported, exported, installed, rotated or revoked. No Provider package was installed. No credentials, Windows Credential Manager, secret store, Gateway/Consumer process, operational DB, runtime_data, API, capture, or Actions were accessed.

- PR #129 synthetic/code-level checks: local Codex reported focused pytest 21 passed, py_compile PASS and git diff --check PASS (exit code 0). This evidence applies to PR #129 only; it is not a test result for PR #130.
- PR #130 local fixture-repair focused pytest: 27 passed in 0.40s (exit 0), on local modified test file at source HEAD `c7a9bb48c218cc43a323c7edded03b62c682e0cfa`.
- PR #130 local fixture-repair py_compile: PASS (exit 0), same local test file.
- PR #130 local working-tree git diff --check: PASS (exit 0), LF-to-CRLF warning only.
- Repaired test file committed to PR branch; current remote HEAD is `e5c2e759d97eb5fea5028bf28eec7af5166dd123`. Fresh pytest and py_compile against that exact HEAD remain NOT RUN.
- GitHub Actions: NOT USED; no workflow was started.
- Original wheel archive hash and publisher/build provenance: NOT IMPLEMENTED / NOT PROVEN; separate approved wheel intake is required.
- Production Provider policy/package deployment: NOT PROVEN.
- Production key custody/provisioning: NOT PROVEN / NOT AUTHORIZED.
- Immutable running Writer build identity: NOT PROVEN.
- Live Writer–Consumer physical DB identity: NOT PROVEN / NOT AUTHORIZED.
- Overall operational N2-E acceptance: NOT PROVEN.


## PR #130 full-HEAD verification — 2026-11-26

Remote branch: `fix/n2e-provider-preflight-20261126`
Verified commit: `ce3c54979f7a5e5432794fee281665fb5ee7ab34`
Verification worktree: `D:\\chatgpr\\AI-Kiwoom-Gateway-PR130-FULLHEAD-20261126`
Checkout: fresh detached worktree from fetched `origin/fix/n2e-provider-preflight-20261126`; actual HEAD matched the expected commit exactly.
Worktree status: clean before and after verification.

Environment:
- Existing isolated Python 3.12.10.
- Existing imports without installation: pytest 9.2.0, cryptography 50.0.2, httpx 0.28.1, APSW 3.54.1.0.
- No package installation or environment modification.

Results on the complete checked-out commit `ce3c54979f7a5e5432794fee281665fb5ee7ab34`: 
- Focused pytest `08_Tests/unit/consumer/test_provider_trust.py`: **27 passed in 0.43s**, exit code 0.
- `py_compile` for Provider trust source and focused test: **PASS**, exit code 0.
- `git diff --check`: **PASS**, exit code 0.
- Final `git status --porcelain`: empty.
- GitHub Actions: **NOT USED**; no workflow was started.

This supersedes the earlier partial verification records below, which correctly described their then-current source/test mismatch and said full-HEAD verification had not yet run. Earlier records are retained as chronology, not current status.

Scope: focused Provider trust test file plus compile and whitespace checks on the exact PR #130 HEAD. This is not a full repository test suite and does not prove production deployment or operational acceptance.

Overall N2-E operational acceptance remains **NOT PROVEN**:
- Original wheel archive SHA-256 and publisher/build provenance: NOT IMPLEMENTED / NOT PROVEN.
- Approved production Provider deployment and trust policy: NOT PROVEN.
- Production key custody/provisioning: NOT AUTHORIZED / NOT PROVEN.
- Immutable Writer build identity and deployed-artifact attestation: NOT PROVEN.
- Independently deployed Consumer trust key: NOT PROVEN.
- Live Writer–Consumer physical SQLite handle identity: NOT PROVEN / NOT AUTHORIZED.

Operational status remains unchanged:
- Original wheel archive SHA-256 and publisher/build provenance: **NOT IMPLEMENTED / NOT PROVEN**.
- Approved production Provider deployment: **NOT PROVEN**.
- Production key custody/provisioning: **NOT AUTHORIZED / NOT PROVEN**.
- Immutable Writer build identity: **NOT PROVEN**.
- Live Writer–Consumer physical DB identity: **NOT PROVEN / NOT AUTHORIZED**.
- Overall N2-E operational acceptance: **NOT PROVEN**.


## Latest PR #130 verification record — 2026-11-26
- Latest focused pytest/compile/diff-check evidence is recorded in the appended PR #130 verification section above and in `artifacts/n2e_provider_trust_challenge_20261126/test_results.txt`.
- Scope: test file blob `82168de30be65790c0831134bb23ab9a32e778e9` from PR commit `9abfc0d037213b46b8bc6be4db730266c5237f91`, paired with local source checkout HEAD `92a0eb314777bf0978932a0d0837db8187207979`.
- Focused pytest 27 passed; py_compile PASS; git diff --check PASS. This is not a complete latest-remote-commit checkout test; that remains NOT RUN.
- The newer record does not change any production gate. Overall N2-E remains **NOT PROVEN**; production key provisioning remains **NOT AUTHORIZED**.
