# Ops Runbook v0.1

Date: 2026-09-30
Status: MANUAL OPERATIONS BASELINE

## Global rules

- Gateway start remains manual.
- OpenAPI+ Production login remains manual interactive.
- Execution and orders remain disabled.
- Automatic recovery remains disabled.
- Retention Apply remains disabled.
- Do not infer system failure from callback silence alone.
- Do not infer market-control state without explicit evidence.

## STOPPED

Meaning:

- normal idle state when Gateway is intentionally not running

Action:

- no action if intentional
- start Gateway manually only when operation is required

## WAITING_FOR_OPENAPI_LOGIN

Meaning:

- Adapter and Consumer are healthy
- OpenAPI is not connected yet

Action:

1. confirm this is an intended start
2. complete OpenAPI+ Production login manually
3. re-run status
4. require PRODUCTION before accepting READY

Do not automate credentials or certificate password entry.

## READY

Meaning:

- managed components healthy
- Production connected
- read-only safety preserved

Action:

- normal observation
- use callback validator only during an active supported market session

## DEGRADED

Meaning:

- one or more required component/endpoint/connection conditions are unhealthy

Action:

1. inspect reason_codes
2. distinguish local component failure from OpenAPI disconnect
3. do not auto-restart
4. use the documented manual recovery path for the identified component
5. re-check status after recovery

If Adapter/Consumer process failure is present, treat it as local failure.

If the Adapter remains RUNNING but OpenAPI connection is lost, treat it as
connection continuity evidence, not process failure.

## SAFETY_BLOCK

Meaning:

- a runtime safety invariant failed

Action:

- stop further operation
- do not bypass the invariant
- do not login/recover automatically
- investigate configuration/runtime mismatch before restarting

## Callback not observed

Meaning:

- no trade/orderbook callback was observed in the current evidence window

Action:

1. confirm READY / PRODUCTION / RealtimeRegistered
2. determine whether the session is known active using supported evidence
3. run validate_live_callback.ps1 during active daytime validation
4. keep result REVIEW_REQUIRED unless fresh sequence + trade + orderbook exist

Callback silence alone is not SYSTEM_FAILURE.

## OpenAPI disconnect

Meaning:

- Adapter process can remain healthy while broker/network connection changes

Action:

1. preserve the process state
2. observe with observe_openapi_continuity.ps1 when appropriate
3. perform only manual recovery/login if required
4. require a real reconnect observation before PASS

## Consumer failure

Action:

1. verify Adapter/OpenAPI are still healthy
2. restart Consumer manually using the existing Gateway start/recovery path
3. confirm Adapter PID/connection was not disturbed
4. re-check READY

## Adapter failure

Action:

1. confirm Consumer state separately
2. restart Adapter manually
3. complete Production login manually
4. require READY / PRODUCTION / RealtimeRegistered
5. validate callbacks later when market activity exists

## Storage / disk warning

Action:

- inspect runtime_data growth and disk free bytes
- keep retention Apply disabled unless the approved policy is explicitly enabled
- never delete validation evidence through the seven-day retention rule

## Remote monitoring

Use remote_status_snapshot.ps1 for a sanitized status payload.

Remote transport is not configured in v0.1.

A future mobile/remote client may consume only the approved remote-safe contract
after a separate transport/authentication security review.
