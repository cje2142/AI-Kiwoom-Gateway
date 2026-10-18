# SafeOffline Local Validation

## Purpose

Run the Gateway's repeatable offline checks in one invocation on the Windows development PC. This is a local PowerShell runner, not GitHub Actions and not live Gateway validation.

## One-click run

From File Explorer, double-click:

**10_Ops\scripts\run_safe_offline_validation.cmd**

Or from PowerShell:

**powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_local.ps1 -Profile SafeOffline**

Run from a checked-out isolated non-main branch. The runner blocks if it detects tracked/staged changes, a detached HEAD, the main/master branch, or an unsafe Ops safety configuration. Untracked paths are listed and preserved; the runner never uses git clean, reset, stash, staging, commit, or push.

## What it runs

1. Git branch/HEAD and tracked worktree safety preflight.
2. Ops config safety invariant check (READ_ONLY, auto_start=false, execution_enabled=false, orders_authorized=false).
3. git diff --check and git diff --cached --check.
4. Static stock opt-in contract check: confirms default-empty `adapter.stock_symbols`, safety flags, launcher validation gates, conditional `--stock-symbols`, login-independence hooks, and localhost binding patterns. Then runs `08_Tests\unit\ops\test_start_gateway_stock_symbols.py` if present; otherwise the report explicitly records `NOT_VERIFIED` in the SKIP detail without generating or modifying a test.
5. Focused stock runtime ingestion and Windows adapter client tests.
6. Full Python suite under 08_Tests.
7. If dotnet is available, an isolated self-contained win-x86 Adapter publish to the timestamped run folder, followed by --self-test. Build intermediates and output are directed under the run folder rather than the Adapter's normal bin/obj output.

Independent checks continue after a test failure so the final report collects the failures together.

## Output

After branch, tracked-worktree, and Ops safety preflight passes, each run creates a unique folder under runtime_data\validation\local-runner\ using a millisecond timestamp plus a GUID. The folder is created without `-Force`; an existing run directory is never reused. A blocked preflight exits without creating a validation output folder. Successful runs contain per-command logs, results.json, summary.md, and (if publish is attempted) isolated Adapter output. runtime_data/ is git-ignored. Review summary.md first and inspect the named log for details.

Exit code:
- 0: all executed checks passed; skipped optional checks are called out in the report.
- 1: at least one executed check failed.
- 2: preflight blocked execution.

## Safety boundary

- No GitHub Actions are triggered.
- No Gateway/Adapter/Consumer process is started or restarted.
- No Kiwoom login, live OCX instantiation, stock realtime subscription, REST capture, or live market request is attempted.
- The Adapter --self-test is structural/synthetic only and should report ocx_instantiated=false.
- No DLL/EXE is deployed to the normal runtime output directory.
- Orders and execution remain disabled.
- This does not prove a live market-time OCX connection or end-to-end stock event freshness. That requires a separately approved live-session validation.

## Current test coverage

The `08_Tests/unit/ops/test_start_gateway_stock_symbols.py` file is included in this PR branch, and the SafeOffline runner executes it when present. If the file is absent from a checkout, the runner records the check as `SKIP` with `NOT_VERIFIED` in the details. The static contract check is a guardrail and does not replace behavioral PowerShell tests.

## Latest verified official stacked HEAD — 2026-10-18

User-run SafeOffline validation was repeated after the final PR #12/#13/#14/#15 restack in the isolated worktree `D:\chatgpr\AI-Kiwoom-Gateway-final-head-verify-20261018`.

- Exact official PR #15 HEAD tested: `290f1dbe292c430eb816b8d618d327d53e51247a`.
- Overall result: **PASS**, process exit code `0`.
- Stock launcher tests: 27 passed.
- Focused stock regression: 5 passed.
- Full Python suite: 413 passed.
- Isolated Adapter win-x86 publish: PASS.
- Structural Adapter self-test: PASS; `execution_enabled=false`, `localhost_only=true`, `ocx_instantiated=false`.
- Summary: `runtime_data/validation/local-runner/20261018_090136_073_29b1a2920f574d44aafcf3c0017074d9/summary.md`; detailed results are in the adjacent `results.json`.
- One non-blocking Starlette/httpx deprecation warning remains.
- This is user-run local evidence. GitHub Actions was not used; live Gateway/Adapter/Consumer start, Kiwoom login, OCX subscriptions, deployment and orders were not performed.
- Final official PR #15 HEAD now has an exact-head SafeOffline PASS record. The report is not a GitHub CI status, and does not prove live market-time OCX behavior.
