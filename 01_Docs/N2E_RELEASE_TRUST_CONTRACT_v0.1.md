# N2-E Release Approval, Key Custody, and Installed Artifact Integrity Contract v0.1

- Status: **DESIGN PROPOSAL — NOT APPROVED FOR PRODUCTION**
- Date: 2026-11-29
- Scope: N2-E Provider release, installation, Receipt issuance, and Writer-side acceptance
- Parent implementation baseline: PR #154 validated synthetic preparation prototype
- This document does not provision cloud resources, keys, identities, buckets, tables, policies, or production configuration.

## 1. Executive decision

N2-E SHALL treat release approval, installation Receipt signing, and Writer Manifest signing as three distinct trust purposes. They MUST NOT share a private key, signing role, or authorization boundary.

The trust chain is:

1. A release authority signs an immutable Release Approval Statement (RAS) that binds the exact Wheel SHA-256, source/build identity, dependency-lock digest, policy identity/revision, target platform, and release sequence.
2. A local Installer verifies the RAS against a separately provisioned Release Trust Root and enforces policy before any install side effect.
3. The Installer stages and installs only the bytes whose digest is approved. It records a deterministic Installed Artifact Inventory (IAI) after installation, including normalized paths, file hashes, distribution identity, Entry Point metadata and installation target identity.
4. The Receipt Issuer signs an Installation Receipt (IR) that binds the RAS digest, Wheel digest, IAI digest, installation identity, target identity, installer build identity, and monotonic install sequence.
5. Writer verifies the Receipt signature and trust status, checks replay/freshness and target-context binding, independently inspects the installed distribution and exact Entry Point, compares the observed inventory with the signed IAI, and only then loads the Entry Point.
6. The loaded Provider must satisfy the existing signer interface and pass the existing challenge verification before use.

No step may infer trust from a filename, package metadata, caller-supplied SHA alone, an unsigned local manifest, a storage key, a successful cloud PUT, or a Git commit alone.

## 2. Trust domains and key separation

| Trust purpose | Private key owner | Verifier | Allowed operation | MUST NOT do |
|---|---|---|---|---|
| Release Approval (RA) | Release Authority | Installer | Sign RAS | Sign installation Receipts or Writer Manifests |
| Installation Receipt (IR) | Installer Receipt Issuer | Writer | Sign IR after install evidence is measured | Approve arbitrary Wheel releases or sign Writer Manifests |
| Writer Manifest (WM) | Writer runtime identity | Consumer / manifest verifier | Sign runtime manifests | Approve package release or sign Installer Receipts |
| Trust Root / policy anchors | Offline owner-controlled root custody | Installer / Writer trust bootstrap | Authorize/rotate trust metadata | Be used as a routine workload signing key |

Private keys MUST be non-exportable where the selected cryptographic platform supports it. Root private keys SHOULD remain offline or in a separately controlled signing environment. Public keys and fingerprints are trust metadata, not secrets.

Key IDs MUST be immutable identifiers, never reused after retirement, and MUST bind to algorithm, purpose, issuer, validity interval, status, and public-key fingerprint. A key with the wrong purpose, algorithm, state, or validity interval MUST fail closed.

### 2.1 Algorithm and compatibility gate

The current Provider documentation describes Ed25519 with AWS KMS `ECC_NIST_EDWARDS25519` / `ED25519_SHA_512`, RAW message mode, and a 4,096-byte KMS message ceiling. That is an implementation candidate, not yet an approved system-wide choice.

Before approval:
- verify the selected service's current algorithm/key support in the intended deployment region/account;
- run known-answer tests against the exact Gateway verifier implementation;
- prove canonical payload bytes are identical at signer and verifier;
- prove maximum serialized payload size is within provider limits;
- define a versioned algorithm agility/migration plan;
- prohibit silent Ed25519 prehash substitution where the current verifier expects pure Ed25519.

No cloud vendor, region, account, KMS key spec, HSM, or identity provider is selected by this ADR.

## 3. Release Approval Statement (RAS)

The RAS is a signed, canonical, versioned statement. Suggested logical fields:

| Field | Required meaning |
|---|---|
| schema | Fixed value `n2e.release-approval.v1` |
| approval_id | Globally unique, never-reused release approval ID |
| issuer_id | Authorized release authority identity |
| issued_at / not_before / expires_at | UTC validity interval; half-open [not_before, expires_at) |
| release_sequence | Monotonic sequence scoped to release channel + package |
| package_name / package_version | Canonical distribution name and exact version |
| wheel_filename | Exact approved Wheel filename |
| wheel_sha256 / wheel_size | Digest and byte size of exact Wheel bytes |
| source_id / source_revision | Approved source repository and immutable revision |
| build_id / build_commit | Immutable build execution identity and source commit |
| dependency_lock_sha256 | Digest of exact dependency lock bytes |
| build_provenance_digest | Digest/reference to authenticated build provenance |
| policy_id / policy_revision / policy_digest | Exact policy version and digest |
| entry_point_group / name / value | Exact allowed Entry Point tuple |
| target_constraints | Python implementation/version, ABI, platform/tag constraints |
| channel | Release channel/environment class |
| signature | Algorithm, key_id, signature over canonical payload |

Canonicalization MUST be specified byte-for-byte (UTF-8, deterministic member ordering, deterministic number/string encoding, duplicate-key rejection, no NaN/Infinity). The signature covers the canonical payload only; envelope metadata MUST NOT override signed claims.

An RAS MUST be rejected when:
- signature or root chain is invalid;
- key is inactive, revoked, not yet valid, expired, or not authorized for release approval;
- package, wheel digest/size, source/build, lock, policy, entry point, or target does not exactly match the install request;
- sequence is stale/replayed for the release channel/package;
- approval has expired or is not yet valid;
- unknown schema version, unknown critical field, duplicate JSON key, or unsupported algorithm is encountered.

The caller-provided digest is an input claim only. It is never a substitute for verifying the signed RAS and hashing the actual Wheel bytes.

## 4. Installer transaction contract

The Installer MUST execute a fail-closed transaction:

1. Parse and schema-validate RAS and install request with strict limits.
2. Validate trust-root path, signature, key purpose/status/validity, policy identity, target constraints and release anti-rollback sequence.
3. Open the source Wheel without following unexpected symlink/reparse-point changes; obtain stable file identity where available.
4. Hash exact bytes and compare to signed RAS wheel_sha256 and wheel_size.
5. Copy into an Installer-owned staging directory created with restrictive ACL/permissions, exclusive creation and no path traversal. Flush and fsync file and containing directory where supported.
6. Reopen and hash staged bytes. Compare to RAS again.
7. Install only the exact staged file using a pinned installer toolchain and controlled target. No network dependency resolution during install; dependencies must be separately approved and pre-staged from the signed lock closure.
8. Capture install result and complete installed-file inventory. Reject unexpected files, path escapes, duplicate normalized paths, symlink/reparse escape, missing files, modified files, RECORD inconsistency, and unapproved extras.
9. Re-read the staged Wheel digest and installed inventory immediately before Receipt signing. Do not trust stale pre-install values.
10. Issue Receipt only after the complete installation evidence is validated and bound.
11. Publish Receipt idempotently; perform read-after-write verification of exact envelope bytes. A conflict or ambiguous mismatched object MUST fail closed.
12. Mark transaction COMPLETE only after Receipt persistence is verified. Otherwise retain a failure/indeterminate state with no production acceptance.

Transaction states:
- `REQUEST_ACCEPTED`
- `RELEASE_APPROVED`
- `WHEEL_STAGED_VERIFIED`
- `INSTALL_IN_PROGRESS`
- `INSTALL_VERIFIED`
- `RECEIPT_ISSUED`
- `RECEIPT_PERSISTED_VERIFIED`
- `COMPLETE`
- failure terminal states: `REJECTED`, `FAILED`, `INDETERMINATE`

No automatic rollback or cleanup may destroy evidence after an ambiguous install or Receipt publication. Recovery is an explicit, separately authorized operation.

## 5. Installed Artifact Inventory (IAI) and integrity

Wheel SHA proves the input archive bytes, not the bytes that are ultimately imported. The Installer MUST produce a signed inventory over the installed artifact.

Each inventory file record SHOULD include:
- normalized relative path (POSIX separator, no absolute path, no `..`, no drive/UNC prefix);
- file type (regular file only unless a narrowly specified exception is approved);
- byte size;
- SHA-256 of exact installed bytes;
- executable/mode metadata where meaningful;
- package RECORD relation and verification result.

Inventory-level fields:
- schema/version;
- installation_id;
- target_id and target_context_digest;
- package canonical name/version;
- wheel_sha256;
- install_toolchain identity/digest;
- install_root identity (non-secret stable identifier);
- complete file count and total bytes;
- sorted file records;
- Entry Point tuple and owning distribution;
- inventory digest over canonical bytes.

At install time, the Installer MUST reject:
- files outside the approved install root;
- path traversal, case-fold collisions on case-insensitive filesystems, alternate data streams, reparse/symlink escapes;
- unapproved executable or importable files;
- missing, extra, changed or ambiguous files;
- installation into a different interpreter/environment than the signed target.

At Writer startup, before EntryPoint.load():
1. Verify Receipt signature, issuer purpose, key status/validity and Receipt trust anchor.
2. Verify RAS digest and release authority chain or a verifiable inclusion/reference to the RAS.
3. Verify Receipt sequence and installation identity against durable monotonic state.
4. Verify expected target identity/context (deployment, environment, interpreter, installation root identity).
5. Independently enumerate the installed distribution files and calculate their hashes.
6. Compare actual inventory to the Receipt-signed IAI digest and required fields.
7. Verify distribution Name/Version and exact Entry Point group/name/value.
8. Reject any missing, extra, modified or unmeasurable file.
9. Only after all checks, call EntryPoint.load(), instantiate Provider, validate interface and run the existing challenge-response verifier.

Installed metadata and `RECORD` are supporting evidence, not a trust root. A maliciously rewritten metadata file MUST NOT make an unapproved package trusted.

## 6. Installation Receipt (IR)

The Receipt MUST bind the entire chain and MUST be distinct from the RAS:

- schema: `n2e.installation-receipt.v2` (proposal; v1 compatibility remains separately governed)
- receipt_id (unique and never reused)
- issuer_id and key_id (Receipt-purpose key only)
- RAS canonical digest and approval_id
- release_sequence and install_sequence
- package name/version and Wheel filename/size/SHA-256
- source_id, source_revision, build_id, build_commit
- dependency_lock_sha256 and policy_id/revision/digest
- installation_id and target_id/context digest
- install toolchain identity/digest
- IAI canonical digest, file count, total bytes
- installation start/completion timestamps
- validity/issued timestamp and schema/canonicalization version
- signature algorithm and signature

Receipt MUST be signed only after installation and inventory verification. A v1 preparation Receipt cannot be upgraded by assertion; it has no installation proof and MUST remain classified as preparation-only.

## 7. Key lifecycle and custody

For each trust purpose, maintain a lifecycle record:
- `PENDING_PROVISION`, `ACTIVE`, `SUSPENDED`, `REVOKED`, `RETIRED`;
- immutable key_id, purpose, algorithm, public key/fingerprint;
- creation/activation/revocation/retirement times;
- validity interval;
- authorized issuer identity and allowed operations;
- rotation predecessor/successor references;
- incident/revocation reason and evidence reference.

Controls:
- Separate IAM/workload identities for Release Authority, Installer Receipt Issuer, Writer Manifest signer, and read-only verifier.
- No identity may sign for more than one trust purpose without an explicit, reviewed exception; default is prohibition.
- Restrict sign permission to the exact key and signing purpose; prohibit key administration from runtime identities.
- Public-key fingerprint MUST be pinned through an independent bootstrap channel or signed trust bundle. Fetching a public key from the same unauthenticated channel as a Receipt is not sufficient.
- Rotation is overlap-based: publish successor trust, verify it independently, activate it, then retire predecessor after a bounded overlap. Old signatures remain verifiable according to explicit historical policy.
- Revocation is fail-closed for new installations. Existing installations require an incident policy defining whether revocation invalidates all receipts or only signatures after a compromise time.
- Key deletion is not the same as revocation; preserve public verification material and audit evidence for the required retention period.
- Audit events record key use metadata (purpose, key_id, payload digest, issuer identity, timestamp, result) but never private key bytes or secret values.

No credential values, AWS ARNs, role names, account IDs, key IDs, bucket names, region, table name, or environment variable values are selected in this ADR.

## 8. Anti-replay, rollback and state continuity

Three monotonic scopes are required and must not be conflated:
- release_sequence: release channel + package;
- install_sequence: installation identity + target identity;
- Writer manifest/signing sequence: existing Writer manifest scope.

Each update MUST be atomic compare-and-swap against durable state. State MUST be independent of an untrusted client clock and must survive restart/restore according to an approved durability model. Restoring old state MUST not silently re-enable an older release or receipt. State loss, fork, rollback, equivocation, or ambiguity MUST put the affected target in `BLOCKED` until reconciled through an explicit recovery procedure.

The exact backend (DynamoDB, SQLite with protected monotonic anchor, or another system) is UNDECIDED. A local SQLite file alone is not a proven rollback-resistant anchor.

## 9. Evidence and audit contract

For each transaction preserve a non-secret evidence bundle:
- canonical RAS bytes and signature envelope;
- trust-bundle version and fingerprint references;
- Wheel filename, size, SHA-256;
- dependency lock bytes/digest or immutable reference;
- installer/toolchain identity;
- staged and installed inventory manifests;
- canonical Receipt bytes, signature and payload digest;
- storage object identifier/version and read-after-write verification outcome;
- monotonic state transition receipts;
- test/validation provenance and exact software commits.

Evidence must be append-only or tamper-evident. Hashing a mutable local file alone is not append-only storage. Retention, archive destination, and transport remain separate decisions and must follow the repository's existing retention policy; no source deletion is implied.

Sensitive environment, account, trading, broker or credential data MUST NOT be included.

## 10. Fail-closed acceptance matrix

| Gate | Required proof | If missing |
|---|---|---|
| G0 Trust bootstrap | Independently pinned release root and signed policy root | BLOCK |
| G1 Release approval | Valid RAS, signature, sequence, target/policy binding | BLOCK |
| G2 Exact input | Wheel bytes match signed hash and size | BLOCK |
| G3 Dependency closure | Lock digest + approved offline dependency closure | BLOCK |
| G4 Install boundary | Pinned installer/toolchain, controlled target, no uncontrolled network resolution | BLOCK |
| G5 Installed inventory | Complete post-install IAI, no missing/extra/changed files | BLOCK |
| G6 Receipt | Receipt binds RAS + Wheel + IAI + target + install sequence | BLOCK |
| G7 Receipt persistence | Immutable/idempotent write and exact read-after-write verification | BLOCK |
| G8 Writer pre-load | Verify Receipt, trust, sequence, target and actual file inventory before EntryPoint.load() | BLOCK |
| G9 Provider acceptance | Interface + challenge-response succeeds | BLOCK |
| G10 Recovery | Documented revocation/rollback/state-loss recovery | BLOCK |

Passing PR #154 synthetic tests does not satisfy any production gate by itself.

## 11. Versioning and compatibility

- Preserve Receipt v1 as a preparation-only contract; do not reinterpret its meaning.
- Introduce a new version for installation attestation only after schema and verifier contracts are separately reviewed.
- Verifiers MUST reject unknown critical fields and unsupported schema/canonicalization versions.
- During migration, a target MUST have one explicit acceptance policy; do not silently accept either v1 or v2 for the same production role.
- Release Approval and Installation Receipt are separate signed objects with separate schemas and trust purposes.

## 12. Explicitly undecided owner decisions

The following are open decisions and MUST NOT be inferred:
1. Release Authority operating model and separation from build execution.
2. Offline root custody and recovery custodian arrangement.
3. Release signature algorithm/provider and target-region support.
4. Receipt signing platform and key custody.
5. Writer Manifest key custody compatibility with existing provider contract.
6. Signed policy distribution and rollback-resistant policy sequence store.
7. Dependency lock format, build provenance source, and offline package closure.
8. Windows installer technology, ACL model, install target identity and atomicity/recovery semantics.
9. IAI path normalization and allowed file types for Windows.
10. Receipt object storage immutability/versioning/retention and read-after-write behavior.
11. Durable monotonic backend and disaster recovery model.
12. Revocation semantics for already-installed packages.
13. Required evidence retention and archive destination.
14. Compatibility plan for existing Receipt v1 consumers and Writer startup.

## 14. Frozen cross-contract decisions

The normative details are specified in the Receipt v2 Verification Contract, Windows Installation Security Test Contract, Key Revocation and Recovery Contract, Inventory v1 schema, Trust Bundle v1 schema, Root Rotation v1 schema, and Adversarial Verification Matrix. Those artifacts are part of this design set and must be reviewed as one versioned contract.

Frozen recommendations: signature envelope is outside the signed payload; Receipt and RAS payload schemas contain no signature member. Inventory v1 is a separately hashed canonical JSON artifact with a complete per-file record array. Trust Bundle is root-signed with monotonic sequence and purpose-bound keys. Root rotation requires old-root authorization, new-root proof of possession, and independently pinned new-root fingerprint; emergency recovery adds a two-person approval quorum. Windows installation uses a dedicated immutable versioned root, explicit restrictive ACL, Writer read/execute, and same-volume atomic publish. Unresolvable TOCTOU means BLOCK. Revocation uses compromise-time evidence; unknown compromise time blocks.

These are model-level recommendations recorded for owner review. No production custody, infrastructure, key, identity, installer, storage or recovery authority is approved or provisioned.

## 15. Proposed implementation sequence (documentation/design only)

- D0: Approve trust-domain separation and threat model.
- D1: Freeze canonical RAS and trust-bundle schemas.
- D2: Define key lifecycle, role matrix and rotation/revocation state machine.
- D3: Freeze installer transaction and installed inventory schema.
- D4: Define Receipt v2 schema and verification order.
- D5: Define rollback-resistant monotonic state and recovery protocol.
- D6: Threat-model and adversarial test matrix.
- D7: Only after all owner decisions, implement isolated offline tests.
- D8: Only after separate authorization, evaluate non-production integration.

No production implementation, provisioning, cloud API, key creation, runtime access, install, or deployment is authorized by this design document.

`N2E_RELEASE_TRUST_CONTRACT: DESIGN_PROPOSAL_NOT_PRODUCTION_APPROVED`


## 14. Recommended baseline decisions for owner confirmation (2026-11-29)

The following are recommended model-level defaults. They are not proof that a trust root, key, cloud resource, or production identity exists. They do not authorize provisioning. They become accepted design decisions only after owner acknowledgement.

### R-01 — Release trust root: offline root + signed online trust bundle

**Recommended default:** Use a two-tier model. Keep one offline root signing authority for trust-bundle authorization and recovery. Use a separate online Release Approval signing key under a dedicated release authority identity for day-to-day RAS signing. The Installer ships with an independently pinned offline-root public-key fingerprint; it verifies a signed trust bundle before accepting release keys or policy keys. The offline root MUST NOT sign routine release approvals or installation Receipts.

- Root custody: encrypted offline backup copies, two-person authorization for root signing/recovery, documented custody/recovery log, and tested restore procedure. Two distinct authorized custodians are the recommended minimum; actual people, locations, physical media and quorum process remain owner decisions.
- Trust bundle: versioned, canonical and root-signed; contains purpose-bound public keys, status, validity, predecessor/successor, revocation metadata, and monotonically increasing trust-bundle sequence.
- Bootstrap: embed only the root public key/fingerprint in Installer/Writer trust bootstrap through a separately reviewed source change. Never bootstrap trust by downloading a key and trusting the fingerprint from the same channel.
- Root rotation: publish a root-signed bundle authorizing the successor root; verify through the pre-pinned old root and an independent owner-controlled fingerprint ceremony before transition. Preserve historical public material.
- If custody quorum or trust-bundle sequence cannot be verified, the affected installation is BLOCKED.

**Why:** This separates offline recovery authority from routine release signing and avoids relying on an online cloud account as the sole root of trust.

### R-02 — Key custody and purpose matrix

**Recommended default:** Keep four distinct cryptographic purposes and identities: (a) offline Trust Root, (b) Release Approval signer, (c) Installation Receipt signer, and (d) existing Writer Manifest signer. Default to non-exportable hardware/service-managed asymmetric keys for online signers only after the selected provider demonstrates compatible pure-Ed25519 semantics. Otherwise evaluate an isolated signing host/HSM only after a separate threat review. Private key bytes MUST NOT be stored in the Python package, environment variables, Windows Credential Manager, source repository, or local SQLite.

| Purpose | Identity | Permission | Denied permission |
|---|---|---|---|
| Trust Root | Offline ceremony identity | Sign trust bundles / emergency root transition | Routine online service signing |
| Release Approval | Release authority identity | Sign RAS only | Receipt or Manifest signing; key administration |
| Installation Receipt | Installer workload identity | Sign IR only after measured install evidence | Release approval, Manifest signing, trust-root administration |
| Writer Manifest | Writer workload identity | Sign existing Writer Manifest only | Release/Receipt signing and key administration |
| Verifier | Installer/Writer read-only identity | Read public trust metadata and verify | Any signing or key-admin operation |

- Key IDs are immutable and purpose-scoped; never reuse an ID after revoke/retire.
- Provisioning/admin identity is separate from signing workload identities.
- Rotation: create successor, verify fingerprint out of band, publish signed trust bundle with bounded overlap, switch issuer, then retire predecessor. Retain old public keys and signature audit metadata for historical verification.
- Revocation: reject new RAS/IR immediately for a revoked key. For installed artifacts, default to BLOCK on a revoked Receipt key until a replacement Receipt or explicit incident disposition is issued; no silent grandfathering.
- Compromise-time semantics, emergency revocation authority and root recovery quorum are mandatory before production activation.

**Algorithm recommendation:** Keep the provider-neutral Ed25519 verifier interface for now. Existing Provider documentation describes AWS KMS Ed25519 RAW signing, but AWS KMS is not selected or approved. A candidate provider must pass known-answer tests for exact canonical bytes, signature compatibility, key spec/algorithm, region support and maximum payload size. No Ed25519ph/prehash substitution.

### R-03 — Receipt v2 and v1 coexistence

**Recommended default:** Freeze v1 as an immutable preparation/provenance Receipt. Do not add installation claims to v1 and do not let v1 satisfy the production installed-provider gate. Introduce a separate `n2e.installation-receipt.v2` for actual installation attestations.

Receipt v2 MUST bind at least:
- RAS canonical payload digest, approval_id, release_sequence, release issuer and trust-bundle sequence;
- exact Wheel filename, byte size, SHA-256, package name/version and dependency-lock digest;
- source revision, build identity and build provenance digest;
- policy ID/revision/digest and exact Entry Point tuple;
- installation_id, non-secret target_id, target-context digest, Python implementation/version/ABI/platform;
- installer/toolchain digest and transaction ID;
- installed inventory schema/digest/file count/total bytes and inventory generation time;
- install_sequence scoped to installation_id + target_id;
- issued_at, not_before, expires_at, Receipt issuer_id, Receipt key ID, algorithm and signature.

Canonicalization recommendation: UTF-8 JSON, sorted keys, compact separators, no floats, no NaN/Infinity, duplicate object keys rejected by parser, exact schema allowlist and version; signature covers canonical payload bytes only. The inventory itself is canonicalized and hashed before its digest is placed in the Receipt.

**Schema gap — mandatory before freeze:** the current proposal Receipt v2 JSON Schema is only a minimal structural skeleton. It does not carry every field listed above (including trust-bundle sequence, source/build, toolchain digest, validity interval, installer transaction, inventory generation time and full target constraints). Its `$id` still uses the placeholder `schemas.example.invalid`. Keep it as a proposal until the owner approves a schema namespace and the full field set is aligned.

**Writer verification order:** strict schema/canonicalization → trust bundle/root sequence → Receipt purpose/key status and signature → RAS signature/reference and release sequence → policy and target context → atomic install-sequence compare-and-set → independent installed-file inventory → distribution metadata/Entry Point equality → only then EntryPoint.load() → interface and challenge-response. A failed inventory check MUST NOT import or execute the Provider.

Coexistence: existing v1 consumers keep their current v1 verifier and semantics during a controlled migration. A production target must select one explicit policy: v1 may be accepted only as historical/preparation evidence, never as installed-artifact assurance; v2 is required for the new production install gate. No fallback from failed v2 to v1.

### R-04 — Installed artifact integrity and Windows target

**Recommended default:** Measure the complete distribution-owned file set installed from the approved Wheel, then compare it independently at Writer startup before import. The Wheel digest alone does not prove the imported files.

- Installation root must be an explicitly configured, dedicated Python environment. Prefer a versioned/isolated environment or dedicated venv with restrictive ACLs and controlled interpreter path; avoid shared mutable global site-packages. Exact installation technology remains open pending Windows validation.
- Inventory v1 contains regular files only; reject symlinks, junctions, reparse points, alternate data streams, UNC/drive escape, path traversal, case-fold collisions, device names and normalized path duplicates.
- Normalize relative paths to `/`, reject absolute paths and `..`, sort by normalized UTF-8 byte sequence, include file size and SHA-256, and include package-owned `.dist-info` files and Entry Point metadata. Define exclusions only through a signed policy; no implicit ignores for RECORD, direct_url.json, .pyc, or generated files.
- Inventory only the exact files owned by the target distribution; define collision ownership and reject another distribution overwriting those paths. Runtime verification hashes actual bytes rather than trusting RECORD values.
- Protect install root ACLs: only Installer/admin principal can write during install; Writer runtime can read but not write. Re-check file identity and content immediately before import. If same-user malicious replacement cannot be ruled out, fail the threat model or use a stronger OS isolation boundary.
- Reduce TOCTOU risk by verifying/loading from an immutable or versioned install directory, switching an atomic pointer only after verification, and ensuring Writer imports from that exact directory. Do not allow mutable paths or sys.path injection between inventory verification and EntryPoint.load().
- Receipt is signed only after post-install inventory completes. If files cannot be enumerated or hashed, the state is INDETERMINATE and Writer blocks.

### Approval boundaries

These defaults may be adopted as design recommendations, but they do not approve production provisioning. Before creating any key/resource, the owner must separately approve actual root custodian arrangement, provider/region, identity principal, IAM policy, storage backend/retention, Windows install target and recovery process. Until then, all production gates remain BLOCKED.


## 15. Receipt v2 semantic verification companion

See `01_Docs/N2E_RECEIPT_V2_VERIFICATION_CONTRACT_v0.1.md` for canonicalization, cross-field invariants, pre-load Writer verification order, Windows inventory rules, storage/replay semantics and remaining schema gaps.
