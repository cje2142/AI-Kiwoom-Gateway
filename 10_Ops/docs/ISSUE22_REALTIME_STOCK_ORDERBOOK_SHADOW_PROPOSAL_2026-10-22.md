# Issue #22 — isolated real-time stock orderbook Shadow probe (proposal)

Date: 2026-10-22 KST
Status: PROPOSED — offline design/tests only; live execution not authorized by this artifact.

## Purpose and boundary
The current Issue #22 work addresses persisted REST market snapshots and Consumer KOSPI/KOSDAQ snapshot 404. It does not by itself implement or prove live stock-orderbook delivery to the current Consumer. Keep this test separate from the REST capture producer.

The Gateway main branch already contains a WebSocket realtime transport and 0B/0D collector, REG/REMOVE packet builders, a 0D normalizer, fake transport, and synthetic tests. Project documentation records a prior bounded Production DIRECT_RUNTIME validation for symbol 005930 on 2026-09-28 (0D: 10 events; zero stale/future violations; max source-to-receive age 1.288 seconds). This historical evidence proves the code path worked during that specific capture, not that today’s current runtime is healthy or that Issue #22’s REST 404 is fixed.

## Safety constraints
- Design and synthetic/offline tests only until a separate explicit live-shadow authorization.
- No change to main, official Ops config, default runtime behavior or shared Adapter lifecycle.
- Keep consumer.market_capture.enabled=false, execution_enabled=false, orders_authorized=false.
- Reuse the current Gateway/OpenAPI+ session; never launch a second OCX/login or duplicate shared realtime registration.
- No account, order, amend or cancel routes; no strategy or order execution.
- No GitHub Actions.
- Never print tokens, credentials, account fields or raw payloads. Keep logs sanitized.
- This realtime probe is separate from the six-request REST snapshot budget; record any token issue/refresh separately and never assume it is free.
- Treat the existing realtime runner/runtime evidence as historical implementation/test evidence only; do not run the Production tool without a later, explicit invocation approval.

## Staged plan
### Stage A — offline source and contract verification
1. Pin current realtime collector, REG/REMOVE packet builders, WebSocket transport, 0D normalizer and tests.
2. Verify exact registration/callback/unsubscribe behavior from the existing source and official API contract. Do not invent payloads.
3. Confirm the isolated offline tests do not import/call the Production entrypoint or use live network/token dependencies.

### Stage B — synthetic acceptance
Use fake transport/callbacks only. Verify:
- well-formed 0D event for one symbol and normalizer behavior;
- login/registration errors, malformed/missing fields, wrong symbol/type and parser errors;
- callback timeout/no event within deadline, stale timestamps, duplicates and connection discontinuity;
- unsubscribe/close cleanup and no credential/raw-payload leakage.
A synthetic pass proves only deterministic handling, not current live readiness.

### Stage C — separate live shadow (not run by the offline script)
Proposed hard limits, still requiring separately explicit operator approval:
- Exactly one operator-selected symbol (suggested test symbol: 005930) and event type 0D only.
- Maximum elapsed runtime: 60 seconds.
- One registration attempt, no retry; no auto token refresh unless explicitly budgeted. Stop if a token call exceeds its approved cap.
- Stop immediately on API/transport error, rate limit, bad acknowledgment, no callback by the declared timeout, parser/quality failure, or shared-runtime health change.
- Always send the documented REMOVE for exactly the tested symbol/type and close only resources opened by this probe; record cleanup outcome.
- Do not restart Consumer/Adapter or login again. Defer if other child-project checkpoints are active/protected.
- This must be a separate, visibly explicit Production operation; running offline validation must never enable it.

## Acceptance gates
PASS only if subscription acknowledgment confirms symbol/type, a real callback is received within the deadline, the event normalizes and preserves symbol/type/source timestamp/receive time/available continuity metadata, the shared Gateway remains healthy, no duplicate registration is created, and REMOVE/cleanup succeeds. Record sanitized event counts, elapsed/latency summary, rejects/duplicates, source revision and limitations. A single callback is “connectivity smoke PASS,” not sustained reliability.

Any failed or unobservable hard gate = FAIL/BLOCKED. No automatic expansion from a PASS.

## Rollback and follow-up
On failure, send REMOVE/cleanup per supported API, preserve sanitized logs, leave default-off config unchanged and use the lowest-failed-layer recovery policy. Never restart Adapter unless separate approved maintenance identifies it as the lowest failed layer.

Issue #22 remains open until the separate REST snapshot/diagnostics 404 acceptance passes. A WebSocket smoke test does not replace or close that gate.
