# N2-E Release Trust Threat Model and Adversarial Test Matrix v0.1

- Status: DESIGN SUPPORTING ADR; not production approved
- Parent: N2-E Release Approval, Key Custody, and Installed Artifact Integrity Contract v0.1

## 1. Assets

- Release trust roots and public-key fingerprints
- Release Approval Statements and signed policies
- Exact Wheel bytes and dependency-lock/build provenance
- Installer process identity and staging/install directory
- Installation file inventory and Receipt
- Receipt and Writer Manifest signing keys
- Monotonic release/install sequence state
- Writer's installed Provider and Entry Point resolution
- Audit/evidence records

## 2. Trust boundaries

1. Source repository/build system → release authority
2. Release authority → RAS distribution channel → Installer
3. Artifact source/cache → staging directory → install target
4. Installer → Receipt signing authority → Receipt store
5. Receipt store/trust bundle/monotonic state → Writer startup verifier
6. Installed filesystem → Python import machinery → loaded Provider

Each boundary needs authentication, integrity, authorization, freshness and fail-closed semantics. A hash sent alongside an artifact over the same untrusted channel authenticates neither.

## 3. Threats and required negative tests

| ID | Attack/failure | Required control | Expected result |
|---|---|---|---|
| T01 | Replace Wheel after approval | Hash exact bytes at source, staged copy, install input and post-install | BLOCK before signer invocation |
| T02 | Change source while copy in progress | Stable file identity/re-read; staged digest comparison | BLOCK |
| T03 | Substitute RAS for another package/version | Signed package name/version/target/policy binding | BLOCK |
| T04 | Reuse old but correctly signed RAS | Durable release sequence / expiry / anti-rollback | BLOCK |
| T05 | Use Receipt key as Release key | Purpose-bound trust records and separate permissions | BLOCK |
| T06 | Use revoked or not-yet-valid key | Lifecycle status and half-open validity interval | BLOCK |
| T07 | Modify dependency lock after approval | Signed lock digest and closure verification | BLOCK |
| T08 | Dependency confusion / network substitution | Offline exact dependency closure or authenticated repository snapshot | BLOCK |
| T09 | Path traversal / UNC / drive / ADS | Windows path canonicalization and allowed-root enforcement | BLOCK |
| T10 | Symlink/reparse-point escape | Reject or explicitly constrain reparse points; verify resolved object identity | BLOCK |
| T11 | Case-fold collision on Windows | Case-insensitive canonical inventory collision detection | BLOCK |
| T12 | Extra or modified file in site-packages | Complete IAI compare before EntryPoint.load | BLOCK |
| T13 | RECORD or metadata forged | Treat installed metadata/RECORD as untrusted; compare to signed IAI | BLOCK |
| T14 | Receipt storage overwrite | Conditional create + exact read-after-write envelope equality | BLOCK |
| T15 | Ambiguous Receipt PUT timeout | Read exact key; accept only exact intended bytes; otherwise INDETERMINATE | BLOCK |
| T16 | Replay same install sequence concurrently | Atomic CAS / idempotency key | One winner; others BLOCK or exact idempotent replay |
| T17 | Restore stale sequence database | Rollback-resistant anchor and restore protocol | BLOCK |
| T18 | Compromise Writer Manifest key used for Receipt | Purpose-separated key identities and authorization | BLOCK |
| T19 | Malicious import occurs before verification | Verify Receipt and IAI before EntryPoint.load/import | No import attempt |
| T20 | Provider swapped between inventory and load | Protected install directory, file identity check, controlled interpreter/import path | BLOCK |
| T21 | Root key compromise | Root rotation/revocation and signed trust-bundle recovery | BLOCK pending recovery |
| T22 | Clock rollback or invalid clock | Trusted time policy plus monotonic state; reject invalid interval | BLOCK |
| T23 | Unknown schema/duplicate JSON key | Strict parser/canonicalization/version checks | BLOCK |
| T24 | Crash between install, Receipt and state update | Durable transaction journal and explicit INDETERMINATE recovery | No silent acceptance |
| T25 | Cleanup erases failure evidence | Evidence retention independent of runtime cleanup | Preserve evidence |

## 4. Required test layers

- Pure schema/canonicalization tests; no network or keys.
- Cryptographic known-answer tests with ephemeral test keys.
- Trust-purpose and lifecycle policy tests.
- Installer filesystem tests in disposable temp roots.
- Windows-specific path/ACL/reparse-point tests in a disposable sandbox.
- Inventory differential tests with missing/extra/modified files.
- Receipt idempotency/read-after-write tests using a fake object store.
- Monotonic-state concurrency and crash/restart tests using a synthetic backend.
- Writer pre-load ordering tests proving no EntryPoint.load occurs until every preceding gate succeeds.
- Adversarial fault injection for signing timeout, object-store timeout, stale state, partial extraction and abrupt termination.

## 5. Evidence rules

Every test report must name:
- exact commit SHA;
- Python/toolchain version;
- test command and scope;
- pass/fail counts;
- whether fake or real cryptographic/storage adapter was used;
- explicit no-production statement.

No GitHub Actions are required or authorized by this plan.
