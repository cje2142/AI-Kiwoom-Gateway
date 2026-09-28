# Ops Foundation v0.1

This directory is the operational wrapper around the frozen read-only Gateway v0.1 contract.

## Safety boundary

- PC boot auto-start: disabled
- Gateway startup: manual
- OpenAPI+ login: manual interactive UI
- localhost-only adapter and Consumer API
- ExecutionEnabled=false is checked before start/status/stop
- Orders remain not authorized
- no credentials are written to Git or Ops logs
- frozen Normalizer / DQ / Snapshot modules are not modified

## Batch 1 commands

From the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\start_gateway.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\status_gateway.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\stop_gateway.ps1
```
Normal start requests the Kiwoom login dialog, but credentials and certificate password
are still entered manually by the user in the Kiwoom UI.

For structural/no-login smoke testing only:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\start_gateway.ps1 -NoLoginRequest
```

Expected state before login is `WAITING_FOR_OPENAPI_LOGIN`.
Production readiness requires all of:

- Adapter process RUNNING
- Connected=true
- ServerType=PRODUCTION
- RealtimeRegistered=true
- ExecutionEnabled=false
- Consumer process RUNNING
- Consumer /health is read_only=true and execution_enabled=false

REST remains on-demand read-only in Batch 1. Status reports only whether
`KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET` are present; values are never printed.
## Runtime files

Local-only files are created below `runtime_data/ops/`:

- `pids/` managed-process identity records
- `logs/` Ops and Consumer stdout/stderr logs

The whole `runtime_data/` tree remains gitignored.

## Retention

The configured boundary is 7 days.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\cleanup_runtime_data.ps1
```

Batch 1 is deliberately dry-run only. `retention_apply_enabled=false`, so
`-Apply` is rejected. Actual deletion is deferred until closed-segment/session
boundaries are hardened and validated.

## Batch 2 — Health Monitor / Watchdog / Metrics

One-shot observation:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\monitor_gateway.ps1
```

Continuous foreground watchdog:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\watch_gateway.ps1
```

The watchdog is observation-only. It does not restart processes, log in to OpenAPI+,
or perform any recovery action automatically.

Metrics are written locally under:

- `runtime_data/ops/metrics/metrics_YYYYMMDD.ndjson`
- `runtime_data/ops/state/monitor_state.json`
- `runtime_data/ops/reports/`

Collected signals include process identity/down state, localhost endpoint reachability,
OpenAPI+ connection state, realtime event age, Adapter/Consumer CPU and RAM,
runtime_data size, SQLite/NDJSON file sizes, disk free space and observed
disconnect/reconnect transition counters.

Daily summary:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\summarize_ops_day.ps1
```

### Batch 2 conservative boundaries

Realtime age is collected, but automatic stale alerts remain disabled until Shadow Runtime
establishes an evidence-based threshold. The configured 60/180 second values are provisional
only and are not currently used to trigger an alert.

The current runtime does not expose centralized REST consecutive-error/retry/backoff counters
or SQLite write-failure counters. These fields are emitted as null with
`NOT_EXPOSED_BY_CURRENT_RUNTIME` rather than fabricated.

Automatic recovery remains disabled. Batch 2 first records observable failure states;
recovery policy will be enabled only after the Shadow Runtime validates those states.
