# N2-E Official REST Spec Source-Time Assessment — 2026-11-17

Status: PARTIAL BLOCKER — official public material reviewed; no complete EXACT timestamp contract established across all N2-E REST endpoints

## Scope
Read-only inspection of Kiwoom official API guide and Kiwoom-Securities official public GitHub materials, plus candidate source. No user/customer inquiry, credentials, OAuth, production requests, database writes, process lifecycle operations, runtime configuration changes, or GitHub Actions.

## Official source findings

### Official API guide — API ID catalogue
URL: https://openapi.kiwoom.com/m/guide/apiguide
- The official guide catalogue lists ka90005 as "프로그램매매추이요청 시간대별".
- The guide catalogue separately lists ka90006, ka90007, ka90008, ka90010, and ka90013 as other program-trading APIs.
- Catalogue labels establish endpoint identity only; they do not define timestamp-field semantics.

### ka10051 — official Kiwoom individual guide
URL: https://openapi.kiwoom.com/m/guide/apiguide/04/ka10051
- The response header enumerates cont-yn, next-key, api-id.
- The response body enumerates inds_netprps and its industry/price/volume/investor net-buy fields.
- No response-generation timestamp field appears in the documented header or body.

### ka20001 — official Kiwoom distribution example
URL: https://github.com/Kiwoom-Securities/Kiwoom-REST-API/blob/main/examples/%EA%B5%AD%EB%82%B4%EC%A3%BC%EC%8B%9D/%EC%97%85%EC%A2%85/get_domestic_sector_price.py
- Example identifies the response list as inds_cur_prc_tm.
- Row field tm_n is labelled as a time index (시간n).
- The example does not establish that tm_n is a full event timestamp, response-generation timestamp, or value with date/timezone semantics.
- Do not map tm_n to EXACT Provider Source-Time.

### ka90005 — official Kiwoom public GitHub example
URL: https://github.com/Kiwoom-Securities/Kiwoom-REST-API/blob/main/examples/%EA%B5%AD%EB%82%B4%EC%A3%BC%EC%8B%9D/%EC%8B%9C%EC%84%B8/get_domestic_program_trade_intraday_trend.py
- File metadata identifies api_id ka90005 and api_name "프로그램매매추이요청 시간대별".
- Response root is prm_trde_trnsn.
- Each row contains cntr_tm, labelled "체결시간".
- Request includes date (YYYYMMDD), amt_qty_tp, mrkt_tp, min_tic_tp, and stex_tp.
- The example does not define cntr_tm timezone, explicit date association at event level, or whether cntr_tm is a point execution time vs interval/bucket label vs response-generation time.
- It therefore does not establish a complete N2-E EXACT timestamp contract by itself.

## Candidate implementation facts
- BaseRestCollector passes the HTTP response to RawCaptureBuilder.
- RawCaptureBuilder preserves the full response body but writes source_time_raw=None, source_time=None, source_time_quality=MISSING.
- received_at and capture_completed_at remain transport timestamps and must not be substituted.
- Existing Shadow freshness gate remains exact-only, maximum 300 seconds.

## Decision
No source-time code change is justified. N2-E remains BLOCKED because the endpoints in scope do not collectively establish an authoritative exact Provider timestamp:
- ka10051: no timestamp field appears in the accessible official response schema.
- ka20001: tm_n is a time index; absolute timestamp semantics are not established.
- ka90005: cntr_tm is labelled execution time and date is a request parameter, but the official example does not document timezone/date association or point-event vs interval semantics.

A row-level time bucket or time-of-day without documented date/timezone and event semantics is not promoted to EXACT. Also, the raw HTTP response contains multiple rows; a row timestamp cannot automatically be treated as a single response-level Source-Time without a defined aggregation rule.

## Next minimum action — public-source-only rule
Continue checking only Kiwoom official API guide pages, the official Kiwoom-Securities GitHub repository (including its published examples/spec assets), and versioned public official materials. If those sources do not define the missing semantics, keep N2-E fail-closed and record the public-documentation limitation. Do not contact Kiwoom by phone, email, support ticket, or inquiry board.

Do not issue another Production Writer request for timestamp discovery.

## Safety
Main untouched. Candidate branch only. PR #99 stays Draft/Open/Unmerged. No runtime, DB, credential, OAuth, production API, Actions, restart, or cleanup operation.
