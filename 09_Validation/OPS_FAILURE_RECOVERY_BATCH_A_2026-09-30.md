# Ops Failure / Recovery Batch A — PASS

Date: 2026-09-30
Authoritative run: 20260930_112200_failure_recovery
Scope: OFFLINE_SAFE_PROCESS_AND_PORT_FAILURE_RECOVERY
Verdict: PASS

## Purpose

Validate fail-closed process identity, port-conflict handling and manual
operator recovery against the confirmed v0.1 read-only Production baseline.

This batch does not automate login, recovery, execution or orders.
REST credentials are not required and must be absent.
## Runtime scenarios

1. STALE_PID_CLEANUP — PASS
   - stale Adapter PID record detected
   - stop path removed only the stale record
   - no unrelated process termination

2. PID_MISMATCH_REFUSAL — PASS
   - dummy process intentionally referenced by Consumer PID record
   - identity verification returned PID_MISMATCH
   - stop operation refused termination
   - dummy process remained alive until explicit test cleanup
3. UNMANAGED_PORT_CONFLICT — PASS
   - localhost Adapter port occupied by unmanaged dummy listener
   - startup refused before managed Adapter/Consumer start
   - observed error:
     Adapter localhost port is already in use by an unmanaged process

4. CONSUMER_CRASH_MANUAL_RESTART — PASS
   - managed Consumer force-stopped
   - state became STALE_PID
   - manual start removed stale record and created a new Consumer PID
   - Adapter PID remained unchanged

5. ADAPTER_CRASH_MANUAL_RESTART — PASS
   - managed Adapter force-stopped
   - state became STALE_PID
   - manual start created a new Adapter PID with -NoLoginRequest
   - Consumer PID remained unchanged
Final state after the authoritative run:

- Gateway: STOPPED
- Adapter: NOT_STARTED
- Consumer: NOT_STARTED
- localhost ports 18765/18766: not left listening
- ExecutionEnabled: false
- OrdersAuthorized: false
- Automatic recovery: disabled
- REST credentials: not required / not persisted

An earlier exploratory run also failed closed, but the dummy listener did not
accept repeated connections and the Adapter process itself exited on bind.
The harness was tightened and rerun; the authoritative run above verifies
the intended pre-start unmanaged-port guard directly.
## Deterministic data-path failure checks

Focused regression: 15 PASS.

Covered evidence includes:

- REST HTTP 503 -> 200 recovery-counter reset
- REST timeout behavior through FakeRestTransport
- SQLite write failure visibility
- Raw storage-pipeline failure visibility
- runtime_metrics transient replace retry
- runtime_metrics persistent failure isolation and later recovery
- realtime reconnect / reset-required behavior
- Failure/Recovery harness safety and fail-closed invariants

No retry/backoff policy was enabled.
## Regression

- focused Failure/Recovery regression: 15 PASS
- full Gateway regression: 221 PASS
- known warning: 1 Starlette/httpx deprecation warning
- git diff check: required before commit
- frozen Normalizer / DQ / Snapshot / Adapter contracts: unchanged

## Decision

Failure / Recovery Batch A is accepted.

This proves the current manual operating model can detect and safely recover
from core local process/identity/port failures without automatic recovery.
It also preserves deterministic visibility for REST/storage/realtime failure
paths in offline regression.
## Remaining gates

Do not mark all recovery work complete yet.

Still required:

1. next-day clean restart / manual OpenAPI login evidence
2. controlled real OpenAPI disconnect/reconnect evidence when practical
3. remaining Ops Hardening: retention, start/stop, monitoring and security
4. separate market-event classification tests for circuit breaker, sidecar,
   VI, trading halt, auction/session transitions

Market control events are not system failures and must not be classified as
Gateway process/data-path faults.

Automatic recovery remains disabled until later hardening evidence justifies
a narrowly scoped policy.
