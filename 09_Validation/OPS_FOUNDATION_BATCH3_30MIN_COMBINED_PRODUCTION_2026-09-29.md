# Ops Foundation Batch 3 — 30-minute Combined Production Shadow

Date: 2026-09-29
Run ID: `20260929_100825_003b3ac1`
Result: **PASS (reassessed from authoritative child summaries)**

## Scope

This run combined:

- OpenAPI+ Production realtime futures observation
- REST Production read-only market snapshot probes
- SQLite / storage instrumentation
- execution-safety observation

No order or execution capability was enabled.

## OpenAPI+ Shadow result

- verdict: PASS
- completed: true
- stop type: GRACEFUL
- planned duration: 1800 sec
- actual duration: 1801.848 sec
- sample count: 109
- READY samples: 109 / 109
- process-down samples: 0
- endpoint-failure samples: 0
- disconnect samples: 0
- safety-block samples: 0
- automatic recovery: disabled
- execution safe: all samples

Realtime:

- total events: 15,876
- trade events: 5,926
- orderbook events: 9,950
- overflow samples: 0
- truncated samples: 0
- unavailable samples: 0
- max realtime age: 1 sec
- average realtime age: 0.9174 sec

Resources:

- adapter CPU max: 0.146%
- consumer CPU max: 0.031%
- adapter working set max: 114,933,760 bytes
- consumer working set max: 53,702,656 bytes

Storage growth:

- runtime_data: +1,192,926 bytes
- SQLite: +675,840 bytes

## REST Production result

REST series verdict: PASS

- duration: 1804.24 sec
- interval: 600 sec
- probes: 4
- passed probes: 4
- failed probes: 0
- read-only market requests per probe: 6
- expected market-data requests: 24

Each probe captured:

- KOSPI + KOSDAQ
- ka90005
- ka20001
- ka10051

All probe processes exited 0 and each Production capture manifest reported
`MARKET_SNAPSHOT_PRODUCTION_CAPTURE_PASS`.

Runtime instrumentation observed during the run included:

- REST transport failures delta: 0
- REST retry delta: 0
- REST backoff delta: 0
- SQLite write failures delta: 0
- storage pipeline failures delta: 0

The current REST retry policy remains `NONE_V0_1`.

## Safety

Final state:

- environment: PRODUCTION
- connected: true
- realtime registered: true
- ExecutionEnabled: false
- OrdersAuthorized: false
- credentials logged: false
- credentials persisted by runner: false
- automatic recovery: disabled

REST credentials were entered through masked SecureString prompts and existed
only in the combined launcher / child process environment.

## Combined wrapper false-negative

The original top-level combined summary recorded:

- OpenAPI Shadow verdict: PASS
- REST series verdict: PASS
- REST probe count: 4
- REST expected read-only requests: 24
- `rest_series_exit_code: null`
- top-level verdict: REVIEW_REQUIRED

The REVIEW_REQUIRED result was a wrapper bookkeeping false-negative. Windows
PowerShell did not expose the REST child process ExitCode even though the child
REST series produced a complete PASS summary with 4/4 successful probes.

The original combined summary was preserved unchanged.

A separate local reassessment artifact was written:

`runtime_data/ops/combined_runs/20260929_100825_003b3ac1/reassessment.json`

It references SHA256 hashes of the authoritative OpenAPI Shadow and REST
summaries and returns final verdict PASS.

## Wrapper hardening

The combined wrapper was changed so that:

- REST series summary is authoritative for REST PASS/FAIL
- PASS requires summary verdict PASS
- failed_probe_count must be 0
- passed_probe_count must equal probe_count
- REST child ExitCode remains informational/non-authoritative
- process Refresh() is attempted before reading ExitCode

This prevents the same false-negative without weakening the REST validation
criteria.

## Decision

The first 30-minute Combined Production Shadow gate is **PASS**.

Next gate:

**1-hour Combined Production Shadow Runtime**

Automatic recovery and realtime stale alert thresholds remain disabled /
provisional until additional Shadow Runtime evidence is collected.
