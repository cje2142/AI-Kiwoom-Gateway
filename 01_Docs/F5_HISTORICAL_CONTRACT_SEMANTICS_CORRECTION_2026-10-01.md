# F5 Historical Contract Semantics Correction — 2026-10-01

Status: CONTRACT SEMANTICS IDENTIFIED / CURRENT OPENAPI+ INSUFFICIENT FOR HISTORICAL NEAR-MONTH RECONSTRUCTION

## Findings

Current front future discovered on 2026-10-01:
- A016C000
- evidence from public contract metadata: 2026-12 KOSPI200 futures contract

Previous opt50015 probe of A016C000 returned 63/63 dates for 2026-07-01 through 2026-10-01.
That coverage is the historical series of the December 2026 contract itself.
It is NOT evidence that historical near-month/front-contract coverage is 63/63.

Observed December-contract OI around September expiry:
- 2026-09-04: 12,637
- 2026-09-07: 37,352
- 2026-09-08: 74,318
- 2026-09-09: 109,926
- 2026-09-10: 127,733
This is consistent with position migration into the December contract around September expiry.

## Expired contract test

Explicit historical request:
- contract: A0169000
- maturity: 2026-09
- as-of input: 20260910

Runtime result:
- opt50015: ret=0, rows=0
- opt50007: ret=0, rows=0
- opt50016: ret=0, rows=0

Therefore current OpenAPI+ does not provide usable history for this expired contract through these TRs after expiry.

## Corrected interpretation

Do not use current front-code history as a historical continuous/front series.

Historical F5 near-month reconstruction requires contract-aware data:
1. determine the actual near-month contract for each historical date
2. retrieve that specific contract's historical record
3. apply an explicit rollover rule
4. preserve raw contract code and maturity in every normalized row

Because expired-contract retrieval is unavailable from current OpenAPI+, OpenAPI+ alone is insufficient for a retrospective near-month series.

## Safe state

- F5 OpenAPI+ current-contract raw coverage: VERIFIED
- F5 historical near-month coverage: BLOCKED
- F5 decision eligibility: NO
- no forward fill
- no substitution of December-contract history for September near-month history
- execution/orders disabled

## Next source path

Use a source that preserves expired contracts by historical date, preferably official KRX derivatives daily data, or a previously archived contract-level dataset.
