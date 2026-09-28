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
