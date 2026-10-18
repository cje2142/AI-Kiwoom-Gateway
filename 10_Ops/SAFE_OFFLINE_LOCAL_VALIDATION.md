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

The `08_Tests/unit/ops/test_start_gateway_stock_symbols.py` file is part of this repository, and the SafeOffline runner executes it when present. If the file is absent from a checkout, the runner records the check as `SKIP` with `NOT_VERIFIED` in the details. The static contract check is a guardrail and does not replace behavioral PowerShell tests.

## Latest verified main-delivery tree — 2026-10-18

User-run Windows SafeOffline validation completed on the exact PR #16 candidate commit `3b999f69afe88f50685c07087da5138f8b8daa08` in the isolated worktree `D:\chatgpr\AI-Kiwoom-Gateway-main-delivery-verify-20261018`.

- Candidate parent / pre-merge `main`: `9e54f43635755af4313607a24f01db46265c1901`.
- Tested candidate HEAD: `3b999f69afe88f50685c07087da5138f8b8daa08`.
- PR #16 code-delivery squash merge commit (the `main` HEAD at that delivery checkpoint): `4fa7be5ba623c63dbc80773ba953090573d82a6d`.
- Candidate tree and post-merge `main` tree are identical: `7b701597bdf1b4e307e58750fe6818623d88660d`.
- Overall result: **PASS**, runner exit code `0`.
- Stock launcher tests: 27 passed.
- Focused stock regression: 5 passed.
- Full Python suite: 413 passed.
- Isolated Adapter win-x86 publish: PASS.
- Structural Adapter self-test: PASS; `execution_enabled=false`, `localhost_only=true`, `ocx_instantiated=false`.
- Branch/HEAD safety, clean tracked worktree, READ_ONLY config invariants, static stock opt-in contract, and both Git diff checks: PASS.
- Optional checks skipped: none.
- One non-blocking Starlette/httpx deprecation warning remains.
- Summary: `D:\chatgpr\AI-Kiwoom-Gateway-main-delivery-verify-20261018\runtime_data\validation\local-runner\20261018_123448_525_fa2e7ba638214c42a50552b600e29796\summary.md`; adjacent `results.json` contains per-check detail.

The runner intentionally blocks execution directly on `main`; validation was performed on an isolated non-main worktree at the candidate commit. The identical post-merge Git tree confirms the merged contents match that exact tested tree.

This is user-run Windows local evidence, not GitHub Actions/CI and not live Gateway/OCX validation. GitHub Actions was not used; live Gateway/Adapter/Consumer starts, Kiwoom login, OCX subscriptions, deployment, live market requests and orders were not performed. Actual live stock event freshness remains a separate acceptance gate requiring explicit authorization.

### Previous candidate evidence

An earlier SafeOffline run on PR #15 HEAD `290f1dbe292c430eb816b8d618d327d53e51247a` also passed. It is retained in the repository history as prior evidence; the PR #16 candidate tree record above is the latest verification relevant to the current `main`.
