# Operation Start / Stop Checklist v0.1

Date: 2026-09-30
Status: AUTOMATED CHECKS IMPLEMENTED / PROCESS CONTROL REMAINS MANUAL

## Purpose

Automate the verification around manual Gateway operation without automating
process control or OpenAPI+ login.

Script:

10_Ops/scripts/operation_checklist.ps1

## START_PRE

Run before manual Gateway start.

PASS verdict:

READY_FOR_MANUAL_START

Requires:

- clean main branch
- READ_ONLY safety
- auto-start disabled
- manual OpenAPI login policy
- execution/orders disabled
- auto recovery disabled
- Retention Apply disabled
- REST credentials absent
- remote transport/listener disabled
- Gateway STOPPED
- Adapter/Consumer NOT_STARTED
- ports 18765/18766 closed
- required Adapter executable and Consumer runner present

## START_POST

Run after manual start_gateway.ps1.

PASS verdict:

START_SEQUENCE_VALID

Requires:

- Adapter/Consumer RUNNING
- both localhost ports listening
- overall WAITING_FOR_OPENAPI_LOGIN or READY
- if READY, ServerType must be PRODUCTION
- if READY, RealtimeRegistered must be true

The checklist never performs login.

## STOP_PRE

Run immediately before manual stop_gateway.ps1.

PASS verdict:

READY_FOR_MANUAL_STOP

Requires:

- Gateway in an active/waiting/degraded/safety-block state
- at least one managed component present
- global safety policies still preserved

## STOP_POST

Run after manual stop_gateway.ps1.

PASS verdict:

SAFE_TO_LEAVE_STOPPED

Requires:

- Gateway STOPPED
- Adapter/Consumer NOT_STARTED
- ports 18765/18766 closed
- credentials absent
- safety policies preserved

## Control boundary

The checklist does not:

- start or stop processes
- request OpenAPI login
- manipulate network state
- enable execution/orders
- enable automatic recovery
- enable Retention Apply
- enable remote transport

Any failed check returns REVIEW_REQUIRED.
