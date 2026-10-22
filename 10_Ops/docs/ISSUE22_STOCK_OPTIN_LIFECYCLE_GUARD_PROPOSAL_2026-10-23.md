# Issue #22 stock opt-in and lifecycle guard — implementation handoff (2026-10-23 KST)

## Scope and safety
Isolated branch: `draft/issue22-stock-optin-guard-20261023`. This is a proposed implementation only. Local PowerShell/Python tests have not been executed. No GitHub Actions, merge, main/config change, production broker request, Adapter/Consumer process control, or OCX launch was performed. PR #34 remains Draft.

## Prior evidence carried forward; not re-run
- Adapter health/status were previously HTTP 200. Top-level `RealtimeRegistered=true` represents the futures registration.
- Stock status previously reported `enabled=false`, `registered=false`, null registration result, no symbols and zero events.
- Consumer health/capabilities previously returned 200, but stock 005930 and KOSPI/KOSDAQ snapshot/bundle routes returned 404. Running Consumer OpenAPI did not include `/v1/diagnostics/market-ingest`.
- Main config blob remains the approved baseline: `b285cd9077bd4435a627eb8cdad07ad77c58c061`; `adapter.stock_symbols=[]`, `consumer.market_capture.enabled=false`, manual login, read-only, execution disabled, orders unauthorized.
- Shared lifecycle scripts are sensitive: `stop_gateway.ps1` can terminate managed processes after identity checks. Do not invoke lifecycle commands merely to add stock registration.

## New files/changes on this isolated branch
- `10_Ops/scripts/issue22_stock_probe_policy.ps1`: pure fail-closed policy helper for 005930/0D, <=60 sec, zero retries and all safety/checkpoint/process/consumer approval fields. It performs no HTTP or process control.
- `08_Tests/unit/ops/test_issue22_stock_probe_policy.py`: Windows PowerShell harness tests for policy success/fail-closed cases and static checks for state/guard integration.
- `10_Ops/scripts/shared_gateway_state.ps1`: read-only status output now separately queries `/stocks/realtime/status`, distinguishes stock status from futures `RealtimeRegistered`, reports checkpoint state CLEAR/ACTIVE/UNKNOWN, and recommends blocking lifecycle action when checkpoint is unknown or stock is missing. Runtime state file writes/logging were removed from this read-only reporting script.
- `10_Ops/scripts/shared_gateway_guard.ps1`: fails closed on missing/invalid checkpoint-state output and never treats stock subscription absence as evidence that a healthy shared Adapter should be restarted.
- `10_Ops/scripts/controlled_gateway_action.ps1`: rejects lifecycle actions for active/unknown checkpoint state and blocks attempts to restart/relogin a healthy shared Adapter even if `-OperatorApproved` is supplied.
- Main config is not changed. No stock symbols were enabled in config.

## Guard policy contract
- Only exact symbol `005930`, endpoint `0D`, duration 1–60 sec including cleanup, reconnect attempts 0.
- Required: execution/order flags false; checkpoint clear; Adapter identity verified; Consumer READY; downstream checkpoints verified; futures base ready; stock status available/registered/enabled and symbol list exactly 005930; explicit lifecycle approval.
- Any unknown state fails closed.
- This policy helper is deliberately not yet wired to perform a live probe. The generic Ops guard does not prove the stock registration or authorize a lifecycle restart just because the new stock state field exists.

## Critical design limits to verify locally
1. `shared_gateway_state.ps1` uses a read-only HTTP GET for the stock status and no longer writes the state JSON file; any consumer of that state-file side effect must be assessed before adoption.
2. Checkpoint schedule is the configured daily list. A local test must validate time-zone conversion, invalid/missing checkpoint data, and the exact boundary at the configured protected window.
3. The current generic restart workflow stops both Consumer and Adapter in the canonical script, so no live restart is permitted until the shared-consumer/checkpoint/rollback window is explicitly verified.
4. Static source tests do not prove the live endpoint schema, process identity, PowerShell syntax, or production behavior.
5. The pure policy helper's `OperatorApprovedLifecycle` argument represents a gate input, not a cryptographic authorization mechanism.

## One grouped local validation step — no live actions
Run the single block provided in the chat from `D:\\chatgpr\\AI-Kiwoom-Gateway` only if that checkout is the intended isolated clone/branch. The block is limited to:
- branch/HEAD and scoped worktree check;
- verifying main config safety hash/values without printing secrets;
- `git diff --check`;
- policy unit tests and existing stock launcher tests;
- static syntax-sensitive assertions and safety invariant checks.
It must not call `controlled_gateway_action.ps1 -Execute`, start/stop/restart/relogin Adapter or Consumer, perform any REST/WS call, run six-call market capture, or touch credential values. Existing primary checkout may have unrelated modifications; do not reset/clean it. Prefer a fresh isolated clone path if not already using this branch.

## Consumer snapshot 404 — next read-only diagnostic
- Keep the diagnostics-route 404 separate from stock/market snapshot 404s.
- Inspect the actual running Consumer checkout, sanitized logs, module source path, accepted/rejected event counts, cursor/sequence, errors, continuity/freshness and whether market capture DB arguments are absent.
- Do not restart after observing 404. Do not enable market capture in main config.
- The `ka90005/ka20001/ka10051 × KOSPI/KOSDAQ` six-request Production capture remains separately blocked pending explicit operator approval.

## Completion criteria
- [ ] Operator reports grouped local tests passing; no Actions used.
- [ ] PowerShell syntax and all policy/launcher tests pass on Windows.
- [ ] The status script's no-state-file-write behavior is reviewed for downstream compatibility.
- [ ] Process identity and both downstream consumers/checkpoint evidence are re-confirmed read-only.
- [ ] Live test is considered only after a separate, current maintenance authorization and verified canonical lifecycle gate; one 005930/0D attempt, zero retries, <=60 sec including confirmed REG/REMOVE acknowledgements.
- [ ] Consumer ingest acceptance/rejection/cursor/continuity/freshness and snapshot status independently proven.
- [ ] Separate approval and evidence for any six-request market REST capture.
- [ ] `execution_enabled=false`, `orders_authorized=false`; no main update, no PR merge, no Actions.
- [ ] Issue #22 open, PR #34 Draft until acceptance gates pass.

## Current disposition
Implementation proposal committed to isolated branch; local verification pending. Operational/live completion is NOT passed.
