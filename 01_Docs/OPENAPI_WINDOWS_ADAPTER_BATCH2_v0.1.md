# OpenAPI+ Windows Adapter Batch 2 v0.1

Date: 2026-09-24  
Status: PASS / SELF-CONTAINED X86 BUILD + SELF-TEST VERIFIED

## Scope

Batch 2 connects the already isolated x86 OCX host to verified KOSPI200 futures
realtime FIDs.

```text
GetFutureCodeByIndex(0)
        |
SetRealReg(front, verified FID union)
        |
OnReceiveRealData
        |
GetCommRealData(code, fid)
        |
FUTURES_TRADE_RAW / FUTURES_ORDERBOOK_RAW
        |
localhost /futures/realtime/latest
```

## Trade FIDs

20, 10, 11, 12, 27, 28, 15, 13, 14, 16, 17, 18,
195, 181, 196, 182, 183, 184, 186, 197, 246, 247, 248.

FID 15 signed trade volume and FIDs 195/196 OI fields are retained as native strings
at this layer.

## Orderbook FIDs

- quote time 21
- best ask/bid 27/28
- price L1-L5 41..45 / 51..55
- size L1-L5 61..65 / 71..75
- size delta L1-L5 81..85 / 91..95
- order count L1-L5 101..105 / 111..115
- total size/delta 121/122/125/126
- net/quote quantities 128/137
- cumulative volume 13
- expected execution 23/292

## Boundary

The Windows Adapter performs extraction only. Canonical unit/sign conversion and
Data Quality remain Core responsibilities. Participant identity remains HOLD/MISSING.


## Validation result

2026-09-24:

- self-contained win-x86 publish: PASS
- structural Adapter self-test: PASS
- futures FID registry self-test: PASS
- native realtime extractor self-test: PASS
- execution_enabled=false: PASS
- localhost_only=true: PASS
- OCX/login were intentionally not invoked during structural self-test
- Python full repository regression: 96 PASS
