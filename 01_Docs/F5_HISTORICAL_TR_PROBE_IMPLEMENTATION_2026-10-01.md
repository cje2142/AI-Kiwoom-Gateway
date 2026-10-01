# F5 Historical TR Probe Implementation — 2026-10-01

Status: IMPLEMENTED / COMPILE PASS / SELF-TEST PASS / LIVE TR NOT YET EXECUTED

## Scope

Added an isolated read-only probe for Kiwoom OpenAPI+ `opt50015` (선물미결제약정일차트요청).

The frozen Gateway v0.1 consumer contract is unchanged.

## Invocation

The probe is opt-in only:

```
AI.Kiwoom.OpenApi.WindowsAdapter.exe --f5-history-probe --f5-history-probe-output <path>
```

Behavior:
- implies manual OpenAPI+ login request
- discovers current KOSPI200 front futures contract
- submits one `opt50015` request
- captures raw broker strings for 현재가 / 체결시간 / 미결제약정 / 미결제증감
- writes raw JSON
- exposes no account or order method
- does not normalize or promote the result

## Validation

Compile:
- separate output path used because the currently running Adapter process held the normal Release EXE
- result: 0 warnings / 0 errors

Structural self-test:
- PASS
- execution_enabled=false
- localhost_only=true
- ocx_instantiated=false during self-test
- futures FID registry/realtime extractor/buffer remain PASS

## Runtime safety

The existing running Adapter PID was not terminated or replaced.

Live `opt50015` execution is intentionally pending because:
- the currently running adapter predates this build
- runtime must use the explicit probe build/start path
- time-unit semantics and pagination depth remain unverified

No F5 historical coverage promotion is allowed yet.

## Next validation gates

1. Run one manual-login read-only `opt50015` probe.
2. Verify row count, timestamp format, and historical depth.
3. Verify `time_unit=1` semantics.
4. Verify continuation flag and pagination behavior.
5. Check front-contract rollover limitations.
6. Only then expand to `opt50007` and `opt50016`.
