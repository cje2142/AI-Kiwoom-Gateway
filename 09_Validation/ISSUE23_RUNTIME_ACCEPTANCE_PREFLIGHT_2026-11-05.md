# Issue #23 — Runtime Acceptance Preflight (2026-11-05)

Status: PREFLIGHT DESIGN ONLY / NO LIVE TR EXECUTED
Gateway PR #24: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/24
Futures PR #25: https://github.com/cje2142/AI-Futures-Trading-Master/pull/25
Canonical issue: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/23

## Purpose and boundary

This checklist prepares a controlled acceptance of the already logged-in shared Gateway session. It does not authorize a live TR by itself.

The candidate endpoint is the existing localhost route:
`GET /research/futures/history-probe?time_unit=1&time_search=HHMMSS&chart_time_unit=5`.

The route is opt-in and must already be enabled in the running Adapter. Do not start a second Adapter/OCX, log in again, restart, deploy a new binary, or change startup flags as part of preflight. If the probe is disabled or the endpoint is not present, stop and report; do not attempt lifecycle recovery.

The code path instantiates no OCX for `--self-test`; live probe calls require the existing Adapter's current `AxKHOpenAPI` instance and run via the UI thread. Synthetic self-test output is not evidence of live TR behavior.

## Non-invasive preflight only

1. Confirm operator has explicitly approved the live read-only research TR window and understands that the shared OCX session will be used.
2. Query only `GET http://127.0.0.1:18765/status`.
3. Require and record: `State=READY`, `Connected=true`, expected `ServerType=PRODUCTION`, `RealtimeRegistered=true`, and `ExecutionEnabled=false`. The current `/status` DTO does not expose `BindHost`, Adapter PID, or probe-in-flight state. Verify localhost binding from the running Adapter's startup/configuration evidence without restarting it; record PID from the existing process/ops evidence if available. Mark unavailable fields as NOT EXPOSED rather than assuming a value.
4. Confirm the research probe is enabled in the already-running Adapter. The current `/status` payload does not expose `ResearchHistoryProbe`; an HTTP response from the existing route distinguishes enabled/not-ready/disabled, but probing the route with a normal history request may issue real TRs. Do not use that as a harmless feature check. Use existing startup arguments/process evidence (`--research-history-probe`) or record NOT VERIFIED and stop. Do not infer enabled state from a 404 alone.
5. Current code serializes callers through `ResearchHistoryProbeBridge` but does not expose an in-flight status flag or reject a queued second caller. Therefore the existing `/status` endpoint cannot prove that no other history probe/TR is running. Before any approved TR, require operator-side confirmation from existing process/log evidence that no history probe or competing TR is active. Do not use a second caller as a test.
6. Check active Futures and Trading Market consumer checkpoints and protected-window policy before the TR. Do not restart/relogin or replace the Adapter.
7. For any later approved probe, use one test symbol and one target time, with `time_unit=1`, `time_search=<single target HHMMSS>`, `chart_time_unit=5`. No order/account endpoints.

## Controlled acceptance matrix (requires separate approval)

Do not run this matrix without a distinct explicit operator go-ahead after preflight.

### A. OPT50011 continuation
- Capture request parameters, return code/message, each page count, `sPrevNext`, total pages, and raw/unique/duplicate/conflict counts.
- Confirm first request `prevNext=0`; subsequent requests use `prevNext=2`; terminal response is accepted only when `sPrevNext=0`.
- Preserve raw row order; check exact target `호가시간` selection is unique.
- Do not interpret nonterminal `2` or a present target row as complete.

### B. OPT50029 continuation
- Keep actual chart interval explicit at `5`.
- Record per-page row count (never assume a page has 900 rows), continuation token, and count reconciliation.
- Confirm terminal `sPrevNext=0`, preserved row order, and exact target/close bar presence.
- Do not reinterpret the screenshot's 900-row per-query ceiling as an aggregate limit.

### C. Late callback quarantine
- Do not intentionally force an OCX timeout in the first operational acceptance unless separately approved.
- If an actual timeout naturally occurs, record request name, TR, screen, timestamp, caller result and late callback arrival details.
- Verify request gate remains quarantined and no later request changes inputs or starts until the original matching callback settles.
- If callback never arrives, leave gate quarantined; do not restart/relogin ad hoc. Escalate for an approved recovery window.

## Evidence record template

- Date/time (KST):
- Operator authorization reference:
- Adapter PID / branch-build identity (existing process/ops evidence only; otherwise NOT EXPOSED):
- Status snapshot (record fields actually returned by `/status`; do not infer omitted fields):
- Probe enabled (`--research-history-probe` startup evidence; otherwise NOT VERIFIED):
- Active consumer checkpoints / no competing TR evidence (operator/ops logs; otherwise NOT VERIFIED):
- Test symbol:
- Query parameters:
- OPT50011 page sequence and terminal token:
- OPT50029 page sequence and terminal token:
- Row/count reconciliation:
- Ordering observations:
- Exact target quote / bar:
- Callback identity and any late callback:
- Final outcome: PASS / FAIL / NOT RUN
- Stop reason / follow-up:

## Stop conditions

Stop immediately without retry if Gateway is not READY/connected, server type differs, realtime is not registered, execution is enabled, order authorization appears enabled, bind is not localhost, probe is disabled, another TR/probe is active, callback identity mismatches, continuation is unexpected, callback is missing/timed out, counts mismatch, duplicate conflict occurs, row ordering is unexpected, metadata is incomplete, or a protected downstream checkpoint is active without explicit operator acceptance.

No automatic retry, hidden queue, Adapter restart, OpenAPI+ relogin, deployment, task scheduler edit, or order action is part of this procedure.

## Current evidence

- Gateway x86 publish and runtime-free Adapter self-test passed at implementation head `e6cd7b8f01cf891dc914bc161f1530fa9ede3a63`.
- Futures PR #25 focused exact-head tests: `18 passed in 0.11s` at `4f8aa6a93f68de187f602d9f88661ef3f091b639`.
- No live TR, live Collector, login/restart, or deployed OCX callback test has been performed.
- Issue #23 remains OPEN. Both PRs remain Draft/Open/Unmerged.


## Code-observed observability limits (2026-11-05 review)

- `AdapterStatus` returned by `/status` is not confirmed to expose `BindHost`, Adapter PID, probe-enabled, or probe-in-flight state. Collect those from existing startup/process/ops evidence only; do not label them as `/status` fields.
- `ResearchHistoryProbeBridge` serializes the full probe with a semaphore but exposes no queue depth, in-flight status, cancellation, or acquisition timeout. Do not probe concurrently to infer this state.
- The `/research/futures/history-probe` endpoint is a GET that can invoke live TRs. It is not safe for a feature-discovery GET while the operator only authorized status preflight.
- The current result envelope reports aggregate counts and final continuation metadata. It does not expose a per-page audit trace in the public response. Do not claim page-by-page observability unless an existing local log supplies it.
- These are observability/documentation gaps, not proof that the current serial implementation failed. No code behavior was changed in this review.

## Offline PowerShell validation handoff (2026-11-05)

Current verified Gateway PR #24 head: `c4354cf261dd5b12d309cdb5fb1c3bc5c947b22c`.
Current verified Futures PR #25 head: `4f8aa6a93f68de187f602d9f88661ef3f091b639`.

The operator requested all remaining offline validation to be run locally through PowerShell, with each stage tested and recorded before proceeding. The handoff script must:
- use exact detached worktrees/checkouts at the two PR head SHAs;
- refuse to overwrite an existing validation directory or touch a dirty user worktree;
- execute Gateway Windows x86 Release self-contained publish and runtime-free `--self-test` only (must assert `ocx_instantiated=false`, `execution_enabled=false`, `localhost_only=true`);
- execute Futures focused Python 3.13 pytest only at exact PR #25 SHA (18 tests expected from recorded prior evidence);
- not start Gateway/OCX, query any localhost route, perform live TR, run Collector, write trading artifacts, change scheduler, login/relogin, deploy, or call order paths;
- save transcript, per-stage exit codes, exact SHA, clean-worktree result, and SHA256 manifest in a new timestamped output directory;
- stop at first failed stage and print a machine-readable final summary. No GitHub Actions.

Prior operator evidence exists for Gateway x86 publish/self-test at implementation source SHA `e6cd7b8f01cf891dc914bc161f1530fa9ede3a63` and Futures 18 focused tests at `4f8aa6a93f68de187f602d9f88661ef3f091b639`; the handoff run revalidates current PR HEAD SHA values above. These are offline only and do not prove deployed OCX behavior.

Live OCX acceptance remains separately gated by protected operating windows and a contemporaneous no-competing-TR check. Keep Issue #23 Open and both PRs Draft/Open/Unmerged.


## Operator PowerShell offline acceptance result (2026-11-05 14:16 KST)

Exact current paired PR heads:
- Gateway PR #24: `ccc1d6389679ddf3ae07217283abe9be21589a26`
- Futures PR #25: `e19b98ab8123fb00b956edf837593d2f505979e8`

Operator transcript: `Issue23_Offline_Validation_20261105_141642`.

Gateway:
- Windows x86 self-contained Release publish: PASS, exit 0.
- Runtime-free `--self-test`: PASS, exit 0.
- Assertions: pagination, request-gate quarantine, unique request names, `execution_enabled=false`, `localhost_only=true`, `ocx_instantiated=false`.
- Published EXE SHA256: `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`.

Futures:
- Python 3.13 focused test: `18 passed in 0.13s`, exit 0.
- Final exact SHA and clean isolated checkout: PASS.

Both isolated repositories finished at the requested SHAs and clean. No GitHub Actions, live TR, localhost route, OCX creation, Adapter lifecycle change, Collector, scheduler, trading artifact, login/relogin, deployment, or order call was performed.

Evidence caveat: the last standalone PowerShell `finally {}` was entered after the try block had already ended, and PowerShell reported it as an unrecognized command. The already captured build/self-test/pytest/final SHA results passed, but the final JSON summary write and clean Transcript closure are not evidenced. Do not mark those administrative outputs as complete.

## Code-path review — late callback and shared request gate (2026-11-05)

Reviewed at the Gateway PR source:
- The page collector's 15-second `WaitAsync` can return `request_timeout` to its caller.
- Each production page fetch is wrapped by `OcxRequestGate.RunAsync` around `CommRqDataUntilCallbackAsync`.
- The callback awaiter completes only on the matching `sRQName`, `sTrCode`, and screen number (or immediate request rejection). It unsubscribes in its own `finally`.
- If the outer page wait times out while the underlying callback task remains pending, the gate's awaited operation has not settled; the semaphore therefore remains held. The callback, if it eventually arrives and matches, settles the original task. If it never arrives, the gate remains quarantined. Unique request names prevent an unrelated later callback from being treated as the original page.
- This conclusion is source-level only, supplemented by the runtime-free synthetic self-test. It is not actual deployed OCX evidence.
- The full probe bridge serializes the two-TR probe but provides no in-flight/queue telemetry or gate acquisition timeout. The status endpoint alone cannot prove there is no competing history probe/TR.

## Remaining live acceptance gates — unchanged

1. Existing single Adapter process/session identity and healthy READY/Connected state.
2. Evidence of localhost-only binding and probe enabled using existing process/startup evidence; do not call the probe route merely to discover it.
3. Operator/ops evidence that no other history probe or competing TR is in flight.
4. OPT50011 actual continuation pages and terminal `sPrevNext=0`.
5. OPT50029 actual continuation pages and terminal `sPrevNext=0`.
6. Per-page sequence/count evidence, raw/unique/duplicate/conflict reconciliation, preserved source row order and exact target quote/bar.
7. Actual callback identity and late-callback behavior under the already-running OCX session.

Any live test requires its own explicit operator authorization and contemporaneous protected-window preflight. Do not restart/relogin, deploy, start a second Adapter, run a discovery probe, use Actions, or call order/account paths.
