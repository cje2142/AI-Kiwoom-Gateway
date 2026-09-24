# Realtime 0B/0D Normalizer + Data Quality v0.1

Status: IMPLEMENTED / LOCAL REGRESSION PENDING  
Date: 2026-09-24

## 0B -> TRADE_PRINT

Core mapping:

- FID 20 -> source HHMMSS, date derived from received_at in Asia/Seoul
- FID 10 -> current price, native signed KRW preserved
- FID 15 -> true signed trade quantity; positive=BUY, negative=SELL
- FID 13 -> cumulative volume in SHARE
- FID 14 -> cumulative turnover, million KRW -> KRW
- FID 27/28 -> best ask/bid, native signed KRW preserved

Trade quantity sign semantics are official-spec verified. Price sign semantics remain
PENDING_DIRECT_RUNTIME; no global abs() is applied.

## 0D -> ORDERBOOK_SNAPSHOT

- FID 21 -> source HHMMSS
- ask price levels 1..10 -> FID 41..50
- bid price levels 1..10 -> FID 51..60
- ask quantity levels -> FID 61..70
- bid quantity levels -> FID 71..80
- ask quantity deltas -> FID 81..90
- bid quantity deltas -> FID 91..100
- total ask/bid quantities -> 121/125
- total deltas -> 122/126

Levels remain in native FID order. Normalizer never resorts an orderbook.

## DQ defaults

- LIVE_TRADE stale/block = 15s / 60s
- LIVE_ORDERBOOK stale/block = 3s / 10s
- freshness uses source_time vs received_at delivery latency
- historical replay age does not make the original event stale
- DIRECT_RUNTIME + verified price semantics + CONTIGUOUS is required for VERIFIED
- reconnect RESET_REQUIRED keeps sequential features degraded until reset

## Safety

Normalizer/DQ never calculates OFI, CVD, signals, participant identity or orders.
