# Sector Snapshot Batch 1 v0.1

Date: 2026-09-28
Status: PASS / PRODUCTION DIRECT_RUNTIME PROMOTED AFTER EXPLICIT REVIEW

## Source composition

- ka20001 non-aggregate industry code -> SECTOR_INDEX
- ka10051 non-aggregate provider row -> SECTOR_INVESTOR_FLOW
- current Market Snapshot -> market reference for relative strength

No sector rows are summed to reconstruct market totals.

## Production validation scope

Representative same-schema sector paths:

- KOSPI: 008 화학 / 013 전기·전자 / 021 금융
- KOSDAQ: 119 화학 / 124 전기·전자 / 111 금융

This is representative path validation, not a claim that every future provider sector code was individually sampled.

All six sector index paths and matching investor rows passed DIRECT_RUNTIME replay.

## Sector Snapshot

Contains:
- sector index / change / change percent
- sector breadth
- foreign / institution / individual net flow
- sector name from ka10051
- relative strength vs parent market

Relative strength:

`sector change percent - parent market change percent`

It remains descriptive `RESEARCH` data, not a trading signal or sector ranking.

## Production semantics

ka20001 representative sector samples verified:
- native cur_prc sign is a direction prefix
- canonical sector index is abs(cur_prc)
- change-percent reconstruction error <= about 0.004 percentage point
- rising + unchanged + falling = formed-stock count for 6/6 samples

ka10051 representative sector rows verified:
- one unique provider row per tested sector code
- provider sector name preserved
- amount mode uses official 100-million-KRW native unit
- canonical sector flow = native x 100,000,000 KRW

## Runtime / Consumer result

For all six representative sector paths:

```text
SECTOR_INDEX = VERIFIED / ACCEPT
SECTOR_INVESTOR_FLOW = VERIFIED / ACCEPT
market_reference = AVAILABLE
snapshot completeness = COMPLETE
bundle readiness = READY
read_only = true
execution_enabled = false
relative strength usage_class = RESEARCH
```

Combined semantic hash:

`06132646272779f0a1854a5abbd7abc7388162939825025452955fe1e0088293`

Sector Snapshot capability is now `AVAILABLE` after explicit Production review.

## Builder hardening

Production replay prompted two freeze-preparation fixes:

- snapshot_time compares timezone-aware instants rather than ISO text
- relative-strength subtraction uses Decimal semantics before final float conversion

## Refresh semantics

When the parent KOSPI/KOSDAQ Market Snapshot changes, existing Sector Snapshots are rebuilt so relative strength does not remain stale.

## Validation result

2026-09-24 offline baseline:
- focused Sector Collector / Normalizer / DQ / Runtime / API tests: PASS
- full regression at that checkpoint: 154 PASS
- capability: AVAILABLE_DEGRADED
- DIRECT_RUNTIME: not performed

2026-09-28 Production:
- 12 read-only captures persisted with return_code=0
- six representative ka20001 sector paths validated
- six matching ka10051 sector rows validated
- all 12 sector source events in replay: VERIFIED / ACCEPT
- six Sector Snapshots: COMPLETE / READY
- relative-strength feature remains RESEARCH
- automatic promotion: disabled
- Execution/Orders: DISABLED / NOT AUTHORIZED

Evidence:
- `09_Validation/SECTOR_SNAPSHOT_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`
- `09_Validation/tools/capture_sector_snapshot_production_readonly.py`
- `09_Validation/tools/replay_sector_snapshot_production.py`
