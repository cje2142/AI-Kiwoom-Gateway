# Issue #22 — Gateway normalization progress and minimal next steps (2026-10-22 KST)

## Current progress (evidence-based)
- Main remains `cc4d749c024caf7a659a876cbb8f28470c81b33b`; official config blob `b285cd9077bd4435a627eb8cdad07ad77c58c061` remains `consumer.market_capture.enabled=false`, `execution_enabled=false`, `orders_authorized=false`. Do not modify.
- Issue #22 remains OPEN. Live baseline from prior operator-run evidence: Consumer PID 21216 / 127.0.0.1:18766 health 200; both KOSPI/KOSDAQ snapshot routes return 404; diagnostic route is absent; process lacked `--market-capture-db`.
- PR #28–#32 remain OPEN / Draft / unmerged. #29 is contract/docs; #30 synthetic tests; #31 reason-specific ingestion counters; #32 bounded persistent read-only producer.
- Best current code evidence: PR #32 head `823cdf682762ff8685484a8753bb3a07ec328338`, offline Windows isolated tests: `57 passed, 1 warning`, `git diff --check=PASS`. This does not prove the running Consumer is repaired.
- Recent local safety scripts: initial designated-path check passed, but found 3,163 changed/untracked entries. Do not operate on that working tree except read-only observation.
- Backup attempt created an unverified copy at `C:\Users\CJE\AppData\Local\AI-Kiwoom-Gateway-SafetyBackups\AI-Kiwoom-Gateway-before-PR32-20261022-190036-987-dd0e1e4d9722442fb9d84d33f8b92faf`. Hash verification stopped at a live locked Consumer stderr log; follow-up verifier v1 then stopped on a JSON inventory parsing bug. Backup is not certified; do not delete, overwrite, or re-copy it blindly.
- PR #32 runner remains opt-in, not deployed and not an operational authorization. No GitHub Actions, live API calls, secrets, process restarts, main changes or merges.

## Status score (phase-based, not a false precision percentage)
- Diagnosis and current-state evidence: COMPLETE.
- Contract and synthetic test design: COMPLETE.
- Code-level bounded feed and reason counters: IMPLEMENTED IN DRAFT.
- Isolated offline tests at fixed PR #32 head: PASS.
- Designated worktree safe backup: BLOCKED / UNVERIFIED.
- Live Consumer data route restoration: NOT DONE / NOT PROVEN.
- Live read-only capture budget/owner/maintenance authorization: NOT APPROVED.
- Production enablement and acceptance: BLOCKED; Issue #22 must remain open.

## Minimum remaining sequence
1. Run one grouped, read-only local inventory that reports existing backup verification status and live Consumer's command line/health/snapshot status only; do not kill/restart services, request provider data, read secrets, open databases, or modify the source working tree.
2. Keep the PR #32 offline test evidence as-is; avoid repeating tests unless source head changes or a new code patch requires it.
3. Before any live repair, owner must explicitly set data-request/hour budget, token budget, interval, runtime/operating window, monitoring owner, stale/error handling and maintenance authorization. Until then, do not invoke the bounded runner or flip official config.
4. Only after a separately approved maintenance window: run the approved bounded feed into a dedicated DB and launch/reconfigure Consumer with its capture DB/cursor/age bound; verify KOSPI and KOSDAQ snapshots, freshness/integrity and rejection reasons. Do not close Issue #22 before this succeeds.

## Local safety note
Original source path: `D:\chatgpr\AI-Kiwoom-Gateway`, branch `tooling/safe-offline-local-validation-20261014`, HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`, dirty/untracked entry count reported as 3,163. Preserve all of it.
