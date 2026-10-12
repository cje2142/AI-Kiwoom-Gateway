# Live Futures Callback Validation Checkpoint — 2026-10-12

## Scope
Read-only operational checkpoint for the active-session Gateway validation. This records user-provided PowerShell output and a source review of the validator. It does not authorize lifecycle changes, orders, deployment, or strategy execution.

## Observed validation result
User ran:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_live_callback.ps1 -ObservationSeconds 60 -PollSeconds 2 -Json
```

Reported output:
- run_id: `20261012_091831_live_callback`
- requested observation seconds: 60
- poll seconds: 2
- poll_count: 1
- Gateway overall: `READY`
- server type: `PRODUCTION`
- front future: `A016C000` / `F 202612`
- realtime registered: true
- baseline sequence: 35250
- final sequence: 35253
- sequence advanced: true
- event counts: trade 1, orderbook 2, other 0
- overflow detected: false
- truncated: false
- verdict/reason: `PASS`
- execution_used: false
- raw_payload_persisted: false

## Source interpretation
Reviewed `10_Ops/scripts/validate_live_callback.ps1` on main (blob SHA `470417f2e0a5e74bc04c7178b6714d2e92166630`).
The loop exits early when both trade and orderbook counts are positive, sequence advanced beyond baseline, and no overflow/truncation was observed. Therefore `ObservationSeconds=60` is a maximum observation window, not a mandatory minimum. The reported `poll_count=1` and rapid completion are consistent with the implemented early-success condition; no script defect is inferred from those fields alone.

## What this proves / does not prove
- PASS supports that the validator observed sequence advancement plus at least one trade and one orderbook callback in its retrieved event delta.
- It does not prove that the Consumer has valid normalized events, fresh exchange event-time semantics, acceptable quality, or an analysis-ready complete bundle.
- It does not infer market activity from callback counts.
- Raw payload was not persisted, and no order execution occurred.

## Next read-only verification
Query Consumer endpoints and inspect returned payloads:
- `GET http://127.0.0.1:18766/v1/capabilities`
- `GET http://127.0.0.1:18766/v1/futures/A016C000/context`
- `GET http://127.0.0.1:18766/v1/quality/futures/A016C000`
- `GET http://127.0.0.1:18766/v1/bundle/futures/A016C000`

Do not treat HTTP 200 or Consumer `READY` alone as proof of complete readiness. Confirm required normalized trade and orderbook event types, timestamps/freshness evidence, quality findings, and bundle readiness/reasons. If fields are absent or unclear, preserve the uncertainty and keep the downstream decision blocked.

## Safety invariants
- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- No orders, Gateway restart/relogin, deployment, host/scheduler/ACL mutation, or PR merge.
- Gateway owns Adapter lifecycle; downstream projects must not restart or replace it.
