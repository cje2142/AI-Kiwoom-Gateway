# Issue #22 stock opt-in and lifecycle guard — proposal (2026-10-23 KST)

## Scope and safety
Proposal on isolated branch `draft/issue22-stock-optin-guard-20261023`. No main/config change, merge, Actions run, Production request, process action, or OCX start was performed. PR #34 remains separately Draft.

## Carried-forward evidence (not re-run)
- Post-market grouped evidence: Adapter /health and /status returned 200; top-level `RealtimeRegistered=true` is futures registration.
- `/stocks/realtime/status` returned `enabled=false`, `registered=false`, null registration return code, `symbols=[]`, zero stock events.
- Consumer health/capabilities returned 200, but stock `005930` and KOSPI/KOSDAQ snapshot/bundle endpoints returned 404; stock quality/features responses had no events and unknown continuity.
- Running Consumer OpenAPI omitted `/v1/diagnostics/market-ingest`. This explains that route's 404 but is not proven to explain snapshot 404.
- Main config has `adapter.stock_symbols=[]` and `consumer.market_capture.enabled=false`; keep both disabled/default-off. No live stream run is proven for the current shared Adapter.

## Design proposal
1. Keep main configuration immutable and stock symbols empty by default.
2. The future bounded probe option must accept exactly `005930`, endpoint exactly `0D`, total time 1–60 seconds including cleanup, and zero reconnect retries.
3. Show exact effective launch arguments in secret-free preflight; require explicit current maintenance approval; use only the canonical Ops lifecycle path. Never launch a second Adapter/OCX or kill an unmanaged process.
4. Preserve `openapi_login=MANUAL_INTERACTIVE`; no hidden login or credentials/tokens in logs.
5. Require `execution_enabled=false` and `orders_authorized=false` at config and runtime.

## Required fail-closed preflight
- Verify managed PID plus executable/command-line identity and endpoint mapping; PID mismatch, unmanaged listener, multiple candidates or unknown identity blocks.
- Read protected checkpoint schedule successfully and confirm no protected window is active. Active/unreadable/unknown means BLOCKED.
- Account for both downstream consumers: AI-Futures-Trading-Master and AI-Trading-Market-Master. Require checkpoint/state coordination evidence before lifecycle change.
- Verify Adapter base readiness separately from stock status: futures status is not stock status. Query stock status and require enabled/registered true, success return code, and symbols exactly `["005930"]`.
- Consumer READY does not prove stock/market snapshots are populated.
- A healthy shared Adapter with missing stock registration should report `STOCK_SUBSCRIPTION_MISSING` / `BLOCKED_NEEDS_APPROVED_LIFECYCLE_WINDOW`, not bypass the reusable-session guard. Do not restart a healthy shared Adapter just to add stock subscription without explicit maintenance approval and proven lifecycle window.
- Any future controlled restart requires downstream/checkpoint coordination, known exact process identity, rollback path, clear checkpoint window and manual interactive login. Reviewing scripts alone is not proof that they are safe to invoke against the current runtime.

## Offline acceptance cases to implement/test
1. Default empty/missing stock symbol list adds no `--stock-symbols`.
2. Futures `RealtimeRegistered=true` with stock registered=false fails stock readiness.
3. Probe path accepts only `005930`, `0D`, 1–60 seconds, zero retries.
4. Active/unreadable checkpoint, unknown PID identity, unready Consumer, or missing downstream checkpoint evidence blocks.
5. Read-only, localhost-only, auto-start off, execution/orders false, market capture off remain unchanged.
6. Subscription option does not independently trigger login; manual interactive login remains.
7. No network, provider, live processes, tokens, database or Actions in offline tests.

## Consumer 404 read-only diagnosis
Separate missing diagnostics route from missing snapshots. In the actual running checkout, inspect sanitized stdout/stderr/logs and any existing local-only bridge diagnostics for accepted/rejected counts, errors, cursor/sequence, continuity and freshness. Do not assume a route exists merely because an isolated branch defines it. Previous provenance was Consumer PID 21216, runner path under `D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\tools\\run_consumer_api.py`, HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`; recheck read-only before any future lifecycle proposal. Do not restart on the basis of a 404.

Six-request market capture (`ka90005/ka20001/ka10051 × KOSPI/KOSDAQ`) remains a separate approval gate. Do not run it as part of the stock probe.

## One grouped local run (after implementation is reviewed)
On a dedicated isolated checkout, verify branch/HEAD, scoped worktree, official config hash and safety flags; run `git diff --check`, focused policy/launcher pytest, static invariants, then read-only runtime provenance and route/data checks. Output sanitized PASS/FAIL/BLOCKED summary only. No production runner, no REST market capture, no process/port control.

## Completion gates
- [ ] Guard implementation and offline tests committed to isolated Draft branch.
- [ ] Operator-provided grouped test summary confirms source pins, diff check, focused tests and safety gates.
- [ ] Shared checkpoints/downstream consumer state and process identity verified.
- [ ] Any lifecycle change separately approved and executed through canonical Ops lifecycle only.
- [ ] If separately approved, single 005930/0D run finishes within 60 seconds, with REG and REMOVE acknowledgements.
- [ ] Consumer ingestion acceptance/rejection/errors/cursor/continuity/freshness and stock snapshot response independently verified.
- [ ] KOSPI/KOSDAQ independently verified; six-call REST capture explicitly approved and manifest reviewed.
- [ ] `execution_enabled=false`, `orders_authorized=false`; main untouched; no Actions/merge.
- [ ] Issue #22 remains open and PR #34 remains Draft until evidence meets gates.

## Current disposition
Design-only work. No new tests have been run by GitHub Actions or locally. Runtime probe BLOCKED pending the controlled lifecycle/checkpoint preflight. Market capture remains separately BLOCKED.