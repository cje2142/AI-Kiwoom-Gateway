# Phase 7 DIRECT_RUNTIME Preflight v0.1

Date: 2026-09-24  
Status: IMPLEMENTED / LOCAL REGRESSION PASS

## Goal

Provide one safe command that checks whether the Gateway is ready to begin the
bounded read-only Phase 7 market-time validation sequence.

The preflight itself performs no Kiwoom production market-data request.

## Checks

- KIWOOM_APP_KEY / KIWOOM_APP_SECRET presence only; values are never emitted
- required Phase 7 production validation tools exist
- Git working tree is clean
- OpenAPI+ self-contained win-x86 executable exists
- OpenAPI+ structural self-test passes
- execution_enabled=false and localhost_only=true are confirmed by self-test
- current Seoul clock is inside the normal weekday 09:00-15:30 window

## Safety boundary

- read_only=true
- execution_enabled=false
- production_request_performed=false
- secret_values_emitted=false
- clock-window eligibility does not infer KRX holidays
- runtime_ready never promotes DIRECT_RUNTIME automatically

## Command

```powershell
python .\09_Validation\tools\phase7_direct_runtime_preflight.py
```

Use `--require-runtime-ready` only when a nonzero exit code is desired if
credentials or the normal KRX clock window are not ready.

## Validation result

- focused tests: 3 PASS
- full Gateway regression: 170 PASS
- OpenAPI+ structural self-test: PASS
- no production request executed during validation
