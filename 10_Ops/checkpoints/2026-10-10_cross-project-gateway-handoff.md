# Cross-Project Handoff — Kiwoom Gateway (2026-10-10)

## Canonical source
- Repository: https://github.com/cje2142/AI-Kiwoom-Gateway
- Latest verified checkpoint commit before this handoff: `1a0bf83` (gateway login recovery test)
- Diagnostics/deployment checkpoint: `10_Ops/checkpoints/2026-10-10_adapter-diagnostics-deployment.md`
- Earlier diagnostics source checkpoint commit: `98f286293f044de6b0bc33e4db1a490c56e2bf6d`
- This repository owns Adapter lifecycle. Consumer projects must not independently restart or replace the Adapter.

## Verified state after recovery test
- User intentionally stopped the Adapter, ran the startup batch, completed Kiwoom OpenAPI+ login, and checked the endpoints.
- Gateway: `READY`, `Connected=true`
- `ExecutionEnabled=false`
- `RealtimeRegistered=true`
- `SetRealRegReturnCode=0` (raw return value recorded; do not infer more than the observed value)
- `RawRealtimeCallbackCount=0`, `LastRealtimeAt=null`
- Consumer health: `READY_NO_DATA`
- Conclusion: disconnect/login/recovery path passed; realtime data delivery is not verified.

## Safety and operational rules
- Keep order execution disabled. No order authorization.
- Adapter binds only to `127.0.0.1:18765`.
- Consumer health endpoint is `http://127.0.0.1:18766/health`.
- Gateway status endpoint is `http://127.0.0.1:18765/status`.
- A successful API connection or `RealtimeRegistered=true` does not prove a realtime callback was received.
- During the next active futures trading session, check whether `RawRealtimeCallbackCount` increases. If not, inspect subscription parameters, FIDs, and OCX callback wiring. If raw callbacks increase but `LastRealtimeAt` remains null, inspect the extractor/type mapping.

## Startup batch
- Added `Start_Kiwoom_Gateway_Login.bat` as the convenience entry point.
- It uses the existing `10_Ops/scripts/start_gateway.ps1` when the Adapter is stopped, avoids starting a duplicate when connected, and asks before restarting an Adapter process that is alive but disconnected.
- Batch file must be validated after edits. Do not start duplicate Adapter processes.

## Backup status
- Pre-deployment binary backup: `D:\\chatgpr\\_backups\\KiwoomAdapter_20261010_132444`
- Previous DLL SHA-256: `3628A0A88002E63ED73200DBAFB0030E65B4F21B87AA0A7F41CA106D36153DC4`
- Deployed diagnostics DLL SHA-256: `4B4C3DE063A14258E85A769A4C05CD142F1595427D3C4734A47E69163430CC27`
- Local working tree previously contained unrelated modified/untracked files; preserve them unless separately reviewed.

## Cross-project integration
- `AI-Futures-Trading-Master` and `AI-Trading-Market-Master` consume this Gateway as a read-only data dependency.
- Both must treat `READY_NO_DATA` as no validated market data, not as a connected/ready trading signal.
- No trading decision should infer data freshness from the Gateway connection flag alone.
