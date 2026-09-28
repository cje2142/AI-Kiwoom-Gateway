# Market Snapshot Batch 2 v0.1

Date: 2026-09-28
Status: PASS / PRODUCTION DIRECT_RUNTIME PROMOTED AFTER EXPLICIT REVIEW

## Official source mapping

### ka20001 — MARKET_INDEX_BREADTH

Request:
- KOSPI: mrkt_tp=0 / inds_cd=001
- KOSDAQ: mrkt_tp=1 / inds_cd=101

Provides directly:
- KOSPI/KOSDAQ primary index
- change / change percent
- advancers / decliners / unchanged
- upper/lower limit counts
- formed-stock count

Production 2026-09-28 directly verified aggregate-market semantics for 001/101.

Validated rule:
- native cur_prc sign is a direction prefix
- canonical primary index is abs(cur_prc)
- breadth identity rising + stdns + fall = trde_frmatn_stk_num held for both markets

Volume/turnover remain native as-reported context and are not canonicalized in Market Snapshot v0.1.

### ka10051 — MARKET_INVESTOR_FLOW + SECTOR_INVESTOR_FLOW

Request:
- market KOSPI/KOSDAQ
- amount or quantity
- KRX/NXT/ALL exchange scope

Production aggregate rows:
- 001 / 종합(KOSPI)
- 101 / 종합(KOSDAQ)

Market totals are taken directly from the aggregate row. Sector rows are never
summed to reconstruct market totals.

CLI/spec unit contract:
- amount mode = 억원 -> canonical KRW x100,000,000
- quantity mode = 1000주 -> canonical SHARE x1000

The 2026-09-28 promotion scope is market aggregate only. Sector rows remain
separately gated for Sector Snapshot DIRECT_RUNTIME validation.

## ka90005 compatibility extension

The same Production Market Snapshot run observed field-specific double-sign values
for dfrt_trde_netprps and dfrt_trde_netprps_qty across KOSPI/KOSDAQ.

Both fields were validated against buy-minus-sell arithmetic with absolute residual
at most one native step. They were added to the field-specific whitelist; no global
double-minus repair rule exists.

Current Normalizer:
- ka90005-0.2.2
- historical v0.2.1 frozen evidence remains unchanged

## Composite Market Snapshot

Market Snapshot combines latest:
- PROGRAM_FLOW (ka90005)
- MARKET_INDEX_BREADTH (ka20001)
- MARKET_INVESTOR_FLOW (ka10051)

Production replay now produces:
- KOSPI: all three VERIFIED / ACCEPT, COMPLETE, READY
- KOSDAQ: all three VERIFIED / ACCEPT, COMPLETE, READY

Market Snapshot capability is therefore AVAILABLE after explicit Production review.

## Timestamp ordering

Production replay exposed mixed-timezone ISO string ordering in snapshot_time.
The builder now compares timezone-aware datetime instants instead of lexicographic
timestamp strings, then preserves the timestamp string from the actual latest event.

## Validation result

2026-09-24 offline/demo baseline:
- ka20001 KOSPI/KOSDAQ demo shape: PASS
- ka10051 aggregate 001/101 demo shape: PASS
- focused Batch 2 tests: 7 PASS
- full regression at that checkpoint: 147 PASS
- DIRECT_RUNTIME: not performed

2026-09-28 Production:
- six read-only captures persisted: KOSPI/KOSDAQ x ka90005/ka20001/ka10051
- execution_enabled=false throughout
- ka20001 KOSPI index 6914.34 / breadth 580 + 52 + 280 = 912
- ka20001 KOSDAQ index 849.68 / breadth 934 + 83 + 719 = 1736
- ka10051 KOSPI aggregate 001 uniquely present
- ka10051 KOSDAQ aggregate 101 uniquely present
- KOSPI bundle readiness: READY
- KOSDAQ bundle readiness: READY
- combined replay semantic hash:
  50f8dbd58d07e3d4b4d1d713a1855a59fa1a890cbafd3c79c41dbe57c28c07b3
- DIRECT_RUNTIME promotion: explicit review PASS
- automatic promotion: disabled
- Sector Snapshot validation: still pending

Evidence:
- 09_Validation/MARKET_SNAPSHOT_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md
