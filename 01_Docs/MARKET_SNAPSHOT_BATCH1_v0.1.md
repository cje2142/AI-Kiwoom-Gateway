# Market Snapshot Batch 1 v0.1

Date: 2026-09-24  
Status: PASS / MARKET SNAPSHOT DEGRADED CONTRACT VERIFIED

## Scope

Batch 1 exposes the market-wide data that is already verified in Gateway without
inventing missing sources.

Current verified market-wide input:

- ka90005 PROGRAM_FLOW
- KOSPI200 reference context carried by ka90005 for KOSPI

Explicitly not treated as market-wide input:

- ka10063 STOCK_INVESTOR_FLOW (stock-level rows)
- stock 0B/0D microstructure
- futures microstructure as participant identity

## Output

`GET /v1/markets/{market}/snapshot`

The snapshot contains:

- program arbitrage net buy KRW
- program non-arbitrage net buy KRW
- total program net buy KRW
- KOSPI200 reference value for KOSPI only
- explicit missing state for market breadth
- explicit missing state for aggregate investor flow
- explicit missing state for KOSPI/KOSDAQ primary index

## Readiness

With current sources, a valid ka90005 event produces a snapshot but readiness is
DEGRADED, not READY.

A BLOCKED latest PROGRAM_FLOW event changes the market bundle to HOLD while the
last usable snapshot remains unchanged.

## Ordering

ka90005 returns multiple intraday rows in one Raw capture. All rows share the
same store_sequence, so Market Runtime chooses the newest source_time rather than
the largest row_index. This prevents older rows later in the payload from
overwriting the current market state.

## Safety

- no aggregation of ka10063 stock rows into fake total-market investor flow
- no inferred foreign/institution futures flow
- no missing-to-zero conversion
- no trading or regime judgment


## Validation result

2026-09-24:

- Market Snapshot builder/runtime/API focused tests: 7 PASS
- full Python repository regression: 140 PASS
- market snapshot capability: AVAILABLE_DEGRADED
- breadth: PENDING
- aggregate investor flow: PENDING
- primary KOSPI/KOSDAQ index: PENDING
- no synthetic market-wide flow was created from ka10063 stock rows
