# Controlled Shared Gateway Lifecycle Validation — 2026-10-02

Status: PASS / PRECHECK-ONLY RUNTIME VALIDATION

## Implemented

- 10_Ops/scripts/controlled_gateway_action.ps1
- 10_Ops/scripts/restart_consumer.ps1
- 08_Tests/unit/ops/test_controlled_gateway_action.py

The controlled wrapper is the downstream lifecycle entrypoint for:
- READ
- CONSUMER_RECONNECT
- ADAPTER_RESTART
- OPENAPI_RELOGIN

Default behavior is preflight-only. Process control requires an explicit -Execute.

## Runtime validation

Validated against the active shared Gateway session while preserving the live market session.

Observed healthy state:
- Gateway reusable_session = true
- lowest_failed_layer = NONE
- Adapter READY / PRODUCTION / realtime registered
- Consumer READY

READ:
- allowed
- no process control

Healthy Consumer reconnect request:
- blocked
- reason_code = CONSUMER_HEALTHY_RECONNECT_NOT_REQUIRED
- no process control

Healthy Adapter restart request:
- blocked
- reason_code = HEALTHY_SHARED_SESSION_REUSE_REQUIRED
- no process control

The guard ordering is fail-closed:
- healthy reusable shared session cannot be overridden merely because a protected checkpoint window exists;
- operator approval applies only to actual lifecycle recovery when the shared session is not reusable and a protected window is active.

## Consumer-only recovery

restart_consumer.ps1:
- requires Adapter READY / PRODUCTION / realtime registered / execution disabled before reconnect;
- stops only the verified managed Consumer;
- preserves Adapter and OpenAPI+ login;
- starts Consumer through the existing configured runner;
- checks Consumer health after restart;
- never enables execution/orders.

No Consumer reconnect was executed during this validation because the Consumer was healthy.

## Raw primitives

start_gateway.ps1 and stop_gateway.ps1 remain unchanged low-level Gateway-owned primitives.

Downstream projects should use controlled_gateway_action.ps1 for shared-runtime lifecycle work.

## Safety

- manual OpenAPI+ login retained
- auto restart remains disabled
- execution_enabled = false
- orders_authorized = false
- localhost-only transport retained

