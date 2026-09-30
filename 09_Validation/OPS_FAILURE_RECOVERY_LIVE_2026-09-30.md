# Ops Failure / Recovery Live-Market Validation — PASS

Date: 2026-09-30
Environment: PRODUCTION / active daytime market
Verdict: PASS

## Scope

Validate manual clean restart and live-market recovery behavior while preserving
the v0.1 read-only safety boundary.

This validation covers controlled Adapter and Consumer process interruption.
It does not claim a broker-side or physical-network disconnect test.

## Clean restart

Initial baseline:

- Gateway: STOPPED
- Adapter: NOT_STARTED
- Consumer: NOT_STARTED
- localhost ports 18765/18766: free
- ExecutionEnabled=false
- REST credentials absent

Manual startup result:

- state before login: WAITING_FOR_OPENAPI_LOGIN
- Production login: manual user interaction
- recovered state: READY
- ServerType: PRODUCTION
- front future: A016C000 / F 202612
- RealtimeRegistered=true
- trade/orderbook realtime resumed
- ExecutionEnabled=false

## Controlled Adapter interruption

A verified managed Adapter process was force-stopped.

Observed immediately after interruption:

- Adapter process state: STALE_PID
- Gateway overall: DEGRADED
- Adapter health: PROCESS_NOT_RUNNING
- Connected=false
- RealtimeRegistered=false
- Consumer remained RUNNING
- runtime execution safety remained true
- ExecutionEnabled=false
- OrdersAuthorized=false

Manual recovery:

- start_gateway removed the stale managed PID record
- Adapter restarted
- state returned to WAITING_FOR_OPENAPI_LOGIN
- Production login remained manual
- after login: READY / PRODUCTION / RealtimeRegistered=true
- realtime trade/orderbook events resumed

This proves a controlled local Adapter/OpenAPI bridge loss is detected and can
be manually recovered without enabling automatic recovery or execution.

## JSON status exit-code defect and correction

During the DEGRADED Adapter state, status_gateway.ps1 -Json emitted the correct
JSON body but returned exit code 0 because the JSON branch exited early.

Fix:

- JSON and human-readable output now share the same final status exit policy.
- SAFETY_BLOCK -> exit 2
- DEGRADED or SERVER_MISMATCH_DEMO -> exit 1
- normal READY/STOPPED/WAITING states -> exit 0

No data-contract, Normalizer, DQ, Snapshot or Adapter semantics were changed.

## Runtime verification of corrected exit behavior

A live Consumer process was force-stopped while Adapter/OpenAPI remained active.

Observed:

- Gateway overall: DEGRADED
- Consumer state: STALE_PID
- Adapter remained RUNNING / READY / PRODUCTION
- RealtimeRegistered=true
- JSON status exit code: 1
- ExecutionEnabled=false
- OrdersAuthorized=false

Manual Consumer restart result:

- Consumer restarted with a new PID
- Adapter PID remained unchanged
- Gateway returned READY
- JSON status exit code returned 0
- no additional OpenAPI login was required
- realtime remained live

After recovery, Adapter realtime sequence advanced from 1816 to 1846 over a
two-second observation window, confirming continued event flow.

## Regression

- focused Ops regression after exit-code fix: 12 PASS
- full Gateway regression: 222 PASS
- known warning: one Starlette/httpx deprecation warning
- automatic recovery: disabled
- order/execution capability: disabled / not authorized

## Decision

Core Failure / Recovery validation is accepted for the current manual v0.1
operating model.

Validated:

- clean STOPPED -> startup -> manual Production login -> READY
- live Adapter process loss detection
- manual Adapter recovery and realtime restoration
- live Consumer process loss detection
- manual Consumer recovery without disturbing Adapter/OpenAPI
- fail-closed JSON status exit codes
- read-only safety invariants throughout

Still separate from this PASS:

- broker-side session failure caused externally
- physical network loss/recovery
- next-trading-day / PC-reboot continuity
- market-control classification: circuit breaker, sidecar, VI, trading halt,
  auction/session transitions

Those items belong to remaining Ops Hardening and market-event classification,
not to the core local process recovery gate.
