# Realtime 0B/0D Normalizer + Data Quality v0.1

Status: PRODUCTION DIRECT_RUNTIME VALIDATED
Date: 2026-09-28

## 0B -> TRADE_PRINT

Core mapping:

- FID 20 -> source HHMMSS, date derived from received_at in Asia/Seoul
- FID 10 -> current price; native signed KRW preserved + canonical absolute KRW
- FID 15 -> true signed trade quantity; positive=BUY, negative=SELL
- FID 13 -> cumulative volume in SHARE
- FID 14 -> cumulative turnover, million KRW -> KRW
- FID 27/28 -> best ask/bid; native signed KRW preserved + canonical absolute KRW

Trade quantity sign semantics are official-spec verified.

Production 2026-09-28 directly verified stock price signs as direction prefixes:

```text
price_sign_semantics = VERIFIED_DIRECTION_PREFIX
canonical price = abs(native signed price)
native signed price remains preserved
```

0B Normalizer version: `realtime-0B-0.1.1`.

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

Production price validation showed absolute prices create a valid 10-level book in all 10 captured snapshots; signed-native prices without directional-prefix conversion did not.

0D Normalizer version: `realtime-0D-0.1.1`.

## DQ defaults

- LIVE_TRADE stale/block = 15s / 60s
- LIVE_ORDERBOOK stale/block = 3s / 10s
- freshness uses source_time vs received_at delivery latency
- historical replay age does not make the original event stale
- DIRECT_RUNTIME + verified price semantics + CONTIGUOUS is required for VERIFIED
- reconnect RESET_REQUIRED keeps sequential features degraded until reset
- 0B/0D CONTIGUOUS is transport/reconnect continuity only; provider sequence is unavailable

## Production replay

33 Production Raw records:

- 0B 23
- 0D 10
- VERIFIED 33
- ACCEPT 33
- unverified fields: none
- semantic hash: `597c9fae0d6c4f889047b995574b666b45c3a53ea6e4bdfaf47c4217aa7b6f3d`

## Safety

Normalizer/DQ never calculates trading signals, participant identity or orders.
Research microstructure features remain separate from source-semantic validation.
