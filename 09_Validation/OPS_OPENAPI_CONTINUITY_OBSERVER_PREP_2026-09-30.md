# Ops OpenAPI Continuity Observer — READY

Date: 2026-09-30
Status: TOOLING READY / REAL EXTERNAL DISCONNECT-RECONNECT EVIDENCE PENDING

## Scope

This step prepares broker/network continuity evidence without manipulating the
user's network connection and without enabling automatic recovery.

Added:

- `10_Ops/scripts/observe_openapi_continuity.ps1`
- `08_Tests/unit/ops/test_openapi_continuity_observer.py`

## Observer contract

The observer starts only from a valid live baseline:

- Gateway READY
- Adapter RUNNING
- OpenAPI connected
- ServerType=PRODUCTION
- read-only safety enabled
- ExecutionEnabled=false
- OrdersAuthorized=false
- automatic recovery disabled

The observer does not:

- disable or enable network adapters
- modify firewall or routes
- restart Adapter/Consumer
- automate OpenAPI login
- execute broker orders
It only records state transitions.

## PASS requirement

PASS requires all of:

1. initial connected Production state
2. CONNECTED_TO_DISCONNECTED observed
3. DISCONNECTED_TO_CONNECTED observed
4. Adapter process remains RUNNING
5. final OpenAPI connection restored
6. no local process/endpoint failure contaminates the observation
7. no safety block

A run with no disconnect event is REVIEW_REQUIRED / NO_DISCONNECT_EVENT_OBSERVED.

A disconnect without observed reconnect is REVIEW_REQUIRED /
DISCONNECT_OBSERVED_RECONNECT_NOT_OBSERVED.

A run containing local Adapter/Consumer process or endpoint failure is
REVIEW_REQUIRED / LOCAL_COMPONENT_FAILURE_CONTAMINATED_OBSERVATION.

## Safety rationale

This tooling deliberately does not force a real external outage.

A physical-network or broker-side disconnect can interrupt unrelated user work
and may have side effects outside this project.

Therefore the safe v0.1 policy is:

- prepare an observation-only validator now
- collect real evidence only when a genuine or explicitly operator-controlled
  external disconnect occurs
- never enable automatic recovery from this test alone
## Relationship to existing Failure/Recovery

Already PASS:

- Adapter process interruption/manual recovery
- Consumer process interruption/manual recovery
- real PC reboot/manual restart/manual login recovery

Still separate:

- broker-side session failure caused externally
- physical network loss/recovery

The new observer closes the tooling gap for the latter cases while preserving
the distinction from local process failure.

## Current structural validation

With Gateway STOPPED, the observer must fail closed rather than claim PASS.

Expected result:

- verdict: REVIEW_REQUIRED
- reason: GATEWAY_NOT_READY_FOR_OPENAPI_CONTINUITY_OBSERVATION
- automatic_recovery_used=false
- network_manipulation_performed=false
- execution_used=false

## Next evidence

During a future controlled or genuine external disconnect while Gateway is
READY/PRODUCTION:

1. start the observer
2. allow the external event to occur independently
3. verify disconnect transition
4. manually recover/login only if required by the broker/runtime
5. verify reconnect transition
6. accept PASS only if no local component failure contaminated the run
