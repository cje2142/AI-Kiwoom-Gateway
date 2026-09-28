# Ops Foundation v0.1 Batch 3 — Shadow Runtime Harness Validation

Date: 2026-09-28
Result: HARNESS PASS / 30-MIN PRODUCTION RUN PENDING
Base commit: 86529c90152f04b09d1996b95b1c6011252a5546

## Objective

Prepare a deterministic Ops Shadow Runtime harness for staged Post-Freeze Hardening.

The harness must collect operational evidence without:

- enabling execution
- submitting orders
- automating OpenAPI+ login
- automatically starting or stopping the Gateway
- automatically recovering broker-facing processes
- persisting raw market event payloads

## Implemented

Added:
- 10_Ops/scripts/Shadow.Common.ps1
- 10_Ops/scripts/run_shadow_observation.ps1
- 10_Ops/scripts/summarize_shadow_run.ps1
- shadow policy in 10_Ops/config/ops_config_v0.1.json

Default Production run:

- duration: 1800 seconds
- sample interval: 15 seconds
- Production READY gate: required
- automatic recovery: disabled
- raw market-event persistence: disabled
- realtime event query pages: bounded at 10 x 1000 per sample

Each run writes only local gitignored evidence under:

runtime_data/ops/shadow_runs/<run_id>/

Files:

- manifest.json
- samples.ndjson
- complete.marker on graceful completion
- summary.json
- error.json only on harness exception
## Production start gate

Without SmokeMode, the harness refuses to start unless all are true:

- overall = READY
- OpenAPI+ Connected = true
- ServerType = PRODUCTION
- RealtimeRegistered = true
- runtime execution safety = true
- ExecutionEnabled = false
- OrdersAuthorized = false

Validation while Gateway was STOPPED:

- Production run request: REFUSED
- exit code: 1
- no Production run directory created

The harness never calls start_gateway.ps1 or stop_gateway.ps1.

## Evidence collected

Per-run evidence includes:

- start/stop timestamps
- graceful vs incomplete/abnormal stop
- sample count and status counts
- process-down / endpoint-failure / disconnect observations
- exact OpenAPI+ realtime event deltas from the local event-store endpoint
- trade/orderbook/other event counts
- ring-buffer overflow and query truncation detection
- realtime event age
- Consumer DQ current-row observations when available
- REST failure/retry/backoff deltas
- SQLite write-failure delta
- storage-pipeline failure delta
- Adapter/Consumer CPU and RAM
- runtime_data and SQLite growth
- recovery action count
- final execution-disabled safety state
- PASS / REVIEW_REQUIRED verdict

Raw realtime event field payloads are read only for in-memory counting and are not
written into Shadow samples.

Latency is explicitly marked not measurable at the Ops layer because there is no
comparable source timestamp for an authoritative source-to-receive latency value.
## Structural smoke validation

No-login Gateway state:

- overall = WAITING_FOR_OPENAPI_LOGIN
- Consumer = READY_NO_DATA
- ExecutionEnabled = false

Smoke run:

- run id: smoke_batch3_config_20260928
- samples: 2
- verdict: SMOKE_PASS
- stop type: GRACEFUL
- process-down: 0
- endpoint failure: 0
- disconnect: 0
- REST failure delta: 0
- SQLite failure delta: 0
- storage-pipeline failure delta: 0
- execution safe: true
- exit code: 0

The smoke run is structural only and is not Production validation.
## Incomplete-run validation

A copy of the smoke evidence was tested after removing complete.marker.

Result:

- verdict: SMOKE_REVIEW_REQUIRED
- stop type: INCOMPLETE_OR_ABNORMAL
- review reason: RUN_NOT_COMPLETED
- exit code: 1

The temporary test copy was removed after validation.

## DQ scope

The current Consumer runner starts an empty ConsumerRuntime and may report
READY_NO_DATA unless a data-ingestion path is feeding it.

Therefore the harness distinguishes:

- quality endpoint availability
- samples with actual quality rows
- VERIFIED / PARTIAL / STALE / MISSING / INVALID observations
- BLOCK observations

DQ values are never fabricated when rows are unavailable.
## Regression

- all Ops PowerShell scripts: parse PASS
- Ops unit tests: 19 PASS
- full Gateway regression: 207 PASS
- existing warning only: Starlette/httpx test-client deprecation
- execution/order capability added: none
- Frozen consumer data-contract semantics changed: none

## Decision

Batch 3 Shadow Runtime Harness: PASS.

The next gate is the real 30-minute Production observation run during an active
target-market window after manual OpenAPI+ Production login.

The 30-minute run must complete before advancing to the 1-hour Shadow Runtime gate.
