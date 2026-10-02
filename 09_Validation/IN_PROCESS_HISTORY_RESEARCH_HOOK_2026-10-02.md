# In-Process Historical Research Hook — 2026-10-02

Status: IMPLEMENTED / BUILD PASS / SELF-TEST PASS / RUNTIME RESTART PENDING

## Purpose

Allow read-only Kiwoom historical research TRs to execute inside the same OpenAPI+ Adapter process that owns the logged-in OCX session.

This avoids launching a second OCX process that cannot reuse the existing login session.

## Safety boundary

The hook is OFF by default.

Enable only with:
- --research-history-probe

When disabled:
- existing localhost surface remains unchanged.

When enabled:
- one additional localhost GET endpoint is exposed:
  /research/futures/history-probe?time_unit=1&time_search=HHMMSS

The endpoint:
- requires Adapter READY + Connected;
- uses the already discovered front futures contract;
- runs read-only OPT50011 then OPT50029;
- contains no account query;
- contains no order/amend/cancel path;
- keeps execution_enabled=false.

## TRs

OPT50011:
- 선옵호가잔량추이요청
- captures 호가시간
- 매도호가총잔량 FID121
- 매수호가총잔량 FID125
- continuation metadata

OPT50029:
- 선물분차트요청
- captures current/OHLC/time
- continuation metadata

## Threading

OpenAPI+ OCX calls are dispatched onto the Adapter WinForms UI thread.
This preserves the COM/STA ownership boundary.

## Validation

Built to isolated output path while Production Adapter remained running.

Result:
- build: 0 warnings / 0 errors
- self-test: OPENAPI_ADAPTER_SELF_TEST_PASS
- execution_enabled=false
- localhost_only=true
- entrypoint_sta=true
- ocx_instantiated=false during self-test
- realtime FID registry/extractor/buffer PASS

The currently running Production Adapter was NOT stopped or replaced.

## Runtime gate

A controlled Adapter restart is required before the new opt-in hook can exist in memory.

On that restart:
1. start Adapter with --login --research-history-probe;
2. user completes normal OpenAPI+ login;
3. verify READY/PRODUCTION/realtime;
4. call localhost research GET once;
5. inspect OPT50011 row_count, continuation, oldest quote time;
6. inspect OPT50029 row_count, continuation, oldest 5-minute timestamp;
7. do not promote historical coverage until date reach is demonstrated.
