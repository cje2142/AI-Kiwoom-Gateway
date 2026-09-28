# OpenAPI+ Futures Normalizer + DQ v0.1

Date: 2026-09-28
Status: PASS / PRODUCTION DIRECT_RUNTIME PROMOTED AFTER EXPLICIT REVIEW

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

FID15 sign is field-specifically mapped to BUY/SELL. Production runtime on 2026-09-28 verified traded/quoted/OHLC futures price signs as direction prefixes. Native signed prices remain preserved and canonical prices use absolute values under the endpoint-specific `VERIFIED_DIRECTION_PREFIX` rule.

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
- source verification is DIRECT_RUNTIME for the validated Production trade/orderbook paths
- reconnect/buffer overflow RESET_REQUIRED prevents sequential-feature continuity
- price-sign semantics are `VERIFIED_DIRECTION_PREFIX` for validated traded/quoted/OHLC and five-level quote prices
- participant identity remains HOLD and is not inferred

Participant identity remains HOLD/MISSING. It is never inferred from trade/orderbook pressure.


## Validation result

2026-09-24 offline baseline:

- OpenAPI+ futures segment/Normalizer/DQ focused tests: 8 PASS
- full Python repository regression: 109 PASS
- replay CLI import/help path: PASS
- self-contained win-x86 Adapter publish: PASS
- Adapter structural/FID/extractor/buffer self-test: PASS

2026-09-28 Production runtime:

- Production login: READY / `ServerType=PRODUCTION`
- front contract: `A016C000 / F 202612`
- bounded Raw capture: 68 events (42 orderbook / 26 trade)
- AdapterSequence: strictly increasing / unique / no overflow
- freshness: no future or stale violations
- price-sign semantic audit: PASS
- Normalizer versions: trade/orderbook `0.1.1`
- DIRECT_RUNTIME replay: VERIFIED 68 / ACCEPT 68 / no unverified fields
- semantic hash: `c7aac88ee5d27eac7a2d0a157155780cab51f7c608c16228efabeab749dba49d`
- auto promotion: false
- evidence: `09_Validation/OPENAPI_FUTURES_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`
