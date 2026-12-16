# Gateway Startup / BAT / PID Record — 2026-12-16

## Scope

Record the operator-reported Windows startup diagnosis, the narrowly scoped PID-record cleanup, the BAT echo-suppression edit, and the subsequent successful BAT output. This is an operational handoff record; it does not claim that the full storage/persistence pipeline has been validated.

## 1. Adapter PID-record mismatch diagnosis and cleanup

- The managed Adapter PID record `runtime_data/ops/pids/adapter.json` contained PID `2212` and the Adapter executable marker.
- Process inspection identified PID `2212` as unrelated `claude.exe`, not `AI.Kiwoom.OpenApi.WindowsAdapter.exe`.
- The startup script correctly refused to start another Adapter while the PID record resolved to a different process (`PID_MISMATCH`).
- After explicit operator approval, only `adapter.json` was backed up and removed. No process was terminated or modified; the Consumer PID record was left unchanged; Adapter autostart was not performed as part of the cleanup.
- Backup: `runtime_data/ops/pids/adapter.json.pre-cleanup-20261216_105417.bak`.
- Operator-reported cleanup result: `PID_RECORD_CLEANED`; confirmed PID `2212`; confirmed process `claude.exe`; Consumer record and processes unchanged.

## 2. BAT output suppression edit

- File: `Start_Kiwoom_Gateway_Login_Final_StatusCheck.bat`.
- Exact minimal edit: line 90 changed from
  `for /l %%I in (1,1,30) do (`
  to
  `@for /l %%I in (1,1,30) do (`.
- Purpose: suppress echo of the repeated internal polling loop without changing its polling logic or the later Adapter/Consumer diagnostic sections.
- Backup: `Start_Kiwoom_Gateway_Login_Final_StatusCheck.bat.pre-echo-fix-20261216_105940.bak`.
- Operator-reported SHA-256 after edit: `F6852A3A5CB9C665BA952CD232501D63C318E4FF2CE8B6E1F8E925531E639059`.

## 3. Operator-reported BAT execution result

On 2026-12-16, the operator ran the BAT after the edit and reported normal output:

- The repeated internal `for /l` / `for /f` polling command block was no longer echoed.
- The existing `[INFO] Waiting for Gateway connection...` message remained.
- The final Gateway Connection Diagnosis and Consumer Health sections remained visible.
- The first startup status was `WAITING_FOR_OPENAPI_LOGIN` / `OPENAPI_NOT_CONNECTED`, followed by the polling result `OPENAPI_CONNECTED` when the API reported `Connected=True`.
- Final Adapter status: `READY`; OpenAPI `Connected=True`; `ServerType=PRODUCTION`; `FrontFutureCode=A0173000`; `RealtimeRegistered=True`; `SetRealRegReturnCode=0`; `ExecutionEnabled=False`.
- Reported raw realtime callback count was `36`; the script correctly qualified callback count as evidence of callbacks observed, not proof of current market-data freshness.
- Consumer health: `READY`; API `0.1`; `read_only=true`; `execution_enabled=false`; `raw_market_stream_exposed=false`; `feature_usage_class=RESEARCH`.

## 4. Boundaries / interpretation

- The BAT output suppression change is confirmed by the operator's successful execution report.
- The startup sequence and final Adapter/Consumer status are operator-pasted runtime evidence, not an independently rerun test by the repository writer.
- No Adapter/Consumer process was stopped or restarted by this documentation action.
- No order execution was enabled. No order path or persistence pipeline validation is claimed.
- A callback count alone does not establish fresh or continuous market data.
