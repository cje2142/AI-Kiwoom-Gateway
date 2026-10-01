# F5 Historical Futures TR Discovery — 2026-10-01

Status: DISCOVERY COMPLETE / IMPLEMENTATION NOT STARTED

## Architectural boundary

AI Trading Market Master must not call Kiwoom OpenAPI+ OCX directly.

Any historical futures backfill needed for F5 must remain isolated behind AI-Kiwoom-Gateway.

This note is discovery/backlog only. It does not change the frozen v0.1 contract.

## Local broker TR definitions discovered

Source:
- local Kiwoom OpenAPI+ installation
- C:\OpenAPI\data\opt500*.enc
- definitions inspected read-only

### opt50007 — 선물시세추이요청

Input:
- 종목코드 / FID 9001
- 시간단위 / FID 9007
- 시간검색 / FID 9002

Repeated output (100 rows):
- 체결시간 / 20
- 시가 / 16
- 고가 / 17
- 저가 / 18
- 현재가 / 10
- 체결량 / 15
- 누적거래량 / 13
- 미결제약정 / 195
- 미결제증감 / 196
- 시장베이시스 / 183
- 코스피200 / 197
- 종목명 / 302

This TR contains nearly the full current F5 feature set in one response.

### opt50015 — 선물미결제약정일차트요청

Input:
- 종목코드 / 9001
- 시간단위 / 9007

Repeated output (100 rows):
- 현재가 / 10
- 체결시간 / 22
- 미결제약정 / 195
- 미결제증감 / 196

Useful for daily OI backfill.

### opt50016 — 베이시스추이차트요청

Input:
- 종목코드 / 9001
- 시간단위 / 9007

Repeated output (800 rows):
- 체결시간 / 20
- 현재가 / 10
- 코스피200 / 197
- 시장베이시스 / 183
- 이론가 / 182
- 괴리율 / 186
- 거래량 / 15
- 시가 / 16

Useful for basis/KOSPI200 historical context.

## Proposed Post-Freeze read-only implementation

Phase A — probe only:
1. add an isolated OpenAPI+ TR probe for opt50007/15/16
2. manual login only
3. read-only only
4. no account/order methods
5. capture raw broker strings and page/continuation metadata
6. verify time-unit semantics and historical depth
7. verify contract rollover behavior

Phase B — normalized historical contract only after probe PASS:
- symbol
- event_time / trading_date
- futures_price
- kospi200_spot
- market_basis
- open_interest
- open_interest_change
- volume
- source_verification
- raw TR provenance

## Required validation gates

Do not promote until all pass:
- actual historical depth verified
- time-unit semantics verified
- continuation/pagination verified
- rollover/front-contract semantics documented
- signed-price semantics verified
- no future leakage
- no account/order exposure
- deterministic replay conversion test

## Current Trading Market Master impact

Current 3-month F5 coverage remains:
- SPARSE_VERIFIED_PRODUCTION
- one verified historical artifact

No forward-fill or synthetic reconstruction is permitted.

## Safety

- v0.1 Gateway contract remains frozen
- execution disabled
- orders not authorized
- implementation is NOT_STARTED
