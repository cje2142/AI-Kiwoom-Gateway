# OpenAPI+ Futures Normalizer + DQ v0.1

Date: 2026-09-24  
Status: PASS / SHARED RAW SEGMENT + NORMALIZER + DQ REGRESSION VERIFIED

## Pipeline

```text
OpenAPI+ OCX
-> Windows x86 Adapter
-> localhost sequence buffer
-> Python Raw Capture
-> shared NDJSON Realtime Segment
-> Futures Normalizer
-> Futures Data Quality
```

## Trade normalization

`FUTURES_TRADE_RAW -> FUTURES_TRADE_PRINT`

Core FIDs:

- 20 source HHMMSS
- 10 current price native decimal
- 15 signed trade quantity CONTRACT
- 13 cumulative volume CONTRACT
- 195 open interest CONTRACT
- 196 open-interest change CONTRACT
- 181 previous-day OI change
- 182/183/184/186/197 theoretical/basis/index context
- 246/247/248 OI context

FID15 sign is field-specifically mapped to BUY/SELL. Price signs are preserved
and remain PENDING_DIRECT_RUNTIME.

## Orderbook normalization

`FUTURES_ORDERBOOK_RAW -> FUTURES_ORDERBOOK_SNAPSHOT`

Five native levels are preserved without sorting:

- ask/bid price 41..45 / 51..55
- ask/bid size 61..65 / 71..75
- size delta 81..85 / 91..95
- order count 101..105 / 111..115

Totals and auction context remain native-value based.

## Data Quality

Gateway defaults:

- futures trade stale/block: 15s / 60s
- futures orderbook stale/block: 3s / 10s
- transport must be OCX_REALTIME
- source verification remains PENDING_DIRECT_RUNTIME until a current market-time Gateway sample passes
- reconnect/buffer overflow RESET_REQUIRED prevents sequential-feature continuity
- price-sign semantics must be verified before VERIFIED/ACCEPT

Participant identity remains HOLD/MISSING. It is never inferred from trade/orderbook pressure.


## Validation result

2026-09-24:

- OpenAPI+ futures segment/Normalizer/DQ focused tests: 8 PASS
- full Python repository regression: 109 PASS
- replay CLI import/help path: PASS
- self-contained win-x86 Adapter publish: PASS
- Adapter structural/FID/extractor/buffer self-test: PASS
- actual current market-time OCX runtime sample: pending
