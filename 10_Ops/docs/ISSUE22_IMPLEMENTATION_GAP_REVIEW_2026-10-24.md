# Issue #22 — Implementation Gap Review and Grouped Local Validation Plan (2026-10-24)

**Status: DESIGN / REVIEW ONLY — no implementation or Production operation is authorized by this document.**

Related policy candidate: PR #44, branch `docs/issue22-bounded-feed-operating-policy-20261024`.
Baseline frozen main SHA: `cc4d749c024caf7a659a876cbb8f28470c81b33b`.
Latest documented synthetic test evidence: PR #43 head `55957e3003fb1e764b4b313e47aaf344ebd4e669`, 38 passed / 1 Starlette TestClient deprecation warning. This evidence does not prove a persistent feed or the live Consumer GET path.

## 1. Decision summary

Do not add more isolated unit tests to the old writer/poller test chain without identifying a missing acceptance property. The next implementation candidate must address lifecycle and end-to-end synthetic acceptance as one bounded slice.

Recommended slice, subject to operator interview:
1. A reusable persistent synthetic feed DB across multiple capture cycles (synthetic fixtures only; no provider client).
2. One serialized writer and one durable sequence allocator tied to that database.
3. A durable session record and durable rolling-60-minute *market-data request-attempt ledger*, tested across process reconstruction/restart.
4. Single-writer ownership / duplicate-run prevention.
5. Read-only poller visibility only after commit, plus explicit startup cursor semantics and durable checkpoint behaviour where the current implementation supports it.
6. Per-endpoint status and fail-closed snapshot promotion; do not claim completeness when any required endpoint is missing, invalid, stale, or returns a failure code.
7. Stop/cancel/deadline behaviour, with terminal session evidence and payload-free reason counters.
8. Synthetic integration acceptance that exercises the entire lifecycle in one test fixture without using Kiwoom, OAuth, Production configuration, actual market services, or live databases.

If the existing interfaces cannot support any of these cleanly, document the smallest dependency/API change before touching implementation. Keep this design and subsequent code in a new, non-main branch with an open Draft PR.

## 2. Policy values carried forward from operator interview

- One capture pass every 10 minutes.
- Six market-data request attempts per pass: KOSPI/KOSDAQ × ka90005/ka20001/ka10051.
- At most six passes per 60-minute run; at most 36 attempted market-data requests in a rolling 60-minute window, counting failures.
- Maximum run duration: 60 minutes; no seventh pass at the 60-minute boundary.
- Allowed operating window: domestic regular equity-market session only; authoritative holiday/session boundaries are still unresolved.
- Incomplete cycle: stop after two consecutive incomplete cycles.
- Immediate stop: HTTP 429, authentication failure, or store/sequence write-lock failure. Never automatically retry the failed request or entire six-request batch.
- Freshness gate: received_at age <=300 seconds; stale/partial/invalid data fails closed.
- First validation must be synthetic/isolated only.
- Direct operator monitoring.
- No Production maintenance authorization.
- OAuth calls are counted/logged separately from market data, but **no numeric OAuth budget is set**. Production remains prohibited until that budget is separately set and approved.

## 3. Confirmed design conflict / decision needed

A 10-minute polling cadence cannot guarantee that a latest row remains within a strict 300-second freshness threshold until the next capture. Nominally, a row can be rejected as stale halfway through the interval. This is acceptable only if the consumer/API caller accepts an explicit unavailable/stale state during those windows. Do not silently increase max age or mark stale data fresh.

Recommended approach: preserve the operator-selected 300-second fail-closed threshold for the current design candidate; explicitly model and test stale/unavailable periods in synthetic tests. Do not solve availability by making the stale threshold greater than 300 seconds without a new operator decision.

## 4. Hard implementation gaps to close

### G1. Request budget durability and single-run ownership
Current policy is a target, not implementation proof. Add or design:
- atomic durable reservation/counting of every attempted market-data endpoint request before dispatch;
- time-window accounting that survives process restart and does not reset if the run restarts;
- failure closed if the ledger cannot be read/updated;
- one active producer lease/owner, preventing parallel runs from exceeding the global budget;
- exact boundary semantics for rolling 60 minutes, failed requests, timeouts, and process crashes.

Tests must prove that after six six-request passes have consumed 36 attempts in the rolling window, a subsequent request/pass is refused until budget naturally frees. Include restart and two-runner competition tests. Avoid using a naive per-process counter.

### G2. Session and storage lifecycle
- Reuse one dedicated synthetic DB across multiple passes; do not create a DB per pass.
- Exactly one serialized writer and a single allocator tied to the same DB.
- Continue persisted sequence allocation after close/reopen without collision.
- Mark normal termination CLOSED and abnormal recovery CRASHED when safely recordable; do not overwrite an already terminal session arbitrarily.
- Use short transactions and explicit WAL lock/busy behaviour.
- On storage, allocator, or persistence failure report that data was collected but not persisted only where that status is factually correct; never publish it as a complete persisted snapshot.
- Poller opens in read-only mode and cannot mutate Raw rows, allocator state, session metadata, or markers.

### G3. Snapshot quality and reason evidence
- Require all six expected market/endpoint combinations for a complete two-market pass.
- Keep provider return codes, source timestamps, received timestamps, hashes/sizes, lineage and context validation explicit.
- Incomplete/invalid/stale rows must not promote a complete snapshot.
- Counters use stable payload-free reason codes; never log payloads, tokens, secrets, authorization headers or account information.
- Historical shadow-run rejection count of 198 remains unexplained. Current boundary counters do not retrospectively reveal root causes. A later live/Shadow decision requires a separate diagnostic plan and cannot infer causes from aggregate totals.

### G4. Cursor and restart claims
- The earlier cursor test only confirms caller-supplied cursor behaviour, not durable checkpoint persistence.
- Decide where the Consumer's consumed cursor is persisted and what transactional guarantee prevents skip/replay after a crash.
- If durable cursor persistence is outside this slice, state that explicitly and do not advertise crash-safe resume.
- Test no uncommitted row visibility, commit visibility, reopen, crash between read/ingest/checkpoint, and duplicate delivery behaviour.

### G5. Calendar, scheduler, and process lifecycle
- Authoritative regular-market session, holidays, half-days, start/end and daylight/time-zone semantics must be specified before any scheduler is designed.
- A bounded 60-minute run is at most six scheduled passes at t=0, +10, +20, +30, +40, +50 minutes.
- No unbounded while-loop, background autorun, automatic retries, or auto-start service.
- Shutdown must be cooperative and bounded; do not force-kill processes or manipulate ports/PIDs as part of isolated validation.

## 5. Grouped local validation plan (do not run until operator authorizes local validation)

Prepare one PowerShell script for a fresh isolated clone/worktree only. Do not use the canonical checkout at `D:\\chatgpr\\AI-Kiwoom-Gateway` for writes. The script should:
1. Pin expected base SHA and reviewed feature head SHA; abort on any mismatch.
2. Refuse to use an existing validation directory; do not clean/delete it.
3. Clone/fetch into one new uniquely named path and check exact branch/head.
4. Capture frozen config/read-only safety flags without editing config.
5. Verify the intended changed-file scope; run `git diff --check`.
6. Run the focused existing suite plus the new integration/ledger/lifecycle synthetic tests once, using that clone's source path only:
   `python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py`
   Extend the explicit test command with the new synthetic integration test path only after its exact path is reviewed.
7. Assert no Production/real provider endpoints are called by tests; use stubs/fakes and temp-directory SQLite only.
8. Verify canonical checkout HEAD and status were not touched by this script; report status, exit code, test count, duration and warning text.
9. Never run GitHub Actions, provider requests, official Consumer/Adapter lifecycle actions, port/PID checks that manipulate state, or database/consumed-marker access.
10. Preserve test logs and any pre-existing files. Do not auto-delete the clone or its logs on pass/failure.

This plan is not yet a runnable script; it intentionally leaves expected implementation head and new-test paths unset until the implementation design is reviewed and a feature branch/PR exists.

## 6. Suggested staged approvals

Approval A — design/code implementation only:
- Approves creating/updating a new isolated feature branch and a Draft PR to implement the synthetic-only slice above.
- Does not approve local execution, provider requests, official configuration changes, service lifecycle, or merge.

Approval B — grouped local validation:
- Approves one operator-run PowerShell bundle in a fresh isolated clone using temporary synthetic SQLite only.
- No Production calls or real services/databases.

Approval C — one-time manually supervised Production probe:
- Not recommended yet. Only reconsider after OAuth budget, session calendar, durable budget ledger, producer lease, stale-state behaviour, diagnostic gap and isolated test evidence are complete.
- Would need its own explicit approval with exact run window, request/token limits, allowed endpoints, DB path, owner, stop/rollback plan and direct operator monitoring.

Approval D — live Consumer maintenance/config:
- Not approved. Separate later approval required; never inferred from Approvals A–C.

## 7. Current safety constraints

- Keep main at its baseline; do not modify/reset/clean/merge.
- Keep PRs #29/#30/#31/#41/#42/#43 and #44 Draft/open/unmerged unless separately approved.
- GitHub Actions prohibited.
- Official config remains `consumer.market_capture.enabled=false`, DB path empty, `execution_enabled=false`, `orders_authorized=false`.
- No Production provider requests; no secrets, real capture DB or consumed-marker access; no Consumer/Adapter start/stop/restart; no ports/PIDs changes.
- Issue #22 stays open until live Consumer GET returns current KOSPI and KOSDAQ snapshots with verified freshness, integrity, source sequence and diagnostics.

## 8. References

- Issue #22: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22
- Policy candidate PR #44: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/44
- Shared feed contract PR #29: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/29
- Rejection diagnostics PR #31: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/31
- Existing synthetic acceptance PRs #41/#42/#43.
