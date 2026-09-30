# Ops Hardening Batch B — PASS

Date: 2026-09-30
Scope: Start/Stop safety, retention dry-run safety, Status/Monitoring diagnostics
Verdict: PASS

## Safety boundary

Unchanged throughout this batch:

- read-only operating mode
- ExecutionEnabled=false
- OrdersAuthorized=false
- automatic recovery disabled
- OpenAPI login remains manual interactive
- retention apply remains disabled
- Frozen Normalizer / DQ / Snapshot / Adapter contracts unchanged

## 1. Start / Stop idempotence

A no-login structural runtime check was executed from STOPPED state.

First start:

- Adapter: RUNNING
- Consumer: RUNNING
- overall: WAITING_FOR_OPENAPI_LOGIN

Second start while already running:

- Adapter PID unchanged
- Consumer PID unchanged
- no duplicate process launched

Controlled Consumer failure before login:

- Consumer became STALE_PID
- Adapter remained RUNNING
- after state-precedence hardening, overall became DEGRADED
- status JSON exit code became 1
- monitor continued observing instead of treating the nonzero status code as collection failure

Manual Consumer restart:

- Adapter PID remained unchanged
- Consumer restarted with a new PID
- overall returned to WAITING_FOR_OPENAPI_LOGIN

Stop idempotence:

- first stop -> STOPPED
- second stop -> STOPPED
- no unmanaged process termination attempted

Runtime harness result: HARDENING_RUNTIME_CHECK=PASS.

## 2. Status precedence hardening

A defect was found during the first Batch B runtime check:

- Adapter was RUNNING but not yet logged in
- Consumer was force-stopped
- process_down_detected=true
- overall incorrectly remained WAITING_FOR_OPENAPI_LOGIN

Cause:

- login-waiting state was evaluated before component process-failure precedence.

Fix:

- after the full STOPPED check, any non-RUNNING managed component becomes DEGRADED
- unreachable Adapter/Consumer health endpoints also become DEGRADED
- WAITING_FOR_OPENAPI_LOGIN is used only when both managed components are healthy/running and OpenAPI is not connected

This prevents login waiting from masking local component failure.

## 3. Structured reason codes

status_gateway.ps1 now emits additive diagnostic reason_codes.

Current codes include:

- ADAPTER_PROCESS_<STATE>
- CONSUMER_PROCESS_<STATE>
- ADAPTER_HEALTH_UNREACHABLE
- ADAPTER_STATUS_UNREACHABLE
- CONSUMER_HEALTH_UNREACHABLE
- OPENAPI_NOT_CONNECTED
- SERVER_MISMATCH_DEMO
- SERVER_TYPE_NOT_PRODUCTION
- REALTIME_NOT_REGISTERED
- PARTIAL_PROCESS_SET
- SAFETY_RUNTIME_INVARIANT

Observed runtime examples:

WAITING_FOR_OPENAPI_LOGIN:
- reason_codes = OPENAPI_NOT_CONNECTED
- status exit = 0

Consumer STALE_PID before login:
- overall = DEGRADED
- status exit = 1
- reason_codes = CONSUMER_PROCESS_STALE_PID, OPENAPI_NOT_CONNECTED

monitor_gateway propagated the same reason codes while returning monitor exit 0,
so Watchdog observation continues through expected DEGRADED states.

Runtime reason-code result: REASON_RUNTIME_CHECK=PASS.

## 4. Monitor nonzero-status handling

status_gateway uses fail-closed exits:

- normal operational states -> 0
- DEGRADED / SERVER_MISMATCH_DEMO -> 1
- SAFETY_BLOCK -> 2

monitor_gateway previously assumed any nonzero status exit meant collection failure.
Batch B changed it to:

- accept expected status exit codes 0/1/2
- parse and preserve the JSON state
- expose status_exit_code
- expose status_reason_codes
- throw only for unexpected exit codes or invalid JSON

watch_gateway now prints reason codes with each sample.

Automatic recovery remains disabled.

## 5. Retention dry-run hardening

Configured retention remains:

- 7 days
- retention_apply_enabled=false

Current real runtime_data check:

- files older than seven days: none
- normal dry-run: PASS
- candidate_count=0
- removed_count=0

Synthetic boundary test used two temporary files with LastWriteTimeUtc set eight days old.

Observed:

- ordinary old runtime file -> candidate_count=1
- old file inside runtime_data/ops/pids -> protected_count=1
- protected reason = MANAGED_PID_IDENTITY
- removed_count=0

An Apply attempt was intentionally issued while retention_apply_enabled=false:

- exit code: nonzero
- deletion refused
- candidate file remained present
- protected file remained present

Synthetic files were removed explicitly after the test.

Additional apply invariant added:

- if Apply is ever enabled later, Gateway overall must be STOPPED

Current monitor state file is also explicitly protected from retention deletion.

Deletion remains disabled after this batch.

## 6. Regression

Focused Ops regression:

- 17 PASS

Full Gateway regression:

- 227 PASS
- one known Starlette/httpx deprecation warning

git diff check:

- PASS

Frozen contract paths:

- unchanged

## Decision

Ops Hardening Batch B is accepted.

Completed in this batch:

- duplicate Start protection runtime verified
- duplicate Stop safety runtime verified
- pre-login process-failure masking fixed
- DEGRADED observation preserved through monitor/watchdog
- structured reason codes added
- retention dry-run candidate/protection model hardened
- retention Apply remains fail-closed and disabled

Next recommended batch:

Ops Hardening Batch C

- secrets/log/process-environment security audit
- offline/replay recovery reproducibility
- runtime-data retention apply policy decision after further evidence
- next-day / PC-reboot continuity as follow-up operating evidence

Market-control events remain a separate classification track:

- circuit breaker
- sidecar
- VI
- trading halt
- auction/session transitions
