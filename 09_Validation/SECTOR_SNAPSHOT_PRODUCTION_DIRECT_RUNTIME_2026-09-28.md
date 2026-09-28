# Sector Snapshot Production DIRECT_RUNTIME Validation — 2026-09-28

Status: PASS / EXPLICIT PROMOTION REVIEW COMPLETE

## Scope

Validated the read-only Sector Snapshot path using current Production data:

- ka20001 non-aggregate sector code -> SECTOR_INDEX
- ka10051 provider sector row -> SECTOR_INVESTOR_FLOW
- current Production Market Snapshot -> parent market reference
- ConsumerRuntime -> Sector Snapshot -> Consumer Bundle readiness

Representative paths:

KOSPI:
- 008 / 화학
- 013 / 전기/전자
- 021 / 금융

KOSDAQ:
- 119 / 화학
- 124 / 전기/전자
- 111 / 금융

This is representative same-schema path validation. It is not a claim that every future provider sector code was individually sampled.

Execution/orders remained disabled throughout.

## Production capture

Manifest:

`runtime_data/validation/sector_snapshot_production_20260928T063249Z/manifest.json`

Raw DB:

`runtime_data/validation/sector_snapshot_production_20260928T063249Z/raw.sqlite3`

Both are under ignored `runtime_data/` and are not committed to Git.

The bounded run captured 12 read-only responses:

- KOSPI current Market Snapshot sources: ka90005 + ka20001 aggregate + ka10051
- KOSPI representative sector ka20001: 008 / 013 / 021
- KOSDAQ current Market Snapshot sources: ka90005 + ka20001 aggregate + ka10051
- KOSDAQ representative sector ka20001: 119 / 124 / 111

All 12 captures:
- persisted successfully
- provider return_code = 0
- read_only = true
- execution_enabled = false

The same market-scoped ka10051 responses contained the sector-investor rows used for the six Sector Snapshots.

## Sector semantic audit

All six representative ka20001 sector captures passed:

- current-index sign direction matched previous-difference direction: 6/6
- canonical sector index = abs(native cur_prc)
- change-percent reconstruction matched the provider value within about 0.004 percentage point
- rising + unchanged + falling = formed-stock count: 6/6

Observed examples:

| Market | Code | Name | Canonical index | Change % | Breadth identity |
|---|---:|---|---:|---:|---|
| KOSPI | 008 | 화학 | 4870.58 | +3.20% | 100 + 3 + 18 = 121 |
| KOSPI | 013 | 전기/전자 | 112932.38 | -4.46% | 43 + 2 + 35 = 80 |
| KOSPI | 021 | 금융 | 1125.78 | -0.80% | 97 + 8 + 36 = 141 |
| KOSDAQ | 119 | 화학 | 2174.32 | +0.31% | 58 + 6 + 55 = 119 |
| KOSDAQ | 124 | 전기/전자 | 1750.73 | +0.14% | 143 + 13 + 144 = 300 |
| KOSDAQ | 111 | 금융 | 1401.92 | +1.18% | 44 + 15 + 38 = 97 |

Validated sector-index rule:

```text
native ka20001 sector cur_prc sign = direction prefix
canonical sector index = abs(native cur_prc)
price_sign_semantics = VERIFIED_DIRECTION_PREFIX
```

Sector volume/turnover remain native as-reported context and are not canonicalized.

## Sector investor-flow audit

The provider ka10051 rows contained exactly one matching row for each representative sector code.

Provider names were preserved:
- 화학
- 전기/전자
- 금융

Amount-mode unit remains the official contract:

```text
native amount unit = 100 million KRW
canonical sector flow = native x 100,000,000 KRW
```

Sector rows are selected directly by provider sector code. They are not summed to reconstruct market totals.

## Current Production Market reference

The same validation run rebuilt current KOSPI/KOSDAQ Market Snapshots first.

Both parent Market Snapshots were READY before sector events were accepted.

Observed parent change percentages:
- KOSPI: -2.70%
- KOSDAQ: +0.25%

Relative strength remains descriptive only:

```text
sector relative strength =
sector change percent - parent market change percent

usage_class = RESEARCH
```

It is not a trade signal or sector ranking.

## Sector Snapshot replay

Repository tools:

- `09_Validation/tools/capture_sector_snapshot_production_readonly.py`
- `09_Validation/tools/replay_sector_snapshot_production.py`

Replay requires explicit acknowledgement of:
- linked ka90005 Production freshness evidence
- explicit representative sector DIRECT_RUNTIME review

Result for all six sector paths:

```text
SECTOR_INDEX = VERIFIED / ACCEPT
SECTOR_INVESTOR_FLOW = VERIFIED / ACCEPT
market_reference = AVAILABLE
snapshot completeness = COMPLETE
bundle readiness = READY
read_only = true
execution_enabled = false
feature_usage_class = RESEARCH
```

Combined Sector Snapshot semantic hash:

`06132646272779f0a1854a5abbd7abc7388162939825025452955fe1e0088293`

Automatic promotion remains disabled.

## Builder hardening found during Production replay

Two freeze-preparation fixes were applied:

1. Sector `snapshot_time` now compares timezone-aware datetime instants rather than lexicographic mixed-offset ISO strings.
2. Relative-strength subtraction now uses Decimal semantics before converting the final descriptive value to float, avoiding binary artifacts such as `-1.7599999999999998`.

Examples after the fix:
- KOSPI 013 relative strength: -1.76 percentage points
- KOSPI 021: +1.90
- KOSDAQ 124: -0.11
- KOSDAQ 111: +0.93

## Promotion boundary

Explicit review result:

```text
ka20001 representative non-aggregate sector path -> DIRECT_RUNTIME
ka10051 representative provider sector-row path -> DIRECT_RUNTIME
Sector Snapshot capability -> AVAILABLE
representative six Sector Snapshots -> COMPLETE + READY
relative strength -> RESEARCH only
unknown/new provider sector codes -> still must pass normalizer/DQ constraints
Execution/Orders -> DISABLED / NOT AUTHORIZED
automatic promotion -> disabled
```

This completes the required Phase 7 component runtime gate for Sector Snapshot.
