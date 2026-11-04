# Issue #22 — Gateway normalization progress and minimum next steps (2026-10-22 KST)

## Verified current status
- Main HEAD remains `cc4d749c024caf7a659a876cbb8f28470c81b33b`. Official config blob `b285cd9077bd4435a627eb8cdad07ad77c58c061` keeps `consumer.market_capture.enabled=false`, `execution_enabled=false`, and `orders_authorized=false`.
- Issue #22 remains OPEN; PRs #28–#32 remain OPEN / Draft / unmerged.
- PR #32 HEAD `823cdf682762ff8685484a8753bb3a07ec328338` has operator-run isolated offline evidence: `git diff --check=PASS`; three focused test modules `57 passed, 1 warning in 1.42s`. This is offline-only evidence, not proof of live recovery.
- Local designated source path `D:\chatgpr\AI-Kiwoom-Gateway`; branch `tooling/safe-offline-local-validation-20261014`; HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`; 3,163 changed/untracked entries. Preserve them.
- Existing backup copy at `C:\Users\CJE\AppData\Local\AI-Kiwoom-Gateway-SafetyBackups\AI-Kiwoom-Gateway-before-PR32-20261022-190036-987-dd0e1e4d9722442fb9d84d33f8b92faf` contains 24,170 files / 4,148,552,692 bytes but is NOT certified. First verification stopped at a live locked Consumer stderr file; resume verifier v1 mis-parsed the inventory; do not delete, overwrite, or treat as PASS.

## Latest live route evidence
- Run `40c49c7efaaa46b399a06dc9da8d262f`: Consumer PID 21216, health HTTP 200; KOSPI/KOSDAQ snapshots HTTP 404; `/v1/diagnostics/market-ingest` HTTP 404. Command line is `run_consumer_api.py --bind 127.0.0.1 --port 18766`, with no capture DB / max-age / sequence-cursor args.
- Run `00aa3b24b50a432096be492ac599d34a`: source branch/HEAD unchanged; 3,163 worktree entries remain; current source `consumer/app.py` has market snapshot route but no diagnostics route. Current-shell default import gives `ModuleNotFoundError`; forcing local source import resolves to `D:\chatgpr\AI-Kiwoom-Gateway\04_Core\src\ai_kiwoom_gateway`, which still lacks diagnostics. This probe cannot identify the module already loaded into PID 21216.
- Critical source comparison performed via GitHub:
  - `main` `consumer/app.py` blob `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1` includes `/v1/diagnostics/market-ingest`.
  - `main` `run_consumer_api.py` blob `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd` accepts `--market-capture-db`, `--market-capture-max-age-sec`, `--market-capture-start-after-sequence`.
  - The remote branch `tooling/safe-offline-local-validation-20261014` has older blobs: app `4d3882ea45c93bf0888ac24416f9be67ec889332` lacks diagnostics; runner `f1b35ee269d83d95a2d3e1d829c216e6ac716f52` lacks all three market-capture args.
  - PR #32 feature branch currently matches the main blobs for these two files. Therefore no new code feature is needed merely to add the route/CLI flags; the designated local checkout is on an older code line compared with the reviewed code.

## Working diagnosis
**High-confidence mismatch:** the local designated branch is an older baseline whose app lacks the diagnostic route and whose runner does not support persisted market capture arguments. The live PID command line also has no market-capture DB/cursor/freshness arguments. This explains the diagnostics 404 if the process uses that older source; exact already-loaded module origin has not been directly introspected. Missing capture configuration also means the current invocation does not configure the persisted-capture poller, so no market snapshots are built unless other market events arrive.

## Phase progress
1. Diagnosis and feed contract: COMPLETE.
2. Synthetic coverage and reason-specific counters: IMPLEMENTED ON Draft PRs #30–#31.
3. Bounded persistent read-only feed candidate: IMPLEMENTED ON Draft PR #32.
4. Pinned offline tests: PASS (57 passed, 1 warning).
5. Full backup integrity: BLOCKED / UNVERIFIED.
6. Live Consumer code/config/wiring: BLOCKED / NOT NORMALIZED.
7. Owner-approved request/token budgets, cadence, operating window, stale/error policy, monitoring owner and separate live-maintenance authorization: NOT PROVIDED.
8. Production acceptance and Issue #22 closure: BLOCKED.

## Minimal remaining work
1. Do not repeat the fixed-head tests unless source/head changes or the chosen deployment package needs a new test.
2. Preserve the dirty old local checkout. Do not copy PR code into it or switch/reset/clean it.
3. After explicit owner approval of request/token budget and a separate maintenance window, use a fresh isolated checkout of the reviewed PR #32 dependency chain, verify pins, and perform one grouped local stage/validation operation. Then, only in the approved window, start the bounded feed to a dedicated DB and launch/configure Consumer with explicit DB path, freshness bound and sequence cursor.
4. Check only the essential acceptance gates after deployment: diagnostics endpoint reports ingestion enabled; KOSPI and KOSDAQ snapshots HTTP 200; snapshot freshness/integrity passes; rejection/error counters are acceptable. Leave Issue #22 OPEN until these pass.

No provider calls, secret/DB reads, process actions, official config mutation, main edit, PR merge, or GitHub Actions occurred during the latest checks.

## Latest reviewed-stage verification — 2026-10-22 20:59 KST

Operator-run PowerShell v4 result:
- Run ID: `a9a54f68f0b04fe4aa92f7a6553aeb10`.
- Summary: `SUMMARY_STATUS=PASS`, `STAGING_STATUS=PASS`, `DIFF_CHECK=PASS`, `FAILED_CHECKS=`.
- Isolated stage: `D:\chatgpr\AI-Kiwoom-Gateway-issue22-reviewed-stage-20261022-204615-210c7ba9`.
- Stage branch / HEAD: `feat/issue22-bounded-persistent-market-feed-20261022` / `ee365ebf66ae0e0c0522aa1b988ec6bd920e537c`.
- Source branch / HEAD unchanged: `tooling/safe-offline-local-validation-20261014` / `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`; all-untracked-expanded worktree count remains 3,163.
- Stage started clean and remained clean. Seven pinned app/runner/feed/test/config blobs all matched. Diagnostics route and market-capture DB/max-age/sequence-cursor CLI arguments present. Official flags still `market_capture.enabled=false`, `execution_enabled=false`, `orders_authorized=false`.
- PR #31 base `ef438f7d939c1b1e7271ffc9342fa736c8b2789f` present; `git diff --check` exited 0.
- Pytest was intentionally not rerun: app, runner, feed, and test blob pins match prior isolated code/test run `57 passed, 1 warning`; the intervening change was docs-only whitespace cleanup.
- Local report: `C:\Users\CJE\AppData\Local\Temp\AI-Kiwoom-Gateway-PR32-StageV4-20261022-205904-a9a54f68\stage_validation_summary.json` and `stage_validation.log`.

## Interpretation / remaining release gate
Reviewed code is now staged and statically verified in isolation. This is **not live normalization**: the last live snapshot remains health 200 with KOSPI/KOSDAQ/diagnostics routes 404, and the active Consumer command has no persisted-capture DB/cursor/freshness args. The prior copied backup is still unverified. Before any live change, owner approval is required for data/token budgets, cadence, operating window, monitoring/error/stale-data policy, and a separate maintenance window. Do not enable config, start the feed, or restart/reconfigure Consumer until that approval exists. Issue #22 remains OPEN; PRs remain Draft/unmerged; main and official config remain untouched.
