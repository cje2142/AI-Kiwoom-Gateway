# N2-E Adversarial Verification Matrix v0.1

Status: design-only acceptance criteria; no production approval.

| ID | Layer | Attack / fault | Required assertion |
|---|---|---|---|
| INV-001 | Parser | Duplicate JSON keys | Reject before dict construction |
| INV-002 | Canonical | Floats, NaN, Infinity, unknown member | Reject |
| INV-003 | Inventory | Missing/extra/changed file | Reject; EntryPoint load count 0 |
| INV-004 | Inventory | Wrong path ordering/count/total bytes/digest | Reject |
| INV-005 | Inventory | Entry Point tuple mismatch | Reject; load count 0 |
| INV-006 | Path | traversal/UNC/drive/device/ADS/reserved name | Reject |
| INV-007 | Path | casefold or Unicode normalization collision | Reject |
| INV-008 | Filesystem | symlink/junction/reparse/hardlink escape | Reject by v1 default |
| ACL-001 | Windows ACL | broad inherited write on root/ancestor | Reject |
| ACL-002 | Windows ACL | Writer has MODIFY/WRITE_DAC/WRITE_OWNER | Reject |
| ACL-003 | Windows ACL | untrusted principal can rename parent | Reject |
| ACL-004 | Windows ACL | owner or DACL drift during transaction | Abort |
| TCT-001 | TOCTOU | file changes between hash and use | Detect/block before load |
| TCT-002 | TOCTOU | root swapped after verification | Detect/block |
| TCT-003 | TOCTOU | module path resolves outside immutable root | Reject |
| TB-001 | Trust bundle | invalid root signature/fingerprint | Reject |
| TB-002 | Trust bundle | sequence rollback/fork/duplicate | Reject |
| TB-003 | Trust bundle | expired bundle or suspended key | Reject |
| ROT-001 | Root rotation | old signature absent | Reject normal rotation |
| ROT-002 | Root rotation | new-root proof-of-possession absent | Reject |
| ROT-003 | Root rotation | recovery approvals fewer than quorum | Reject |
| KEY-001 | Lifecycle | purpose confusion/key reuse | Reject |
| KEY-002 | Lifecycle | revoked/suspended/not-yet-valid key | Reject |
| KEY-003 | Lifecycle | key ID reuse after retirement | Reject |
| REC-001 | Recovery | state rollback/loss/fork | BLOCKED pending reconciliation |
| REC-002 | Recovery | ambiguous Receipt store write | INDETERMINATE; exact byte readback |
| REC-003 | Recovery | root compromised | require independent recovery bootstrap |
| REC-004 | Recovery | clock rollback | BLOCK until time/state verified |
| REC-005 | Recovery | host ACL drift | stop load; new immutable install |
| RAS-001 | Release | Wheel digest/size differs | Reject |
| RAS-002 | Release | release sequence replay | Reject |
| IR-001 | Receipt | RAS/Receipt/target/inventory cross-binding differs | Reject |
| IR-002 | Receipt | v1 presented where v2 required | Reject; no fallback |
| IR-003 | Receipt | signature envelope confused with signed payload | Reject |
| CAS-001 | State | concurrent same-scope install | single CAS winner |
| CAS-002 | State | durable checkpoint restore behind known high-water mark | Reject |
| LOAD-001 | Runtime boundary | any pre-load gate fails | EntryPoint.load call count = 0 |
| LOAD-002 | Runtime boundary | all synthetic gates pass | exactly one load invocation |

## Required evidence rules
- Each negative test records observed state and asserts load counter zero.
- Every test binds to exact commit and schema digest.
- Windows-only cases are NOT RUN unless executed on a disposable Windows host with required capabilities.
- Property-based/fuzz tests supplement fixed adversarial regression fixtures.
- Signature tests use ephemeral synthetic keys only; never use real signing keys or service credentials.
