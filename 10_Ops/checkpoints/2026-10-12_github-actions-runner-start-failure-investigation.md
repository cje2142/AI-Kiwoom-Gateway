# GitHub Actions Runner-Start Failure Investigation — 2026-10-12

Status: **ROOT CAUSE UNRESOLVED / EVIDENCE BACKUP ONLY**

## Scope
Read-only investigation of repeated GitHub Actions failures affecting Gateway PR #7 and Futures PR #23. No runtime source, workflow definition, permissions, or execution behavior was changed by this investigation.

## Exact heads at investigation snapshot
- Gateway PR #7: `19c6530177f1e51c1b392134c5a250a8115d7d14`
- Futures PR #23: `0232817c7be1857af885b82097de938ee6b7ed5f`

PRs remain Draft/Open/Unmerged. This branch is a standalone backup and is not a PR branch.

## Gateway workflow evidence
Latest head `19c6530177f1e51c1b392134c5a250a8115d7d14`:
- [Consumer Bundle Interleaving Regression Run #24](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38206431263) failed.
- [Consumer Integration Regression Run #40](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38206431207) failed.
- Rerun attempt 2 for both runs also ended in failure.
- Both latest jobs show completed/failure with no step list or logs URL. Fetching job logs returned BlobNotFound (404), so the underlying runner error is not available through the connected GitHub endpoints.
- Historical runs on SHA `90cec8c05fffe190f0f388c82530c7d316677980` succeeded for both workflows. The subsequent transition to failure is abrupt; it does not by itself prove a code regression.

## Futures workflow evidence
Latest head `0232817c7be1857af885b82097de938ee6b7ed5f`:
- [Python CI Run #1364](https://github.com/cje2142/AI-Futures-Trading-Master/actions/runs/38206442203) failed.
- Rerun attempt 2 also failed.
- Both `compile-and-test` (Ubuntu) and `windows-host-preflight` (Windows) jobs ended in about two seconds with no steps or log URL. Fetching job logs returned BlobNotFound (404).
- Prior Run #1352 on SHA `cbf651722d35550f94dfcd61f6821890595690cf` succeeded, recording 619 tests passed in 0.81 seconds and Windows preflight success.
- Runs #1353–#1364 show the first failures beginning at SHA `a96723074edaccf027c0e427e1060b3e8805b90c` and then continuing on later commits. Both push and pull_request events are affected.

## Cross-repository analysis
- Failures affect separate workflows, both Ubuntu and Windows hosted runners, and both repositories.
- The Futures `.github/workflows/python-ci.yml` contents are identical on the PR head and its base branch; the observed failure does not correlate with a workflow-file diff.
- Gateway workflow files define their normal test jobs and steps, but the latest failed runs do not expose step execution or logs.
- The failure signature is consistent with a job-start/runner-provisioning or GitHub Actions execution-service problem, but **this is an inference, not a verified root cause**.
- A web check of the official [GitHub Status page](https://www.githubstatus.com/) surfaced historical October 1 and October 5 Actions incidents, but no evidence in the retrieved result that establishes an active incident matching these October 12 runs. Do not attribute this failure to a public outage without further evidence.
- Current evidence does not justify changing tests, source code, workflow configuration, or security permissions.

## Next diagnostic actions
1. In GitHub Actions UI, open one failed job from Run #1364 and one from Gateway Run #24; inspect annotations and the run attempt timeline for runner acquisition, account/billing, policy, or service errors that are not exposed by the connector.
2. Check repository/account Actions usage limits and policy through the authorized GitHub UI; do not change settings without a specific diagnosed cause and approval.
3. After a cause is identified or service stability is confirmed, run one controlled retry for the latest exact heads and verify the actual `head_sha`, step logs, and test totals.
4. If logs remain unavailable, keep CI marked **UNRESOLVED** and do not use historical green runs as proof of latest-head validation.
5. Resume the separate Gateway contract decision (immutable coherent bundle vs explicit component provenance) only after CI observability is restored.

## Safety invariants
- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Futures Shadow remains `DATA_BLOCKED`.
- No live Gateway/Adapter calls, orders, production keys, signing, deployment, restarts, host/scheduler/ACL changes, main writes, or PR merges.
