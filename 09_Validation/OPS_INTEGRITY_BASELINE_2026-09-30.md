# Ops Integrity Baseline — PASS

Date: 2026-09-30
Status: INTEGRITY PASS / STABLE READINESS INTEGRATED

## Baseline

Algorithm:

SHA256

Critical files:

14

Scope includes:

- core Ops configuration and policies
- start / stop / status / monitor scripts
- Stable Operations Readiness
- operation checklist
- Daily Open / Daily Close reports
- local built OpenAPI+ Adapter executable
- Consumer runner

## Authoritative clean-HEAD validation

Git HEAD:

66a2fec0f730804f087290e4046de2ae55ba693b

Integrity verdict:

PASS

- file_count=14
- missing_count=0
- hash_mismatch_count=0
- size_mismatch_count=0

No expected or actual hash values were emitted by the validator.

## Stable Operations integration

Stable Operations Readiness now includes:

ops_integrity_pass=true

Authoritative clean-HEAD result:

CORE_STABLE_OPERATIONS_READY

All 21 core checks passed.

- failed_core_checks=0
- required_evidence_files_missing=0

## Daily Open propagation

Because Daily Open invokes Stable Operations Readiness, integrity drift now
blocks daily operation approval automatically.

Authoritative result after integration:

READY_FOR_DAILY_OPERATION

- review_flags=0
- gateway_overall=STOPPED
- next_manual_action=RUN_START_GATEWAY_MANUALLY

## Safety boundary

Integrity validation is observation-only.

- action_performed=false
- process_control_performed=false
- network_changed=false
- execution_used=false
- orders_used=false

It never repairs or silently replaces a mismatched file.

## Regression

Focused integrity/readiness/open tests:

14 PASS

Full Gateway regression:

295 PASS

Known warning:

one Starlette/httpx deprecation warning

## Decision

Ops Integrity Baseline v0.1 is accepted and is now a required Stable Operations
core condition.
