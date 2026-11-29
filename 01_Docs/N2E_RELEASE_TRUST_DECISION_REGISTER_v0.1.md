# N2-E Release Trust Decision Register v0.1

Status: DESIGN FROZEN AS MODEL RECOMMENDATION — OWNER ACCEPTANCE / PRODUCTION APPROVAL PENDING. The recommendations below are not evidence of deployed custody, infrastructure, or runtime readiness.

| ID | Decision | Frozen design recommendation | Production approval boundary |
|---|---|---|---|
| D-01 | Trust purpose separation | Distinct keys, identities and permissions for Trust Root, Release Approval, Installation Receipt and Writer Manifest; verifier is verify-only | Explicit owner approval and IAM proof |
| D-02 | Trust root custody | Offline root; independently pinned public fingerprint; monotonic root-signed Trust Bundle; two-person recovery quorum | Custodians and out-of-band recovery must be named/approved |
| D-03 | Release signing | Provider-neutral pure Ed25519 contract; separate Release Approval signer; exact algorithm KATs before provider selection | No cloud provider/region/key provisioning selected |
| D-04 | Receipt signing | Dedicated non-exportable Installation Receipt signing key and Installer identity | Platform/role and non-exportability evidence required |
| D-05 | Writer Manifest key | Preserve existing Writer Manifest key/contract; never reuse for RAS or Receipt | Existing custody and lifecycle must be evidenced |
| D-06 | RAS | Canonical signed payload, separate signature envelope, exact Wheel/source/build/lock/policy/Entry Point/target claims; immutable reference is by digest and verified object bytes | Immutable storage implementation remains unselected |
| D-07 | Installed inventory | Separate canonical file-record inventory; regular files only; include package metadata; hash actual bytes; reject path ambiguity and extras | Windows ACL/filesystem tests must pass on disposable host |
| D-08 | Receipt v2 | Payload and envelope are separate; Receipt v1 remains preparation-only and is never fallback; v2 binds RAS, Wheel, inventory, target, transaction and sequence | Cross-field verifier implementation and review required |
| D-09 | Monotonic state | Independent root bundle, release channel+package, and installation_id+target_id sequence scopes; durable atomic CAS | Backend and rollback-resistant recovery model unselected |
| D-10 | Dependency closure | Signed lock plus exact pre-staged artifacts; offline installation; no network resolver | Lock format and dependency closure policy need owner decision |
| D-11 | Windows target | Dedicated versioned immutable install root; restrictive explicit ACL; Writer read/execute only; atomic same-volume publish | Installer technology and host identity remain unselected |
| D-12 | Receipt/inventory store | Conditional immutable creation; exact read-after-write byte comparison; ambiguous results become INDETERMINATE | Storage provider, retention and recovery unselected |
| D-13 | Revocation | Stop new signing/installs immediately; compromise-time policy for historic signatures; unknown compromise start blocks affected evidence | Incident policy and trusted timestamp evidence required |
| D-14 | Retention | Preserve signed trust, RAS/Receipt, inventory and monotonic audit evidence independently of runtime cleanup | Retention period/archive destination owner decision required |
| D-15 | Recovery | BLOCKED on state rollback/loss/fork; preserve evidence; dual approval; reconcile above highest proven sequence; never auto-reset counters | Custodians, backend and recovery rehearsal require approval |

## Frozen cross-contract invariants
1. No key is reused across purposes; key_id and purpose are immutable and never reused.
2. Signed payload is distinct from its envelope. Envelope metadata is not part of canonical payload and cannot override payload claims.
3. Canonicalization rejects duplicate keys, unknown fields, floats/NaN/Infinity and timezone-naive timestamps; uses deterministic UTF-8 JSON and pure Ed25519.
4. Inventory path ordering is normalized UTF-8 bytewise; NFC is required; casefold and Unicode normalization collisions reject.
5. Inventory v1 records regular files only; all distribution-owned files including .dist-info are included. RECORD is supplementary, never the trust root.
6. Windows path traversal, UNC, drive/device namespace, ADS, reparse points, symlinks, junctions, hard-link escape and reserved-name aliases reject.
7. Target context binds installation_id, target_id, Python implementation/version, ABI, platform, OS build, filesystem identity and stable install_root_id.
8. Writer verifies Receipt, Trust Bundle, RAS, sequence, target and independently recomputed installed inventory before EntryPoint.load(). Any failure means load count zero.
9. Install directory is versioned and immutable after publish. Same-volume atomic rename only; no copy fallback. Writer has no write permissions on root, files or parents.
10. Separate monotonic sequence scopes: root trust bundle; release channel+canonical package; installation_id+target_id.
11. Unknown, stale, ambiguous, unavailable, mismatched or rolled-back state fails closed. No Receipt v1 fallback.
12. Revoked keys cannot sign; historical verification follows compromise-time evidence policy. Root rotation requires independently pinned bootstrap and new-root proof-of-possession.
13. Crash/ambiguous storage outcomes are INDETERMINATE; do not mint a differing second Receipt for the same transaction.
14. Windows ACL and privileged filesystem cases are NOT RUN until tested on a disposable Windows host; capability skips cannot be reported as PASS.

## Freeze boundaries and open operational approvals
- This freezes the proposed design contract, not production choices.
- No cloud vendor, region, account, KMS/HSM, IAM principal, bucket, table, identity provider, installer platform, recovery custodian, or production key has been selected or provisioned.
- No production API, service, process, database, credentials, operational filesystem or installer was accessed or changed.
- Design schemas are proposals under the URN namespace; a production schema namespace requires owner-controlled namespace approval.
- Implementation must be in a separate PR and remain offline/synthetic until explicit authorization for any later non-production integration.
- PR #154 synthetic local tests remain limited to the synthetic preparation prototype; they do not validate these new schema semantics or Windows security claims.
- Windows ACL/TOCTOU scenarios require real disposable Windows evidence; design text is not test execution evidence.

`N2E_DESIGN_FREEZE: MODEL_RECOMMENDATIONS_RECORDED; OWNER_AND_PRODUCTION_APPROVAL_PENDING`
