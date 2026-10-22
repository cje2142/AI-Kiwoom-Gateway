# Issue #22 — Gateway normalization progress and minimum next steps (2026-10-22 KST)

## Evidence-based status
- Main HEAD remains `cc4d749c024caf7a659a876cbb8f28470c81b33b`. Official config blob `b285cd9077bd4435a627eb8cdad07ad77c58c061` keeps `consumer.market_capture.enabled=false`, `execution_enabled=false`, and `orders_authorized=false`.
- Issue #22 remains OPEN. Previously observed live Consumer PID 21216 on 127.0.0.1:18766 returned health 200, but KOSPI/KOSDAQ snapshot endpoints returned 404 and `/v1/diagnostics/market-ingest` was absent. These were prior operator observations and have not been revalidated by the latest local preflight.
- PR #28–#32 remain OPEN / Draft / unmerged. PR #32 head: `823cdf682762ff8685484a8753bb3a07ec328338`.
- PR #32 offline Windows validation at that exact head: `git diff --check=PASS`, focused pytest `57 passed, 1 warning in 1.42s`. This is synthetic/offline evidence only, not proof of live recovery.
- Designated source path `D:\chatgpr\AI-Kiwoom-Gateway`; local branch `tooling/safe-offline-local-validation-20261014`; HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`; worktree has 3,163 changed/untracked entries. Preserve all changes.
- Existing backup copy at `C:\Users\CJE\AppData\Local\AI-Kiwoom-Gateway-SafetyBackups\AI-Kiwoom-Gateway-before-PR32-20261022-190036-987-dd0e1e4d9722442fb9d84d33f8b92faf` is NOT certified. First hash pass stopped on a locked Consumer stderr log; resume verifier v1 had a manifest parsing bug; v2 has not yet been run. Do not delete/re-copy or treat as PASS.
- No Actions, main change, merge, official config mutation, Production feed execution, credential reads, DB/cursor access, or process restart performed.

## Phase progress
1. Diagnosis and code-contract definition: COMPLETE.
2. Synthetic ingestion tests and reason counters: IMPLEMENTED ON DRAFT PRs.
3. Bounded read-only persistent-feed candidate: IMPLEMENTED ON DRAFT PR #32.
4. Pinned isolated offline tests: PASS.
5. Local full backup verification: BLOCKED / UNVERIFIED.
6. Live Consumer KOSPI/KOSDAQ route restoration: NOT PROVEN.
7. Owner approval of data/token request budget, cadence, run window, monitoring owner, stale/error policy and separate maintenance window: OUTSTANDING.
8. Production acceptance and Issue #22 closure: BLOCKED.

## Minimum remaining sequence
1. Perform a single grouped, read-only local snapshot of source branch/HEAD/worktree count, existing backup existence and recent report status, live Consumer PID/command-line, and localhost-only health/snapshot HTTP status. Do not call provider endpoints, read secrets or databases, stop/restart services, or modify source/config.
2. Preserve the existing PR #32 pinned offline test result; rerun only if code/head changes or a test is required by the next patch.
3. Do not invoke the bounded feed or enable market_capture until explicit approved request/token budgets and live maintenance authorization exist.
4. After approved maintenance only: create/use dedicated feed DB, pass read-only freshness/integrity checks, start Consumer with explicit DB/cursor/max-age and verify both snapshot endpoints and rejection diagnostics.

Do not expand scope, edit main, merge PRs, run GitHub Actions, reset/clean/pull the primary checkout, or close Issue #22 before live acceptance succeeds.