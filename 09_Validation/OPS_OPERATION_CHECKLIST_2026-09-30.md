# Ops Operation Start / Stop Checklist — PASS

Date: 2026-09-30
Status: START/STOP CHECKLIST AUTOMATION PASS / PROCESS CONTROL REMAINS MANUAL

## Implementation

Added:

- 10_Ops/scripts/operation_checklist.ps1
- 01_Docs/OPERATION_START_STOP_CHECKLIST_v0.1.md
- 08_Tests/unit/ops/test_operation_checklist.py

The checklist is observation-only and does not start/stop processes or perform
OpenAPI+ login.

## Authoritative integration run

Git HEAD:

577c370083dc43b80d727cb768eb2c2000c4e26c

Working tree at start:

clean

### START_PRE

Verdict:

READY_FOR_MANUAL_START

Exit code:

0

Validated:

- clean main branch
- READ_ONLY mode
- manual login policy preserved
- execution/orders disabled
- auto recovery disabled
- Retention Apply disabled
- remote transport/listener disabled
- Gateway STOPPED
- Adapter/Consumer NOT_STARTED
- ports 18765/18766 closed
- Adapter executable and Consumer runner present

### Manual start

Executed existing manual control:

start_gateway.ps1 -NoLoginRequest

Result:

- Adapter RUNNING
- Consumer RUNNING
- overall WAITING_FOR_OPENAPI_LOGIN
- REST credentials absent
- execution disabled
- no OpenAPI login requested

### START_POST

Verdict:

START_SEQUENCE_VALID

Exit code:

0

Validated:

- Adapter/Consumer RUNNING
- ports 18765/18766 listening
- overall WAITING_FOR_OPENAPI_LOGIN
- startup sequence valid
- login still manual

### STOP_PRE

Verdict:

READY_FOR_MANUAL_STOP

Exit code:

0

Validated:

- Gateway active/waiting state present
- managed components present
- global safety policies preserved

### Manual stop

Executed existing manual control:

stop_gateway.ps1

Result:

- Consumer stopped
- Adapter stopped

### STOP_POST

Verdict:

SAFE_TO_LEAVE_STOPPED

Exit code:

0

Validated:

- Gateway STOPPED
- Adapter/Consumer NOT_STARTED
- ports 18765/18766 closed
- REST credentials absent
- safety policies preserved

Final Gateway state:

STOPPED

## Safety boundary

Checklist result fields confirmed:

- action_performed=false
- process_control_performed=false
- login_performed=false
- network_changed=false
- execution_used=false
- orders_used=false

Actual start/stop operations were explicit existing manual commands outside the
checklist.

## Regression

Focused Ops tests:

17 PASS

Full Gateway regression:

279 PASS

Known warning:

one Starlette/httpx deprecation warning

git diff check:

PASS

## Decision

Operation start/stop checklist automation is accepted.

Manual process control and manual OpenAPI+ login remain the operating policy.
