# Issue #22 — isolated real-time stock orderbook Shadow probe (proposal)

Date: 2026-10-22 KST  
Status: PROPOSED — offline design/tests only; live execution not authorized by this artifact.

## Purpose and boundary

The existing Issue #22 work addresses persisted REST market snapshots and the Consumer KOSPI/KOSDAQ snapshot 404. It does not, by itself, implement or prove a real-time stock orderbook WebSocket subscription. Keep this probe separate from the REST capture producer and its request/token budget.

This proposal tests one explicitly selected stock symbol and only the Kiwoom real-time stock orderbook balance event type (commonly documented as `0D`). The exact subscription registration message, callback shape, fields and unsubscribe semantics must be verified against the project's already-approved API contract/current official Kiwoom documentation before implementation. If that exact contract or a compatible in-process hook is absent, report BLOCKED; do not invent message fields or start another OCX/session.

## Safety constraints

- Design and synthetic/offline tests only until a separate explicit live-shadow authorization.
- No change to `main`, official Ops config, default runtime behavior or shared adapter lifecycle.
- Keep `consumer.market_capture.enabled=false`, `execution_enabled=false`, `orders_authorized=false`.
- Reuse the existing Gateway/OpenAPI+ session; never launch a second OCX/login or duplicate the shared real-time registration.
- No account, order, amend or cancel routes. No trading decisions or order execution.
- No GitHub Actions.
- Never print tokens, credentials, account fields or raw sensitive payloads. Persist only a sanitized event summary and necessary payload hashes where approved.
- The initial probe is not part of the 6-request REST snapshot budget. Measure separately any token endpoint call and do not assume a WebSocket registration is cost-free under vendor quotas.

## Staged plan

### Stage A — offline contract and source inspection
1. Confirm the existing Gateway has an approved, in-process real-time subscription interface and its registration/callback/unsubscribe contracts.
2. Confirm the event type and stock symbol format from authoritative project/API source. If there is no supported hook, stop and document the missing implementation; do not create parallel production connectivity.
3. Keep the live probe disabled by default and expose no automatic startup or persistent scheduler.

### Stage B — synthetic acceptance
Use fake transport/callbacks only:
- valid registration acknowledgment and one well-formed `0D` event;
- no acknowledgment/no callback within the deadline;
- malformed/missing fields, wrong symbol/type, stale timestamp, duplicate event and sequence gap;
- callback parser exception and unsubscribe/cleanup failure;
- stop on first error; ensure event bodies/secrets are not logged.
A synthetic pass proves test behavior only, not live service readiness.

### Stage C — separately authorized live shadow (not invoked by the offline bundle)
Provisional limits to be approved explicitly:
- Exactly 1 explicitly selected symbol, real-time type `0D` only.
- Maximum elapsed runtime: 60 seconds.
- Maximum registration attempt: 1; no retries. Any token call is measured separately and must be within a separately approved token budget. If a token would need refresh outside that budget, stop.
- Stop immediately on provider/API error, rate limiting, bad subscription acknowledgment, no callback by a predeclared timeout, parser/data-quality failure, or shared-session health degradation.
- Always attempt unsubscribe/cleanup using the documented supported mechanism; record cleanup outcome. If cleanup cannot be verified, declare FAIL and do not expand.
- Do not restart Consumer/Adapter or re-login. Defer if other child-project checkpoints are active/protected.
- The probe requires a separately reviewed command/approval and must not be enabled by running the default offline validation script.

## Acceptance gates

PASS only if all are true:
1. Registration acknowledgment confirms requested symbol/type.
2. At least one callback arrives within the approved deadline and is parsed to a schema-validated orderbook event.
3. Symbol, event type, source/callback timestamp, local receive timestamp and available sequence/continuity indicators are preserved.
4. No hidden fallback to REST, no stale data promoted to fresh, no unexplained parsing drops and no secret/raw payload leakage.
5. Unsubscribe and cleanup are confirmed; the shared Gateway/Adapter remains healthy and no duplicate registration is created.
6. Report includes sanitized counts, elapsed time, callback latency distribution if enough samples exist, reject/missing/duplicate/gap counts, subscription and cleanup outcomes, exact source revision and explicit LIMITATIONS.
7. A single successful event is called “connectivity smoke PASS” only; sustained reliability requires a longer separately approved test.

Any failed or unobservable hard gate = FAIL/BLOCKED, not PASS. No automatic rollout from a PASS.

## Rollback and follow-up

On any failure, stop the probe, unsubscribe/cleanup, preserve sanitized logs, leave the default-off state unchanged, and use the lowest-failed-layer policy. Do not restart the shared Adapter unless a separate approved maintenance decision establishes that the Adapter itself is the lowest failed layer.

Issue #22 remains open until the original REST snapshot/diagnostics 404 acceptance separately passes. Passing this WebSocket probe would not close or replace that gate.
