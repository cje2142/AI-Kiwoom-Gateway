# Sector Snapshot Batch 1 v0.1

Date: 2026-09-24
Status: PASS / SECTOR INDEX+FLOW+MARKET-RELATIVE SNAPSHOT REGRESSION VERIFIED

## Source composition

- ka20001 non-aggregate industry code -> SECTOR_INDEX
- ka10051 non-aggregate row -> SECTOR_INVESTOR_FLOW
- current Market Snapshot -> market reference for relative strength

No sector rows are summed to reconstruct market totals.

## Sector Snapshot

Contains:
- sector index / change / change percent
- sector breadth
- foreign / institution / individual net flow
- sector name from ka10051
- relative strength vs parent market

Relative strength:
sector change percent - parent market change percent.

This is descriptive RESEARCH data, not a trading signal or sector ranking.

## Refresh semantics

When the parent KOSPI/KOSDAQ Market Snapshot changes, existing Sector Snapshots
are rebuilt so relative strength does not remain stale.

## Runtime boundary

ka20001/ka10051 remain SPEC_VERIFIED/PARTIAL until current-market-time direct
runtime validation. Sector Snapshot is therefore AVAILABLE_DEGRADED.


## Validation result

2026-09-24:

- Sector Collector / Normalizer / DQ / Runtime / API focused tests: 7 PASS
- full Python repository regression: 154 PASS
- Sector Snapshot capability: AVAILABLE_DEGRADED
- relative-strength feature usage_class: RESEARCH
- parent Market Snapshot refresh triggers Sector relative-strength rebuild
- DIRECT_RUNTIME promotion: NOT performed
- one external Starlette TestClient deprecation warning observed; no Gateway test failure
