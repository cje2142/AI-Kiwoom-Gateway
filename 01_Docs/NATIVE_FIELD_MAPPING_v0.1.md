# AI-Kiwoom-Gateway
## Kiwoom Native Field Mapping v0.1

Status: DOCUMENTED / PENDING_DIRECT_RUNTIME  
Date: 2026-09-24

## 1. Purpose

Defines semantic mapping from Kiwoom native fields/FIDs into Gateway canonical identities.

```text
Raw Payload
-> Native Field Mapping
-> Normalizer
-> Canonical Event
```

Mapping defines identity only. Parsing, sign handling, type conversion, unit conversion, timestamp assembly and invalid-value handling belong to Normalizer.

## 2. Verification States

```text
DIRECT_RUNTIME
SPEC_VERIFIED
SPEC_MIRROR_VERIFIED
INFERRED
UNVERIFIED
HOLD
```

Current mapping is documented from existing project validation plus current spec references. ka90005, ka10063 and realtime 0B/0D completed DIRECT_RUNTIME production validation on 2026-09-28; OpenAPI+ futures keeps its separate Production validation gate.

## 3. ka90005 — Program Trading Trend

Verification:

```text
LOCAL KIWOO MCLI SPEC SHOW: PASS
Spec state: SPEC_VERIFIED
Runtime sample state: DIRECT_RUNTIME VALIDATED 2026-09-28
```

Direct local spec comparison confirmed:

```text
POST /api/dostk/mrkcond

Required request body:
date
amt_qty_tp
mrkt_tp
min_tic_tp
stex_tp

Response root:
prm_trde_trnsn
```

Response family:

```text
program trading trend / time-series rows
```

Canonical capabilities:

```text
arbitrage.sell_amount
arbitrage.buy_amount
arbitrage.net_buy_amount
non_arbitrage.sell_amount
non_arbitrage.buy_amount
non_arbitrage.net_buy_amount
arbitrage.sell_quantity
arbitrage.buy_quantity
arbitrage.net_buy_quantity
non_arbitrage.sell_quantity
non_arbitrage.buy_quantity
non_arbitrage.net_buy_quantity
total.sell_amount
total.buy_amount
total.net_buy_amount
context.kospi200
context.basis
source_time_raw
```

Request context must be retained together with response because market/type/unit selectors affect replay semantics.

Local CLI also reports a capture-observed source quirk:

```text
some negative numeric fields may arrive as --N
```

A 2026-09-24 Kiwoom demo REST runtime sample obtained through `kiwoomcli` reproduced the double-sign form consistently in the following fields:

```text
ndiffpro_trde_netprps
ndiffpro_trde_netprps_qty
all_netprps
```

2026-09-28 Production Market Snapshot captures added direct evidence for two more field-specific double-sign forms:

```text
dfrt_trde_netprps
dfrt_trde_netprps_qty
```

Across KOSPI and KOSDAQ 100-row captures, both newly observed fields used `--N` consistently and matched buy-minus-sell with absolute residual at most one native step. The current validated field-specific whitelist is therefore:

```text
dfrt_trde_netprps
dfrt_trde_netprps_qty
ndiffpro_trde_netprps
ndiffpro_trde_netprps_qty
all_netprps
```

A global `--N` repair remains prohibited.

First-row arithmetic cross-check:

```text
6235489 - 6988962 = -753473  -> source returned --753473
57417   - 71488   = -14071   -> source returned --14071
6715131 - 7388558 = -673427  -> source returned --673427
```

This is strong evidence that the extra leading minus is a source-format quirk for negative net fields in this sample. The observation is not assumed exhaustive. Do not apply a global `--` repair to all fields. A field-specific versioned normalizer rule should be activated only after the same behavior is reproduced through the Gateway Raw-capture path.

The same demo sample returned times such as `200500` while the local validation session occurred earlier in the day. Therefore demo `cntr_tm` is valid for payload-shape/timestamp-format validation but must not be treated as current wall-clock freshness evidence.

Do not interpret program flow strength at mapping layer.

Canonical event candidate:

```text
PROGRAM_FLOW
```

## 4. ka10063 — Intraday Investor Trading

Verification:

```text
LOCAL KIWOO MCLI SPEC SHOW: PASS
Spec state: SPEC_VERIFIED
Runtime sample state: DIRECT_RUNTIME VALIDATED 2026-09-28
```

Direct local spec comparison confirmed:

```text
POST /api/dostk/mrkcond

Required request body:
mrkt_tp
amt_qty_tp
invsr
frgn_all
smtm_netprps_tp
stex_tp

Response root:
opmr_invsr_trde
```

Native-to-canonical identity notes:

```text
prev_pot_netprps_qty -> flow.previous_net_buy_quantity
netprps_irds         -> flow.net_buy_quantity_change
```

Canonical capabilities:

```text
symbol
symbol_name
quote.current_price
quote.previous_sign
quote.previous_difference
quote.change_pct
market.cumulative_volume
flow.net_buy_amount
flow.previous_net_buy_amount
flow.buy_amount
flow.sell_amount
flow.net_buy_amount_change
flow.buy_amount_change
flow.sell_amount_change
flow.net_buy_quantity
flow.previous_net_buy_quantity
flow.buy_quantity
flow.sell_quantity
flow.net_buy_quantity_change
flow.buy_quantity_change
flow.sell_quantity_change
```

### Participant identity rule

Participant identity is part of request context, not something to reconstruct from response values.

Required replay context includes the original investor selector and market/type selectors.

Canonical participant structure:

```json
{
  "participant": {
    "source_code": "<native request code>",
    "canonical_type": "<mapped participant class>"
  }
}
```

Never reinterpret stock investor flow as KOSPI200 futures participant flow.

### 2026-09-28 production runtime validation

A read-only Production capture using ALL market / FOREIGN / KRX / foreign_all=1 returned 800 rows and passed deterministic Normalizer and DQ replay.

Validated sign rules are narrow and endpoint-specific:

```text
--N -> -N only for the documented/production-validated ka10063 fields
cur_prc native sign = direction prefix
canonical current_price_krw = abs(cur_prc)
native signed cur_prc remains preserved
```

Cross-field checks:

```text
quantity level identity: 800/800 exact
quantity change identity: 800/800 exact
current - previous quantity = change: 800/800 exact
amount identities: 800/800 within +/-1 native million-KRW unit
cur_prc direction vs pred_pre: 800/800 consistent
change_pct reconstructed from abs(cur_prc): 800/800 within 0.01 percentage point
```

No global double-minus repair or global price abs() rule is authorized.

Evidence: `09_Validation/KA10063_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`.

## 5. 0B — Stock Trade Realtime

Core FID mapping intent:

| FID | Canonical identity |
|---:|---|
| 20 | source_time_raw |
| 10 | trade.price |
| 11 | market.previous_difference |
| 12 | market.change_pct |
| 15 | trade.signed_volume |
| 13 | market.cumulative_volume |
| 14 | market.cumulative_turnover |
| 16 | market.open |
| 17 | market.high |
| 18 | market.low |
| 25 | market.previous_sign |
| 27 | quote.best_ask |
| 28 | quote.best_bid |
| 228 | trade.execution_strength |
| 290 | session.source_code |
| 1030 | execution.sell_volume |
| 1031 | execution.buy_volume |
| 1314 | execution.net_buy_volume |
| 1315 | execution.single_sell_volume |
| 1316 | execution.single_buy_volume |
| 9081 | exchange.source_code |

Raw value strings are preserved first. Numeric/sign normalization occurs later.

Production 2026-09-28 directly verified 0B stock-price signs as direction prefixes. Native signed values remain preserved, while canonical stock prices use `abs(native)` under the endpoint-specific `VERIFIED_DIRECTION_PREFIX` rule. FID10 direction matched FID11 direction 23/23, reconstructed change percentage matched 23/23 within 0.01 percentage point, and absolute FID27/FID28 best ask/bid matched 0D level-1 prices 23/23.

Critical semantic rule:

```text
signed trade / execution flow
!= foreign participant flow
!= institutional participant flow
```

Canonical event candidate:

```text
TRADE_PRINT
```

## 6. 0D — Stock Orderbook Realtime

10-level depth mapping intent:

```text
Ask price:        FID 41-50
Bid price:        FID 51-60
Ask quantity:     FID 61-70
Bid quantity:     FID 71-80
Ask qty delta:    FID 81-90
Bid qty delta:    FID 91-100
```

Aggregate mapping intent:

| FID | Canonical identity |
|---:|---|
| 21 | source_time_raw |
| 121 | depth.total_ask_quantity |
| 122 | depth.total_ask_quantity_change |
| 125 | depth.total_bid_quantity |
| 126 | depth.total_bid_quantity_change |
| 23 | auction.expected_price |
| 24 | auction.expected_quantity |
| 128 | depth.net_bid_quantity |
| 129 | depth.bid_ratio |
| 138 | depth.net_ask_quantity |
| 139 | depth.ask_ratio |

Normalized depth becomes structured levels:

```json
{
  "asks": [{"level": 1, "price": null, "quantity": null, "quantity_change": null}],
  "bids": [{"level": 1, "price": null, "quantity": null, "quantity_change": null}]
}
```

Raw FIDs remain preserved separately.

Production 2026-09-28 directly verified 0D price signs as direction prefixes. Across 10 full-depth Production snapshots, absolute prices produced valid ask ascending / bid descending ordering and a valid level-1 spread 10/10; signed-native prices without conversion produced valid full-depth ordering 0/10. Native signed prices remain preserved and canonical level prices use `abs(native)` only under the 0D `VERIFIED_DIRECTION_PREFIX` rule.

Continuity remains transport/reconnect scoped because 0B/0D expose no provider sequence; do not infer provider-record completeness.

Evidence: `09_Validation/REALTIME_0B0D_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`.

## 7. OpenAPI+ KOSPI200 Futures Realtime

Production 2026-09-28 directly validated the front contract `A016C000 / F 202612` through the Windows OCX Adapter.

Validated price rules are endpoint-specific:

```text
native futures traded/quoted/OHLC price sign = direction prefix
canonical futures price = abs(native signed price)
native signed value remains preserved
price_sign_semantics = VERIFIED_DIRECTION_PREFIX
```

Production evidence:

```text
trade events: 26
orderbook events: 42
current price vs previous-difference direction: 26/26
change-percent reconstruction: 26/26 within 0.02 percentage point
absolute OHLC structure: 26/26
five-level absolute ask ascending: 42/42
five-level absolute bid descending: 42/42
absolute best ask >= bid: 42/42
signed-native best ask >= bid without conversion: 0/42
future/stale violations: 0
AdapterSequence: strictly increasing, unique, no overflow
DQ replay: VERIFIED 68 / ACCEPT 68
```

Theoretical price, basis/divergence and KOSPI200 context remain native context values. Participant identity remains HOLD and is never reconstructed from microstructure.

Evidence: `09_Validation/OPENAPI_FUTURES_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`.

## 8. OFI Policy

Primary OFI must use sequential absolute orderbook snapshots:

```text
previous absolute snapshot
vs
current absolute snapshot
```

Broker-provided previous-delta fields are secondary diagnostics only.

## 9. KRX/NXT Separated Fields

Fields that returned zero or inactive values in demo validation remain:

```text
RAW_CAPTURE
+
RESEARCH/HOLD
```

Do not interpret zero as verified economic zero until availability is directly validated.

## 10. Registry Requirements

Each mapping record should eventually carry:

```text
native id/key
native type
native unit
canonical identity
timestamp semantics
sign semantics
request context
verification state
normalizer rule id
usage class
verification date/source
```

## 11. Current State

```text
ka90005: Production series 6 captures / 161-row replay PASS / DIRECT_RUNTIME 2026-09-28
ka10063: local spec PASS / Production Raw 800-row replay PASS / DIRECT_RUNTIME 2026-09-28
ka20001 market aggregate 001/101: Production replay PASS / DIRECT_RUNTIME 2026-09-28
ka10051 market aggregate 001/101: Production replay PASS / DIRECT_RUNTIME 2026-09-28
Market Snapshot KOSPI/KOSDAQ: COMPLETE + READY / DIRECT_RUNTIME 2026-09-28
ka20001 representative sector paths 008/013/021/119/124/111: Production replay PASS / DIRECT_RUNTIME 2026-09-28
ka10051 matching representative sector rows: Production replay PASS / DIRECT_RUNTIME 2026-09-28
Sector Snapshot representative 6 paths: COMPLETE + READY / relative strength RESEARCH / DIRECT_RUNTIME 2026-09-28
0B: Production Raw 23-event replay PASS / DIRECT_RUNTIME 2026-09-28
0D: Production Raw 10-event replay PASS / DIRECT_RUNTIME 2026-09-28
OpenAPI+ Futures trade: Production Raw 26-event replay PASS / DIRECT_RUNTIME 2026-09-28
OpenAPI+ Futures orderbook: Production Raw 42-event replay PASS / DIRECT_RUNTIME 2026-09-28
```

Promotion target:

```text
DOCUMENTED
-> local spec comparison
-> raw sample capture
-> deterministic normalization test
-> DIRECT_RUNTIME
```
