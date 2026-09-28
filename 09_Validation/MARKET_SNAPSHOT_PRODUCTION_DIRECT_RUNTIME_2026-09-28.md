# Market Snapshot Production DIRECT_RUNTIME Validation — 2026-09-28

Status: PASS / EXPLICIT PROMOTION REVIEW COMPLETE

## Scope

Validated the read-only KOSPI/KOSDAQ aggregate Market Snapshot path:

- ka90005 -> PROGRAM_FLOW
- ka20001 -> MARKET_INDEX_BREADTH
- ka10051 -> MARKET_INVESTOR_FLOW
- ConsumerRuntime -> Market Snapshot -> Consumer Bundle readiness

This validation covers aggregate market codes only:

- KOSPI aggregate: 001
- KOSDAQ aggregate: 101

Sector rows/codes are not promoted by this review and remain a separate validation gate.

Execution/orders remained disabled throughout.

## Production capture

Manifest:

`runtime_data/validation/market_snapshot_production_20260928T032259Z/manifest.json`

Local Raw DB:

`runtime_data/validation/market_snapshot_production_20260928T032259Z/raw.sqlite3`

Both remain under ignored `runtime_data/` and are not committed to Git.

Six Production read-only captures passed:

| Market | Endpoint | Capture ID | Result |
|---|---|---|---|
| KOSPI | ka90005 | `2634b563-06cd-4d5c-8a21-6d0656bb4148` | 100 rows / return_code=0 |
| KOSPI | ka20001 | `bbd4989a-f442-46ed-bd61-3e9321fb3216` | return_code=0 |
| KOSPI | ka10051 | `265e8dae-26de-4cef-a8c4-2212981a6e64` | 28 rows / aggregate 001 |
| KOSDAQ | ka90005 | `ee34f0f3-2d45-40de-8cf0-31b23bbdfb35` | 100 rows / return_code=0 |
| KOSDAQ | ka20001 | `1dc3d936-b42c-4ea9-b409-a37842214e09` | return_code=0 |
| KOSDAQ | ka10051 | `73586893-614d-476a-b5f5-000e1d44aa76` | 32 rows / aggregate 101 |

All requests used the Production REST API in read-only mode with `execution_enabled=false`.

## ka20001 Production semantics

KOSPI:

- native current index: `-6914.34`
- canonical index: `6914.34`
- previous difference: `-166.58`
- change percent: `-2.35`
- reconstructed previous index: `7080.92`
- reconstructed change-percent absolute error: about `0.00252` percentage point
- breadth identity: `580 + 52 + 280 = 912`

KOSDAQ:

- native current index: `+849.68`
- canonical index: `849.68`
- previous difference: `+5.20`
- change percent: `+0.62`
- reconstructed previous index: `844.48`
- reconstructed change-percent absolute error: about `0.00424` percentage point
- breadth identity: `934 + 83 + 719 = 1736`

Validated aggregate-market rule:

```text
ka20001 cur_prc sign = direction prefix
canonical primary market index = abs(cur_prc)
price_sign_semantics = VERIFIED_DIRECTION_PREFIX
```

`trde_qty` and `trde_prica` remain native as-reported context. Market Snapshot v0.1 does not claim a canonical scale for those two fields.

Normalizer promoted to `ka20001-0.2.1` for the aggregate-market runtime semantics.

## ka10051 Production semantics

Production aggregate rows were directly observed and uniquely selected by official aggregate code:

- KOSPI: `001 / 종합(KOSPI)`
- KOSDAQ: `101 / 종합(KOSDAQ)`

Amount mode uses the official CLI/spec contract:

```text
native amount unit = 100 million KRW
canonical amount = native x 100,000,000 KRW
```

Observed aggregate values:

KOSPI:
- foreign: `-18786`
- institution: `-7415`
- individual: `+16937`

KOSDAQ:
- foreign: `+415`
- institution: `-21`
- individual: `-369`

Market totals are preserved from the official aggregate row. Sector rows are never summed to reconstruct the market total.

The KOSPI institution aggregate differed from the displayed sum of selected institution subcomponents by one native 100-million-KRW unit. This is treated as provider aggregation/rounding behavior; the provider aggregate is preserved and never recomputed.

## ka90005 Production compatibility extension

The new KOSPI/KOSDAQ Market Snapshot captures revealed two previously unobserved double-sign fields:

- `dfrt_trde_netprps`
- `dfrt_trde_netprps_qty`

Across the two 100-row captures:

- both fields used the `--N` form in 200/200 observed rows
- parsed negative values matched buy-minus-sell within the existing provider residual policy
- residual absolute maximum was 1 native unit
- no global double-minus rule was introduced

The field-specific whitelist now contains:

```text
dfrt_trde_netprps
dfrt_trde_netprps_qty
ndiffpro_trde_netprps
ndiffpro_trde_netprps_qty
all_netprps
```

ka90005 Normalizer version is now `ka90005-0.2.2`.

Current Market Snapshot capture semantic hashes:

- KOSPI ka90005: `a3920306959fcbf36762adfb38e7b993a8dda734dd01bae79dc5f2a3dcc7d02a`
- KOSDAQ ka90005: `da7c0df20e9f118cd5d3484bd456eed26c6795564852c0302052273e1347d043`

Historical v0.2.1 frozen evidence remains unchanged.

## Runtime timestamp ordering fix

Production replay exposed a Market Snapshot implementation bug: mixed-offset ISO timestamps were compared lexicographically.

Example:

- ka90005 source_time: `2026-09-28T12:22:00+09:00`
- ka10051 received_at: `2026-09-28T03:23:02.687540+00:00`

String comparison incorrectly preferred the `12:22` representation even though the UTC event was earlier.

The builder now compares parsed timezone-aware instants and preserves the timestamp string from the actual latest event.

Validated snapshot times after the fix:

- KOSPI: `2026-09-28T03:23:02.687540+00:00`
- KOSDAQ: `2026-09-28T03:23:02.994706+00:00`

## Production replay

Repository tools:

- `09_Validation/tools/capture_market_snapshot_production_readonly.py`
- `09_Validation/tools/replay_market_snapshot_production.py`

Replay requires explicit acknowledgement that the previously validated ka90005 Production freshness/progression series is linked.

Result:

```text
status = MARKET_SNAPSHOT_PRODUCTION_REPLAY_PASS

KOSPI:
  PROGRAM_FLOW = VERIFIED / ACCEPT
  MARKET_INDEX_BREADTH = VERIFIED / ACCEPT
  MARKET_INVESTOR_FLOW = VERIFIED / ACCEPT
  snapshot completeness = COMPLETE
  bundle readiness = READY

KOSDAQ:
  PROGRAM_FLOW = VERIFIED / ACCEPT
  MARKET_INDEX_BREADTH = VERIFIED / ACCEPT
  MARKET_INVESTOR_FLOW = VERIFIED / ACCEPT
  snapshot completeness = COMPLETE
  bundle readiness = READY

read_only = true
execution_enabled = false
auto promotion = false
```

Combined Market Snapshot semantic hash:

`50f8dbd58d07e3d4b4d1d713a1855a59fa1a890cbafd3c79c41dbe57c28c07b3`

## Promotion decision

Explicit review result:

```text
ka20001 aggregate market source verification -> DIRECT_RUNTIME
ka10051 aggregate market row source verification -> DIRECT_RUNTIME
Market Snapshot capability -> AVAILABLE
KOSPI Market Snapshot -> READY with all three current Production components
KOSDAQ Market Snapshot -> READY with all three current Production components
ka20001 sector codes -> still pending separate Sector Snapshot validation
ka10051 sector rows -> still pending separate Sector Snapshot validation
Execution/Orders -> DISABLED / NOT AUTHORIZED
automatic promotion -> disabled
```
