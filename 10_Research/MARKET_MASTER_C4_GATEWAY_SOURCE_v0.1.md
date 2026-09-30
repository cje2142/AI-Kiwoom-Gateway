# Market Master C4 Gateway Source Validation v0.1

Date: 2026-09-30
Status: DEMO STRUCTURAL PASS / PRODUCTION DIRECT_RUNTIME PENDING

## Goal

Validate whether AI-Kiwoom-Gateway can supply all source indices required by Market Master 3.2 SAI-C4 Market Leadership / Rotation.

Official C4 requires:
- comparator: KOSPI
- large-cap candidates: KOSPI100, KOSPI200, KTOP30, KRX100
- growth candidates: KOSDAQ, KOSDAQ150

VERIFIED completeness requires valid KOSPI + at least 3/4 large-cap candidates + both growth candidates.
PARTIAL requires valid KOSPI + at least 2/4 large-cap candidates + at least one growth candidate.

## Kiwoom code discovery

ka10101 sector-code list directly exposed:
- KOSPI100 = marketCode 4 / code 401
- KOSPI200 = marketCode 2 / code 201
- KRX100 = marketCode 7 / code 701
- KTOP 30 = marketCode 7 / code 730
- KOSDAQ150 = marketCode 1 / code 150

Existing aggregate indices:
- KOSPI = code 001
- KOSDAQ = code 101

## Common source path

ka20006 sector-daily accepts the index code without a separate market selector.

Demo-profile bounded read-only requests on 2026-09-30 returned 600 daily rows for every required C4 source:

| Code | Index | Rows | Latest close | Previous close | Daily return |
|---|---|---:|---:|---:|---:|
| 001 | KOSPI | 600 | 6838.04 | 6870.81 | -0.4769% |
| 401 | KOSPI100 | 600 | 8429.47 | 8474.15 | -0.5273% |
| 201 | KOSPI200 | 600 | 1081.82 | 1088.15 | -0.5817% |
| 730 | KTOP30 | 600 | 18695.52 | 18858.64 | -0.8650% |
| 701 | KRX100 | 600 | 17062.15 | 17146.85 | -0.4940% |
| 101 | KOSDAQ | 600 | 855.91 | 849.80 | +0.7190% |
| 150 | KOSDAQ150 | 600 | 1457.62 | 1441.71 | +1.1036% |

All six official candidate indices plus the KOSPI comparator are therefore source-addressable through one normalized daily-index path.

## Formula feasibility check

Using the official Market Master C4 formula on the demo sample:
- LC_RAW approximately -0.1400 percentage point relative to KOSPI
- N_LC approximately -0.2801
- GR_RAW approximately +1.3882 percentage points relative to KOSPI
- N_GR approximately +0.9255
- illustrative C4 approximately +0.4433

This calculation is only a source-feasibility sanity check. Gateway must not own or publish the SAI-C4 strategy score.

## Completeness result

- large-cap source count: 4/4
- growth source count: 2/2
- official VERIFIED coverage condition: SATISFIED structurally
- official PARTIAL coverage condition: SATISFIED

Therefore C4 does not require an external data source if the same paths pass Production DIRECT_RUNTIME validation.

## Next gate

One bounded Production read-only validation session should confirm:
1. codes 001/401/201/730/701/101/150 return current Production data,
2. x100 price conversion is valid for each index family,
3. latest/previous session dates align correctly,
4. no code alias or delayed/stale series issue exists,
5. calculated returns match HTS/KRX within expected display rounding.

After that evidence, C4 source coverage can be promoted from DEMO STRUCTURAL PASS to PRODUCTION VERIFIED.

## Architecture boundary

Gateway owns index-source normalization, timestamp/data quality and consumer delivery.
Market Master owns LC/GR aggregation, normalization thresholds and the final C4 score.
