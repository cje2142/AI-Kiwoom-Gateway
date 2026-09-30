# Ops Live Callback Gate + Market Event Classification — READY

Date: 2026-09-30
Status: TOOLING READY / ACTUAL ACTIVE-MARKET CALLBACK EVIDENCE PENDING

## Scope

This step prepares the final post-reboot live-data continuity check without
changing frozen Gateway data contracts.

Added:

- `10_Ops/scripts/validate_live_callback.ps1`
- `01_Docs/MARKET_EVENT_CLASSIFICATION_v0.1.md`
- `08_Tests/unit/ops/test_live_callback_gate.py`

## Callback gate contract

The validator is observation-only.

It does not:

- start or stop Gateway
- automate OpenAPI+ login
- enable execution/orders
- persist raw market-event payloads
- infer market activity from wall clock alone

It requires an already established:

- READY Gateway
- PRODUCTION server
- RealtimeRegistered=true- read-only safety state
- ExecutionEnabled=false
- OrdersAuthorized=false

The validator snapshots the latest AdapterSequence at start.

Only callbacks observed after that fresh baseline count as validation evidence.

PASS requires:

- AdapterSequence advances
- at least one FUTURES_TRADE_RAW callback
- at least one FUTURES_ORDERBOOK_RAW callback
- no event-buffer overflow
- no collection truncation

Anything less is REVIEW_REQUIRED.

## No-callback interpretation

`NO_CALLBACK_OBSERVED` is not SYSTEM_FAILURE.

A system failure requires separate direct evidence such as:

- managed process failure
- endpoint failure
- established OpenAPI connection loss
- safety violation
- invalidated event continuity

Market/session-control explanations also require explicit supported evidence.

No speculative classification is allowed.## Market-event classification policy

The policy separates:

- SYSTEM_FAILURE
- MARKET_CONTROL
- SESSION_INACTIVE
- NORMAL_MARKET_ACTIVITY
- UNKNOWN_REVIEW_REQUIRED

Market-control examples reserved for explicit evidence:

- circuit breaker
- sidecar
- VI static/dynamic
- trading halt
- auction/session transition

Until supported source bindings are validated, these are not inferred.

Realtime-age stale thresholds remain provisional/observation-only.

## Current structural validation

Gateway state during this preparation:

- STOPPED
- credentials absent
- Retention Apply=false
- auto recovery=false

Running the callback validator while STOPPED produced:

- verdict: REVIEW_REQUIRED
- reason: GATEWAY_NOT_READY_FOR_LIVE_CALLBACK_VALIDATION
- exit code: 1
- market_activity_inferred=false
- execution_used=false
- raw_payload_persisted=false

This confirms the gate does not falsely PASS outside a valid live session.## Regression

Focused recent Ops tests:

- 19 PASS

Full Gateway regression:

- 246 PASS
- one known Starlette/httpx deprecation warning

git diff check:

- PASS

Frozen Normalizer / DQ / Snapshot / Adapter paths:

- unchanged

## Decision

Callback validation tooling and market-event/system-failure classification
policy are READY.

The actual post-reboot callback recovery remains pending a future active
daytime market observation.

At that time:

1. start Gateway manually
2. login Production manually
3. confirm READY / PRODUCTION / A016C000 / RealtimeRegistered
4. execute `validate_live_callback.ps1`
5. require sequence + trade + orderbook evidence
6. record PASS only if all evidence conditions hold
