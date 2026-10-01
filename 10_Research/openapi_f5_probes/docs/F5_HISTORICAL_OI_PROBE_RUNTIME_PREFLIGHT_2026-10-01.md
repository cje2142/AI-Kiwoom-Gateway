# F5 Historical OI Probe Runtime Preflight — 2026-10-01

Status: BUILD PASS / SELF-TEST PASS / LIVE TR PENDING MANUAL LOGIN

## Purpose

Validate the isolated read-only `opt50015` historical open-interest probe without changing the frozen v0.1 consumer contract or enabling execution.

## Change

Probe mode no longer requires the localhost status bridge.

Reason:
- the F5 probe writes its result directly to a JSON file.
- the localhost bridge is not required for this one-shot research path.
- a local `HttpListenerException` was blocking the probe before OpenAPI+ TR execution.

Behavior:
- normal adapter mode still starts the localhost bridge exactly as before.
- `--f5-history-probe` uses an isolated no-bridge path.
- execution remains disabled.
- no account/order API was added.

## Validation

GitHub change:
- commit `1d4ad68cfe49c38b437d46af75a536c0fe3d353a`
- message: `fix: isolate F5 probe from localhost bridge`

Local build:
- separate output: `runtime_data/f5_probe_build3`
- build result: 0 warnings / 0 errors
- self-test: PASS
- execution_enabled=false
- localhost_only=true
- entrypoint_sta=true
- ocx_instantiated=false
- futures_fid_registry=true
- realtime_extractor=true
- realtime_buffer=true

## Live probe attempt

Command path:
- `--f5-history-probe`
- explicit output: `runtime_data/f5_opt50015_live_20261001.json`

Observed:
- probe child process started successfully after bridge isolation.
- no result artifact was created during the unattended run.
- the child process remained alive until explicitly terminated.
- this is consistent with an interactive OpenAPI+ login/OCX wait, but the exact UI state was not independently verified.

Cleanup:
- only the newly launched probe child was terminated.
- the pre-existing adapter process was left untouched.

## Research boundary

The live `opt50015` TR is still NOT verified.

Do not promote F5 historical coverage yet.

Next runtime gate:
1. launch the isolated probe while the user is available for manual OpenAPI+ login.
2. complete login.
3. verify that the JSON artifact is produced.
4. inspect row count, timestamp range, time-unit semantics, and `sPrevNext` continuation.
5. only then evaluate pagination and follow with `opt50007` / `opt50016`.

Execution/orders remain disabled.
