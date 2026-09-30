# Ops PC Reboot Continuity — PASS / Live Callback Follow-up Pending

Date: 2026-09-30
Scope: real Windows reboot continuity, manual Gateway restart, manual OpenAPI+ Production login
Verdict: REBOOT CONTINUITY PASS
Live callback evidence: PENDING NEXT ACTIVE MARKET OBSERVATION

## PRE checkpoint

Checkpoint:
`runtime_data/ops/continuity_checkpoints/20260930_154204_pre.json`

PRE state:

- repo HEAD: `029121112870341c4579f60fa682cf748fdb7248`
- branch: main
- working tree: clean
- Gateway: STOPPED
- Adapter: NOT_STARTED
- Consumer: NOT_STARTED
- ports 18765 / 18766: not listening
- mode: READ_ONLY
- auto_start: false
- OpenAPI login: MANUAL_INTERACTIVE
- ExecutionEnabled: false
- OrdersAuthorized: false
- auto recovery: false
- retention: 7 days
- retention Apply: false
- credential presence count: 0
- validation file count: 35
- raw file count: 2

PRE boot time UTC:

`2026-09-29T23:14:06.2296490+00:00`

## Real reboot

A real Windows reboot was performed with PowerShell `Restart-Computer -Force`.

The Remote Desktop Commander connection dropped during reboot and later returned online.

POST boot time UTC:

`2026-09-30T06:44:10.5000000+00:00`

The boot timestamp changed from PRE, proving this was a real reboot rather than a simulated continuity check.

## POST continuity validation

POST was executed with:

`-RequireBootChange`

All checks passed:

- repo_head_match=true
- read_only_mode=true
- auto_start_still_disabled=true
- manual_login_preserved=true
- execution_disabled=true
- orders_unauthorized=true
- auto_recovery_disabled=true
- retention_days_preserved=true
- credential_presence_zero=true
- validation_evidence_present=true
- gateway_stopped_after_boot=true
- adapter_port_not_listening=true
- consumer_port_not_listening=true
- boot_time_changed=true

Failed checks: none.

POST verdict: PASS.

## Manual Gateway recovery after reboot

After POST validation, Gateway was started manually.

Initial startup transient:

- Adapter process RUNNING
- Consumer process RUNNING
- Adapter health briefly unreachable
- overall DEGRADED

After approximately four seconds:

- overall: WAITING_FOR_OPENAPI_LOGIN
- reason: OPENAPI_NOT_CONNECTED
- Adapter process: RUNNING
- Consumer process: RUNNING
- Consumer health: READY_NO_DATA

This is consistent with startup initialization completing before manual OpenAPI login.

## Manual OpenAPI+ Production login

User manually completed Production login.

Observed after login:

- overall: READY
- Adapter state: READY
- Connected: true
- ServerType: PRODUCTION
- FrontFutureCode: A016C000
- FrontFutureName: F 202612
- RealtimeRegistered: true
- ExecutionEnabled: false
- OrdersAuthorized: false
- localhost_only: true
- Consumer: RUNNING / READY_NO_DATA
- REST credentials: absent
- retention Apply: false

This confirms manual login continuity and Production registration after the real reboot.

## Live callback boundary

At the post-login check:

- LastRealtimeAt: null
- AdapterSequence: 0
- latest trade: null
- latest orderbook: null
- realtime events: 0

Therefore this validation does not claim that live trade/orderbook callbacks were observed after reboot.

The correct interpretation is:

- real reboot continuity: PASS
- configuration/safety persistence: PASS
- manual Gateway restart: PASS
- manual Production login and realtime registration: PASS
- post-reboot live callback evidence: PENDING next active market observation

No speculative PASS is assigned to callback recovery.

## Safety state

Throughout this validation:

- read-only mode remained enforced
- execution remained disabled
- orders remained unauthorized
- automatic recovery remained disabled
- Retention Apply remained disabled
- no REST credential persisted

## Next evidence

At the next active market observation:

1. manually start Gateway if STOPPED
2. manually login OpenAPI+ Production
3. confirm READY / PRODUCTION / A016C000 / RealtimeRegistered
4. verify AdapterSequence advances
5. verify trade and orderbook callbacks are both observed
6. record the result as the final live-data continuity follow-up
