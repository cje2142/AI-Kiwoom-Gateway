# N2-E Release Trust Decision Register v0.1

Status: OPEN — owner decisions required. Nothing here grants production approval.

| ID | Decision | Proposal | State | Owner evidence required |
|---|---|---|---|---|
| D-01 | Separate trust purposes | Release Approval, Installation Receipt, Writer Manifest use distinct keys/roles | PROPOSED | Explicit owner approval |
| D-02 | Release root custody | Offline root with signed trust bundle; operating model unresolved | OPEN | Custody/recovery decision |
| D-03 | Release signature provider/algorithm | Keep provider-neutral interface until compatibility and region tests are approved | OPEN | Algorithm/platform decision |
| D-04 | Receipt signing key custody | Separate non-exportable purpose-bound key, implementation platform unresolved | PROPOSED | Key authority/role decision |
| D-05 | Writer Manifest key | Preserve existing Gateway contract; do not reuse for release or Receipt | PROPOSED | Confirm compatibility |
| D-06 | Canonical RAS schema | Versioned canonical signed payload including Wheel/source/build/lock/policy/target | PROPOSED | Schema review |
| D-07 | Installed inventory schema | Complete normalized post-install file inventory signed through Receipt | PROPOSED | Windows path/filesystem review |
| D-08 | Receipt v2 | New installation-attestation schema; v1 stays preparation-only | PROPOSED | Compatibility review |
| D-09 | Monotonic state | Separate release_sequence and install_sequence with atomic CAS | OPEN | Durable backend/recovery decision |
| D-10 | Dependency closure | Signed lock + offline exact artifacts; resolver behavior fixed | OPEN | Lock/build model decision |
| D-11 | Windows install target | Exact interpreter/root identity, ACL, no path escape/reparse ambiguity | OPEN | Host/install policy decision |
| D-12 | Receipt store | Conditional immutable write, version retention, exact read-after-write | OPEN | Storage/retention decision |
| D-13 | Revocation semantics | New installs blocked immediately; existing install policy still open | OPEN | Incident/revocation decision |
| D-14 | Retention/archive | Evidence retained independently from runtime cleanup; archive destination unset | OPEN | Retention decision |
| D-15 | Recovery model | Crash/ambiguous write/state rollback produces INDETERMINATE and blocks acceptance | PROPOSED | Recovery runbook approval |

## Invariants (proposal)

- No production keys, cloud resource, IAM role, bucket, table, region, or account may be selected by implementation before owner approval.
- A Wheel hash alone is not release approval.
- Receipt v1 is preparation-only and cannot prove installation.
- The Writer must verify installed files before EntryPoint.load().
- A key's purpose is immutable and authorization is least privilege.
- Any unknown, ambiguous, stale or mismatched state fails closed.
- Local synthetic PASS does not authorize production use.

