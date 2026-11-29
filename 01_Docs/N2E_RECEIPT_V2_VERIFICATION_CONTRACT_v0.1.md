# N2-E Receipt v2 Verification and Canonicalization Contract v0.1

Status: proposal; not production approved.

## 1. Scope

This companion contract makes the proposed `n2e.installation-receipt.v2` verification semantics explicit. It does not change the existing Receipt v1 implementation or schema. Receipt v1 remains preparation-only.

## 2. Canonical signed object

The signed bytes are the UTF-8 encoding of the canonical JSON payload object, excluding the outer signature envelope. Canonicalization rules:

- Reject duplicate object member names during parsing before conversion to a normal dictionary.
- Reject unknown properties; all objects use strict allowlists.
- Reject floating-point values, NaN and Infinity.
- Permit only JSON strings, integers, booleans where schema explicitly permits them, arrays and objects; no implicit type coercion.
- Serialize using deterministic key ordering, UTF-8, no insignificant whitespace and a single specified escaping policy.
- Normalize timestamps to UTC RFC 3339 with Z; reject timezone-naive timestamps.
- Digest values are lowercase hexadecimal SHA-256.
- Sign the exact canonical payload bytes using pure Ed25519. No prehash variant substitution.
- Signature envelope algorithm and key_id must match the signed key lifecycle record for the Receipt purpose. The envelope must not override signed payload claims.

## 3. Required receipt claims

The JSON Schema file is the structural shape. This semantic contract adds cross-field invariants that JSON Schema alone does not fully express:

1. issued_at <= validity.not_before < validity.expires_at.
2. transaction.started_at <= transaction.completed_at <= issued_at.
3. build.commit == source.revision unless a separately signed build provenance statement records a source-to-build mapping.
4. artifact.wheel_sha256 and artifact.wheel_size equal the signed RAS artifact values.
5. approval.ras_sha256 equals SHA-256 of canonical RAS payload bytes, not the envelope or a mutable URL.
6. approval.approval_id, release sequence and trust-bundle sequence equal the verified signed objects.
7. policy, source/build, package and Entry Point claims equal the signed RAS and exact deployment policy.
8. installation.target_context_sha256 equals the independently computed canonical target-context digest.
9. inventory.sha256 equals SHA-256 of canonical inventory bytes. Inventory schema, normalization version, file count, total bytes and Entry Point tuple agree with the Receipt.
10. transaction.toolchain_sha256 and installation.toolchain_sha256 must be equal; a future schema should remove this duplicate representation or define distinct meanings.
11. installation.install_sequence is monotonically advanced for compound scope (installation_id, target_id) using durable atomic compare-and-swap.
12. receipt_id is globally unique; an idempotent retry may return the exact prior envelope only if every byte matches.

## 4. Writer verification order

No import, module execution, or Entry Point loading may occur before these checks:

1. Strict duplicate-key parser and JSON Schema validation.
2. Canonicalization and Receipt signature envelope validation.
3. Trust bundle signature, root fingerprint pin, trust-bundle sequence and validity.
4. Receipt signing key purpose, status, validity interval and issuer identity.
5. Receipt Ed25519 signature over exact canonical payload bytes.
6. RAS retrieval from an authenticated immutable reference, strict validation, release key trust and signature verification.
7. RAS payload digest, approval ID, Wheel digest/size, source/build/lock/policy/Entry Point and target binding.
8. Monotonic trust-bundle, release and install sequence checks; commit acceptance with an atomic transaction at the approved point.
9. Target identity verification: deployment/environment/interpreter/version/ABI/platform/install-root ID.
10. Complete installed file inventory recomputation from actual filesystem bytes.
11. Exact inventory digest/count/bytes comparison, no missing/extra/changed file, no path escape/reparse points/case collisions.
12. Distribution Name/Version and exact Entry Point group/name/value verification.
13. Re-check critical file identity/content immediately before resolving the import path to limit TOCTOU.
14. Only now call EntryPoint.load(), instantiate Provider, validate signer interface and perform challenge-response.

Failure at any step means BLOCK. An inventory mismatch MUST NOT fall back to Receipt v1 or another unverified Provider.

## 5. Inventory canonicalization

Each entry is a distribution-owned file record with:
- normalized relative path (forward slash);
- file type fixed to regular for v1;
- size in bytes;
- SHA-256 of actual file bytes;
- executable/mode flags only where platform semantics are specified.

Rules:
- Reject absolute, UNC, drive-prefixed, parent-traversal, device, ADS, symlink, junction, reparse and case-fold-colliding paths.
- Sort by normalized UTF-8 byte sequence.
- Include package-owned .dist-info metadata and entry_points metadata.
- Do not trust RECORD as the expected hash source; it is checked as supplementary consistency evidence.
- Any exclusion must be enumerated in signed policy by exact path/pattern semantics; no implicit generated-file ignore list.
- Inventory is generated after install and independently recomputed by Writer before EntryPoint.load().

## 6. Storage and replay semantics

- Receipt object creation is conditional-create only. Existing object is accepted as idempotent only if full stored envelope bytes equal intended envelope.
- After ambiguous write outcome, read back exact object and compare byte-for-byte. Mismatch/missing/unavailable result is INDETERMINATE and blocks production acceptance.
- Keep signed Receipt, RAS, trust bundle version and inventory evidence under a separately approved retention policy.
- Release sequence scope is release channel + canonical package.
- Install sequence scope is installation_id + target_id.
- Trust bundle sequence scope is root identity.
- All sequences require durable atomic compare-and-swap. A restored/stale state must not roll back acceptance.


## 8. Payload/envelope separation and Inventory v1 normative wire format

The Receipt document is an envelope with exactly two top-level members: `payload` and `envelope`. The payload conforms to the Receipt v2 payload schema; the envelope contains only `algorithm`, `key_id`, and `value`. The RAS uses the same separation. The payload schema deliberately has no signature field. Signature bytes cover only canonical UTF-8 bytes of `payload`; envelope bytes are transport metadata and are not signed as payload claims. The verifier resolves the envelope key_id through the currently accepted Trust Bundle and requires its purpose to equal the object type.

The canonical inventory object is a separate immutable artifact conforming to `n2e_installed_inventory_v1.proposal.schema.json`. Receipt `inventory.sha256` is SHA-256 of the canonical complete inventory JSON bytes, excluding any storage wrapper. `file_count` and `total_bytes` equal the array length and sum of file sizes. The files array is sorted strictly by normalized path UTF-8 bytes; duplicate paths and casefold/NFC collisions reject. Inventory's embedded `generated_at` is UTC and bound to the installation transaction. Receipt points to the inventory using its digest and authenticated immutable object reference; the reference alone is never trusted.

### 8.1 Target context digest

Target context canonical payload fields: installation_id, target_id, install_root_id, Python implementation/version/ABI, platform, Windows OS build, filesystem identity, and deployment/environment identifiers from the existing deployment context. Use the same canonical JSON rules as above; target_context_sha256 is SHA-256 of those canonical bytes. No hostname, user name, account identifier, or secret is required as an identity substitute. Any field unavailable or inconsistent is BLOCK.

### 8.2 Toolchain digest semantics

The duplicated toolchain digest is defined as one identical value: SHA-256 of a canonical manifest of the Installer executable/build, Python runtime, pip/build backend and pinned offline install toolchain artifacts. Until the schema is revised, equality between `installation.toolchain_sha256` and `transaction.toolchain_sha256` is mandatory. Future schema version may remove one duplicate field; do not assign differing meanings to them.

## 9. Trust Bundle and Root Rotation semantics

Trust Bundle v1 canonical payload includes root_id, strictly increasing sequence, issued/not_before/expires times, previous bundle digest, purpose-bound keys and policy records. Root signature is an outer envelope and excluded from its signed payload. Bundle acceptance requires:
- bootstrap fingerprint matches a separately pinned root fingerprint;
- root key purpose is TRUST_ROOT and key id is not revoked/retired for the signing time;
- sequence is exactly the next accepted sequence or a specifically authorized gap-recovery with independently verified checkpoint; rollback and forks reject;
- previous_bundle_sha256 equals the last accepted bundle digest (except initial sequence 1);
- key ids, purposes and public fingerprints are unique; key operations are a subset of the role matrix; no key has multiple signing purposes;
- bundle validity interval is sane and all embedded key validity intervals are contained by bundle validity as policy requires.

Root rotation statement requires the old pinned root signature and new root proof-of-possession over the same canonical rotation payload. The new root fingerprint must also be independently delivered through owner-reviewed bootstrap. Normal rotation preserves the monotonic bundle sequence; recovery rotation additionally requires two distinct recovery approvals and a sequence floor no lower than the highest independently proven checkpoint. Never accept a replacement root solely because it appears in a bundle signed by the old root.

## 10. Windows ACL, immutable install and TOCTOU acceptance

- Install root is a dedicated versioned directory on the same volume as staging/publish. No in-place update.
- Explicit ACL allowlist: SYSTEM, Administrators and dedicated Installer identity have only the rights needed; Writer has read/execute; other principals have no write/modify/delete/WRITE_DAC/WRITE_OWNER. Untrusted principals cannot modify any ancestor or rename/delete the root.
- Installer verifies owner, DACL, inherited ACE state and parent ACL before staging, before publish, and during final verification. ACL drift aborts.
- Reject reparse points at every path component and file. File type v1 is regular only. Reject ADS, device namespace, UNC, drive-relative, reserved names, trailing dot/space aliases, hard-link escape, casefold and Unicode normalization collisions.
- Use exclusive staging creation, same-volume atomic rename and post-publish re-open/re-hash. No copy fallback.
- Writer must have no write access to install root, files or parents. Resolve a trusted Entry Point module to an exact inventory record under the canonical root.
- Hash via opened handles where supported; compare stable volume/file ID, size, and content before and after verification. Recheck critical file identity/content immediately before import.
- If the runtime cannot guarantee that the verified file identity is the file actually imported, block. A pathname hash alone is not sufficient proof against a concurrent replacement.
- Every negative test asserts EntryPoint.load call count is zero. ACL/reparse/ADS tests skipped due to host capability are NOT RUN, never PASS.

## 11. Key revocation and recovery semantics

- SUSPENDED blocks all new use pending review; REVOKED permanently blocks new signing; RETIRED blocks new signing but retains public material for historic verification.
- Compromise-time default: signatures at/after a proven compromise time are invalid. Earlier signatures remain historically verifiable only where independent trusted-time and immutable evidence prove their existence before compromise. Unknown compromise start blocks affected evidence.
- Root compromise blocks trust updates globally. Recovery requires an independently pinned recovery root/quorum, not self-signing through the compromised root.
- State rollback/loss/fork blocks the affected scope. Reconcile independent signed checkpoints and append-only evidence, then advance beyond the highest proven sequence under dual approval. If no safe high-water mark exists, remain BLOCKED.
- Ambiguous receipt persistence is INDETERMINATE until exact object bytes are read back. Never issue a different Receipt for the same transaction on a retry.
- Host compromise or ACL drift: stop Provider loading and reinstall to a new immutable versioned root after independent artifact validation; do not repair in place.

## 12. Verification test contract

See `N2E_ADVERSARIAL_VERIFICATION_MATRIX_v0.1.md` and `N2E_WINDOWS_INSTALLATION_SECURITY_TEST_CONTRACT_v0.1.md`. Mandatory test classes: parser duplicate keys, canonicalization, schema structure, inventory deterministic sorting/hash/counts, RAS/IR cross-binding, Trust Bundle chain/sequence, root rotation dual-signature and bootstrap, purpose-confusion, revocation time semantics, atomic CAS races, Receipt ambiguous write, Windows ACL inheritance/owner drift, reparse/ADS/device paths, TOCTOU replacement barriers, crash injection, and zero EntryPoint.load calls on all failure branches.

`N2E_RECEIPT_V2_CONTRACT: DESIGN_FROZEN_PROPOSAL_NOT_PRODUCTION_APPROVED`
