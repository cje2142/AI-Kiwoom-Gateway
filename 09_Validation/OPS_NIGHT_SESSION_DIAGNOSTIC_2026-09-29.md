# Ops Diagnostic — KRX Night Session Attempt

Date: 2026-09-29`r`nClassification: DIAGNOSTIC ONLY / NOT A VALIDATION GATE

## Purpose

Check whether the existing OpenAPI+ KOSPI200 futures realtime adapter can be
used during the KRX night session without changing the frozen v0.1 contract.

The daytime front future remained:

- code: A016C000
- name: F 202612

Execution remained disabled throughout.
## Attempt 1 — Registration before night open

The adapter was started and Production login completed before 18:00.
Realtime registration reported true, but no realtime events arrived after
the night session opened.

This attempt was stopped and was not classified as a validation result.

## Attempt 2 — Fresh login after night open

Gateway was restarted after 18:00 and Production login was repeated.
SetRealReg for A016C000 was issued again after the night session had opened.

Observed:

- Gateway overall: READY
- ServerType: PRODUCTION
- RealtimeRegistered: true
- AdapterSequence: 0
- LastRealtimeAt: null
- realtime events: 0
- Kiwoom local log recorded the registration request
Local OpenAPI realtime definitions were inspected.

The installation contains separate realtime types:

- daytime: 선물시세 / 선물호가잔량
- night: 야간선물시세 / 야간선물호가잔량

The current adapter contract was validated against the daytime types only.
No supported night-session code/master binding was established during this
diagnostic.

Therefore no speculative adapter modification was made.

## Aborted diagnostic runtime

Run ID: 20260929_175801_night_confirm

- samples collected before abort: 15
- elapsed: 237.155 sec
- READY samples: all
- realtime event count: 0
- REST diagnostic probe manifests: 1
- metrics persistence attempts/success: 22/22
- metrics persistence failure/retry: 0/0

The run is intentionally excluded from Production Shadow pass/fail evidence.
## Decision

Night-session validation is deferred.

Do not modify the frozen daytime OpenAPI+ adapter based only on this
diagnostic. Daytime Production validation remains authoritative for v0.1.

Next active-market gate:

- fresh daytime Combined Production confirmation
- target duration: 2 hours
- REST probe interval: 10 minutes
- require OpenAPI+ READY continuity
- require realtime events > 0
- require disconnect / overflow / truncation = 0
- require every REST probe to PASS
- require metrics_persistence_failure delta = 0
- observe metrics_persistence_retry separately
- require ExecutionEnabled=false and OrdersAuthorized=false throughout

Two hours is selected because the previously observed local metrics
persistence defect occurred around the ninth 10-minute REST probe, roughly
80 minutes into the market-close run. A 30-minute rerun would not provide
equivalent recurrence coverage.

After this daytime confirmation passes, proceed with the next Post-Freeze
Hardening work: Failure / Recovery testing first, then monitoring and
operational hardening. Automatic recovery remains disabled.
