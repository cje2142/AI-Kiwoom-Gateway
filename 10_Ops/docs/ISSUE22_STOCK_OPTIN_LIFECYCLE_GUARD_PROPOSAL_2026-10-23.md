# Issue #22 stock opt-in guard — final local batch handoff (2026-10-23 KST)

## Local repository and branch
- GitHub repository: `cje2142/AI-Kiwoom-Gateway`
- Expected local root: `D:\\chatgpr\\AI-Kiwoom-Gateway` (from previous project handoff).
- Work branch: `draft/issue22-stock-optin-guard-20261023`
- Current local checkout was not inspected: Desktop Commander device is offline. The PowerShell batch first verifies branch, scoped worktree and source pins and blocks if they do not match.
- The batch does not require a self-referential HEAD pin. It checks the expected branch, tracked-clean worktree, approved main-config Git blob and reviewed source file blobs. This avoids the validator changing its own required HEAD SHA each time it is updated.

## Changes on isolated Draft branch
- `10_Ops/scripts/issue22_stock_probe_policy.ps1`: pure fail-closed policy helper for `005930` / `0D` / 1–60 seconds / zero retries. It does not open network connections or control processes.
- `08_Tests/unit/ops/test_issue22_stock_probe_policy.py`: PowerShell policy harness cases plus static assertions for stock-vs-futures status, checkpoint handling, config safety and controlled lifecycle constraints.
- `10_Ops/scripts/shared_gateway_state.ps1`: separately reads `/stocks/realtime/status`, reports CLEAR/ACTIVE/UNKNOWN checkpoint state, keeps stock status distinct from futures `RealtimeRegistered`, and recommends blocking lifecycle actions when the checkpoint is unknown or stock registration is missing. Existing shared state JSON and Ops log outputs are preserved.
- `10_Ops/scripts/shared_gateway_guard.ps1`: fail-closed on missing/invalid state/checkpoint; a healthy shared session is not treated as a reason to restart for stock registration.
- `10_Ops/scripts/controlled_gateway_action.ps1`: blocks actions at active/unknown checkpoint and blocks healthy shared Adapter restart/relogin even when `-OperatorApproved` is set.
- `10_Ops/scripts/validate_issue22_stock_guard_offline.ps1`: grouped offline-only validator; it never invokes the Gateway lifecycle actions, live stock registration, broker REST/WebSocket calls or the six-request capture.
- Main config unchanged: `adapter.stock_symbols=[]`, `consumer.market_capture.enabled=false`, manual interactive login, read-only, execution/orders disabled.
- Tests have **not** been executed locally; no PASS is claimed.

## Approved safety contract
- Default stock symbol list remains empty.
- If an explicitly approved live test is considered later, it is restricted to one symbol `005930`, endpoint `0D`, 1–60 seconds total including cleanup, zero reconnect retries, and explicit verification of both registration and remove acknowledgements.
- No second Adapter/OCX and no ad hoc stop/restart.
- The generic Ops lifecycle path may stop both Consumer and Adapter. It must remain unused until the exact process identity, both downstream consumers, checkpoint window, manual login and rollback path have been verified and current maintenance authorization is recorded.
- Six real market REST requests (`ka90005/ka20001/ka10051 × KOSPI/KOSDAQ`) require separate explicit approval.

## One PowerShell batch
Run the block supplied in chat from the intended local repo. It performs:
1. Branch and tracked-worktree checks.
2. Official configuration safety values and Git blob check.
3. Reviewed source blob pin checks.
4. `git diff --check`.
5. The new policy test and existing stock launcher regression test.
6. Static guard source checks and read-only listener metadata; command lines and environment values are suppressed.

It must not call `controlled_gateway_action.ps1 -Execute`, `start_gateway.ps1`, `stop_gateway.ps1`, any live shadow entrypoint, or the market capture script. If the branch/worktree/source pins mismatch, fix the checkout safely in a separate step; do not reset/clean/stash/remove files to force a pass. The batch leaves untracked files in place.

## Read-only runtime diagnosis still needed
- Confirm actual running Consumer source/module provenance and sanitized logs.
- Distinguish missing `/v1/diagnostics/market-ingest` route from snapshot 404s.
- Collect accepted/rejected event counters, cursor/sequence, errors, continuity and freshness from diagnostics that actually exist.
- Do not restart because an endpoint is 404. Do not enable market capture.

## Completion gates
- [ ] User-run offline validator returns PASS with source pins matched and focused tests passing.
- [ ] PowerShell syntax/checkpoint boundary behavior confirmed on Windows.
- [ ] Runtime Consumer provenance/404 cause evidenced read-only.
- [ ] Shared consumer/checkpoint/lifecycle/rollback preflight is verified before considering any live change.
- [ ] Any future 005930/0D test is separately authorized and bounded, with REG and REMOVE acknowledgements.
- [ ] Any market REST capture remains separately approved.
- [ ] `execution_enabled=false`, `orders_authorized=false`; no main edits, no merge, no Actions.
- [ ] Issue #22 remains open and PR #34 remains Draft/open/unmerged until evidence proves resolution.

## Current status
Draft implementation and a one-shot offline validation block are recorded. The local execution result and Consumer 404 root cause remain pending.
