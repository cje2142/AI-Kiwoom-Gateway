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

## 7. Current proposal gaps

The current v2 schema covers the major groups but remains a proposal. Before freeze:
- decide whether signature metadata belongs inside or outside the signed payload and encode that boundary in one canonical schema;
- define RAS immutable object reference and trust-bundle schema;
- resolve duplicated toolchain digest semantics;
- define exact target context fields and canonical digest algorithm;
- define inventory file-record schema as a separately hashed artifact, not merely aggregate count/digest;
- choose a real schema namespace only after an owner-controlled domain/repository URI is approved;
- add explicit validation of cross-field time and digest relationships;
- specify how Writer reads inventory evidence and handles unavailable evidence.

`N2E_RECEIPT_V2_CONTRACT: PROPOSAL_NOT_PRODUCTION_APPROVED`
