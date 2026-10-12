# Actions-Free Work Plan and Evidence Backup — 2026-10-12

**Purpose:** Preserve the current cross-project state and identify safe useful work that does not consume GitHub Actions minutes.

## 1. Verified current state

- GitHub Free usage screenshot: Actions minutes **2,000 / 2,000 used**; storage **0.3 / 0.5 GB**; metered usage **$12.06**, included discounts **$12.06**, billable Actions **$0**, and no next payment due shown.
- Actions UI annotation on affected jobs says the job was not started because recent account payments failed or the spending limit needs to be increased. This does **not** prove a payment failed. The exhausted included minutes are confirmed; whether overage is blocked by payment/budget settings remains to be checked in Billing & licensing → Budgets and alerts / Payment information / Payment history.
- Gateway PR #7: Draft/Open/Unmerged, head `19c6530177f1e51c1b392134c5a250a8115d7d14`.
- Futures PR #23: Draft/Open/Unmerged, head `0232817c7be1857af885b82097de938ee6b7ed5f`.
- Gateway Actions runs #24 and #40 and Futures run #1364 have failed before meaningful job steps: reported jobs have empty step arrays and no usable logs. Treat these as **blocked at job start / no test verdict**, not as test-suite failures.
- Earlier Futures run #1352 passed 619 tests on older SHA `cbf651722d35550f94dfcd61f6821890595690cf`; that does not validate the current head.
- The Futures workflow has two jobs: Ubuntu compile + pytest (`08_Tests`) and Windows PowerShell host preflight. The latest branch workflow definition was statically inspected; it was not executed in this checkpoint.

## 2. Actions-free work performed in this checkpoint

1. Re-read the current Futures CI workflow and confirmed exactly what the two jobs would test, including Python compileall/pytest and Windows positive/negative host preflight.
2. Re-read the two Gateway regression workflow definitions. They run the targeted synthetic interleaving test and the full integration test directory, respectively.
3. Re-fetched latest affected job metadata in both repositories. All three inspected jobs expose no step evidence; the existing PR comments also record the fourth affected job and UI billing annotation.
4. Re-read the prior cross-project backup and CI triage checkpoint to avoid treating old passing runs as evidence for the current HEAD.
5. No Actions reruns, workflow dispatches, commits to either PR head, code changes, live calls, host changes, merges, or deployments were performed in this audit.

## 3. Work that can continue without GitHub Actions

### Safe now
- Read-only source and test review via GitHub API; map contract requirements to existing tests.
- Review PR diffs, workflow path filters, duplicate push/PR trigger exposure, pinned action versions, permissions, and concurrency settings.
- Draft test cases and contract decision notes on a dedicated backup branch excluded from workflow push filters.
- Inspect Actions UI annotations and Billing settings without changing them.
- Run local checks on the user's Windows PC, without GitHub Actions: Python compileall, pytest, PowerShell parser/preflight. Capture exact commands, exit codes, and logs. Existing known Windows-specific symlink/permission test failures must be reported separately from unrelated passing tests.
- Prepare a single controlled CI validation plan for after quota/billing access is restored.

### Defer until CI can run meaningfully
- Any PR-head commit or workflow edit intended to validate behavior. Pushes and pull-request events may start Actions and currently provide no usable test evidence.
- Claims that the current PR heads pass.
- Source changes to fix the job-start failure without a specific code/test failure.

### Not authorized
- Merge, write to `main`, deploy, use live Gateway/Adapter APIs, sign, place orders, restart/relogin, modify host/scheduler/ACL, or change the trading execution gates.

## 4. Recommended next large work unit

Perform a read-only contract-to-test audit for Gateway Consumer generation/snapshot-generation/as-of semantics and the Futures cross-gate fail-closed tests. Produce a requirement-to-test matrix with gaps, risk level, and proposed synthetic tests; save only on the backup branch. Separately, when the owner is ready, inspect Billing → Budgets and alerts, Payment information, and Payment history to determine whether the exhausted included quota can be supplemented or must wait for monthly reset.

## 5. Safety invariants

- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Futures Shadow remains `DATA_BLOCKED`.
- Both PRs remain Draft/Open/Unmerged.
- No live execution or production changes.
