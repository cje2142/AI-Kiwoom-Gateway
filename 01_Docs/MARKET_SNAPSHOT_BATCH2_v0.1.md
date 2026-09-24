# Market Snapshot Batch 2 v0.1

Date: 2026-09-24
Status: IMPLEMENTED / REGRESSION PENDING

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

Demo validation confirmed response shape for both KOSPI and KOSDAQ.

### ka10051 — MARKET_INVESTOR_FLOW + SECTOR_INVESTOR_FLOW

Request:
- market KOSPI/KOSDAQ
- amount or quantity
- KRX/NXT/ALL exchange scope

The returned first aggregate row is:
- 001 / 종합(KOSPI)
- 101 / 종합(KOSDAQ)

Therefore market totals are taken directly from the aggregate row. Sector rows are
never summed to reconstruct market totals.

CLI spec verifies:
- amount mode = 억원 -> canonical KRW x100,000,000
- quantity mode = 1000주 -> canonical SHARE x1000

## Composite Market Snapshot

Market Snapshot now combines latest:
- PROGRAM_FLOW (ka90005)
- MARKET_INDEX_BREADTH (ka20001)
- MARKET_INVESTOR_FLOW (ka10051)

All three still default to PARTIAL/DEGRADED until direct current runtime
freshness/semantics validation is passed. No auto-promotion occurs.
