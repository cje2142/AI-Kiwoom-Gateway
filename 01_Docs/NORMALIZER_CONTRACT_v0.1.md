# AI-Kiwoom-Gateway
## Normalizer Contract v0.1

Status: DESIGNED  
Date: 2026-09-24

## 1. Responsibility

```text
Raw Collector Event
-> Normalizer
-> Normalized Candidate
-> Data Quality Engine
-> Final Common Event
```

Normalizer performs deterministic canonical conversion only. It must not perform stale judgment, signal generation, participant inference, feature calculation, or strategy logic.

## 2. Normalized Candidate

Each output carries:

- candidate_schema_version
- normalizer_version
- candidate_id
- source / source_channel / source_endpoint / transport
- event_type / asset_class / symbol / market
- source_time / source_time_quality
- received_at / normalized_at
- lineage
- normalization report
- payload

Final `data_quality` is intentionally absent at this stage.

## 3. Lineage

Every candidate must be traceable to Raw:

```text
capture_id
collector_id
collector_sequence
request_id
subscription_id
row_index
field_map_version
collector_contract_version
```

## 4. Determinism

`candidate_id` is deterministic from stable lineage + event identity + normalizer version. Same Raw input and same Normalizer version must yield the same semantic output. Replay comparisons ignore `normalized_at`.

## 5. REST Row Expansion

One REST response remains one Raw Capture. Normalizer may expand rows:

```text
ka90005 -> N PROGRAM_FLOW candidates
ka10063 -> N STOCK_INVESTOR_FLOW candidates
```

Each row candidate carries `row_index`.

Realtime mapping is 1:1 by default:

```text
0B -> TRADE_PRINT
0D -> ORDERBOOK_SNAPSHOT
```

## 6. Numeric Parsing

Allowed lexical forms may include whitespace, leading sign, commas and decimal points when the Field Registry permits them.

Rules:

- trim outer whitespace
- remove registered thousands separators
- parse with Decimal semantics when practical
- convert units only when native unit is verified
- never apply global `abs()`

## 7. Sign Semantics

Each numeric field must declare one of:

```text
PRICE_DIRECTION_PREFIX
TRUE_SIGNED_VALUE
UNSIGNED_VALUE
SIGN_CODE
UNKNOWN
```

A negative unsigned value is not automatically repaired. Malformed strings such as `--123` or `+-123` are invalid unless a field-specific broker quirk has been directly validated and versioned.

## 8. Missing / Empty / Zero

These are distinct:

```text
key absent -> MISSING_FIELD
null -> SOURCE_NULL
"" / whitespace -> EMPTY_STRING
"0" / 0 -> numeric zero
```

Missing values must never be silently replaced with zero.

## 9. Canonical Units

Default canonical units:

```text
money      -> KRW
quantity   -> SHARE / CONTRACT
percentage -> PERCENT (1.25 means 1.25%)
index      -> INDEX_POINT
time       -> timezone-aware ISO-8601
```

Examples such as million-KRW to KRW or thousand-shares to SHARE are allowed only when the native unit is directly registered.

## 10. Timestamp Policy

Business timezone: `Asia/Seoul`.

Source-time quality:

```text
EXACT
DERIVED_DATE
RECEIVE_TIME_FALLBACK
MISSING
```

HHMMSS values are combined with verified trading-date context. Date selection priority:

1. explicit source trading date
2. REST request trading date
3. Gateway market-session context
4. received_at date as final fallback

If source time cannot be established, keep `source_time = null`; do not silently overwrite with `received_at`.

## 11. Symbol Policy

Symbols remain strings. Leading zeros are preserved. Prefix removal is source-specific and requires a verified rule.

Market-wide events may use:

```json
{"symbol": null, "market": "KOSPI"}
```

Never invent fake symbols such as `000000` or `MARKET`.

## 12. Participant Identity

For ka10063, participant identity comes from original request context. It must not be inferred from response values. Missing participant context is explicit and may lower downstream quality.

## 13. Orderbook

0D native FIDs are normalized into level structures while Raw FIDs remain in Raw Store. Level order follows native FID mapping; Normalizer must not resort snapshots to hide inconsistent source data.

Primary OFI is not calculated here.

## 14. Normalization Status

Normalizer-internal status:

```text
OK
PARTIAL
INVALID
```

This is distinct from final Data Quality.

Candidate normalization report may contain:

- parsed_fields
- missing_fields
- invalid_fields
- transformations
- notes

## 15. Prohibited Normalizer Behavior

- stale judgment
- OFI / CVD / trade-imbalance calculation
- market-regime inference
- participant inference
- smart-money inference
- buy/sell signal generation
- support/resistance calculation
- order execution
