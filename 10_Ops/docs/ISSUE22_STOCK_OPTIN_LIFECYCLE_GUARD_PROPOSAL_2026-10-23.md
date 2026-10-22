# AI-Kiwoom-Gateway grouped validation — stock guard Draft branch (2026-10-23 KST)

## Exact repository and local path
- GitHub repository: `cje2142/AI-Kiwoom-Gateway`
- Existing local path from prior handoffs: `D:\\chatgpr\\AI-Kiwoom-Gateway`
- Target branch for this batch: `draft/issue22-stock-optin-guard-20261023`
- Current work is isolated on that Draft branch. Do not apply to `main`.
- Desktop Commander reported the local device offline; local branch/working-tree state has not been independently verified in this session.

## Changes on Draft branch (not yet locally tested)
1. Added `10_Ops/scripts/issue22_stock_probe_policy.ps1`: pure policy helper, no HTTP/process side effects.
2. Added `08_Tests/unit/ops/test_issue22_stock_probe_policy.py`: PowerShell harness policy tests plus static assertions for Ops wiring/safety.
3. Updated `10_Ops/scripts/shared_gateway_state.ps1`: independently queries `/stocks/realtime/status`; reports checkpoint CLEAR/ACTIVE/UNKNOWN and stock status separately; no longer writes shared state JSON or Ops log.
4. Updated `10_Ops/scripts/shared_gateway_guard.ps1`: fail-closed if state/checkpoint data invalid; healthy shared session cannot be treated as a stock-subscription restart permission.
5. Updated `10_Ops/scripts/controlled_gateway_action.ps1`: lifecycle action is blocked for active/unknown checkpoint or healthy shared Adapter, even with `-OperatorApproved`.
6. Main config is unchanged: `adapter.stock_symbols=[]`, `consumer.market_capture.enabled=false`, manual interactive login, execution/orders disabled.

## Latest per-file blob pins at time of handoff
- `issue22_stock_probe_policy.ps1`: `3ee26f1a6a56ee8e616b780401e43541dc01ea94`
- `shared_gateway_state.ps1`: `f1c2be2ad43f5e82720ca963d6f954d7b7831b3c`
- `shared_gateway_guard.ps1`: `910a0be8e5205bb685a737c0b52169e756fff4e0`
- `controlled_gateway_action.ps1`: `6a0a6ed1b31c133a5b3b2b5cfc2afa1b96d8c6b4`
- `test_issue22_stock_probe_policy.py`: `5a64a4a0ba38574510808c2c65207f8534581fe7`
- Official Ops config baseline SHA/blob: `b285cd9077bd4435a627eb8cdad07ad77c58c061`

## Explicit caveats
- No PowerShell/Python test executed; no PASS claimed.
- The new policy helper is not wired to launch a live probe.
- Generic lifecycle action intentionally blocks restart on a healthy Adapter. Do not bypass it; current restart path can stop both Consumer and Adapter.
- `shared_gateway_state.ps1` no longer emits the state file/log side effect. Confirm consumers of that file before adopting this change; restore the side effect only if a controlled, reviewed compatibility design requires it.
- Need inspect Windows PowerShell syntax, checkpoint boundary/time-zone handling, existing `validate_local.ps1` side effects, and current branch/worktree before running local tests.
- Consumer stock/KOSPI/KOSDAQ snapshot 404 still unresolved. Missing diagnostics route is a separate issue.
- Six-request market REST capture requires separate explicit approval.
- No Actions, no merge, no main/config changes, no live registration, no Adapter/Consumer start/stop/restart, no credential/token output.

## Single local validation block
The chat's PowerShell block is the planned grouped test step. It should be run only after confirming the path actually has this branch/HEAD and no tracked local edits. It runs only Git metadata checks, hashes/safety checks, `git diff --check`, the new policy test, existing stock launcher tests and read-only local route/process provenance. It must never invoke the lifecycle action with `-Execute`, any stock live-test entrypoint, or market capture.

## Required evidence after local run
Capture only the sanitized summary containing:
- branch, HEAD and whether the expected Draft commit is present;
- official config hash and flags;
- `git diff --check` result;
- focused test counts/skips/failures and exit code;
- whether live processes/ports/broker APIs were untouched;
- observed, sanitized Consumer route status and source path (no tokens/credentials);
- any compatibility finding about the shared state file consumer.

## Completion state
Draft design and code changes committed on the branch; local validation pending. Issue #22 remains open; PR #34 remains Draft/open/unmerged. Live work remains blocked.
