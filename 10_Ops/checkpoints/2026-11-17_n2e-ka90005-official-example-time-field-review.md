# N2-E ka90005 Official Example Timestamp Review — 2026-11-17

Status: PARTIAL — official example confirms row field cntr_tm ("체결시간"); absolute timestamp semantics remain unproven

## Official sources

Kiwoom official API guide catalogue:
https://openapi.kiwoom.com/m/guide/apiguide

Kiwoom-Securities official public repository:
https://github.com/Kiwoom-Securities/Kiwoom-REST-API

Exact official example:
https://github.com/Kiwoom-Securities/Kiwoom-REST-API/blob/main/examples/%EA%B5%AD%EB%82%B4%EC%A3%BC%EC%8B%9D/%EC%8B%9C%EC%84%B8/get_domestic_program_trade_intraday_trend.py

Retrieved from the official repository's main branch on 2026-11-17. The file metadata identifies:
- api_id: ka90005
- api_name: 프로그램매매추이요청 시간대별
- api_url: /api/dostk/mrkcond
- response root: prm_trde_trnsn
- row field cntr_tm labelled 체결시간
- request body includes date (YYYYMMDD), amt_qty_tp, mrkt_tp, min_tic_tp, stex_tp

The official API guide catalogue independently lists ka90005 as "프로그램매매추이요청 시간대별".

## Timestamp semantics not established by the published example

The example returns cntr_tm for each row and accepts date as request context. It does not document:
- an explicit timezone for cntr_tm;
- the exact date association of each row where the requested date is involved;
- whether cntr_tm is a point execution timestamp, an interval/bucket label, or a timestamp for response generation;
- a full RFC3339/epoch timestamp in response headers or body.

The example's label "체결시간" is positive evidence that the field relates to execution time, but it does not supply the missing timezone and point-event/bucket contract. Do not silently promote date + cntr_tm to N2-E EXACT.

## Relevance to existing captured samples

Previously inspected Raw payloads for sequences 201 and 204 contain cntr_tm values such as 110900, consistent with HHMMSS time-of-day formatting. They do not independently establish full timestamp semantics.

## N2-E decision

- REST RawCaptureBuilder stores source_time_raw=None, source_time=None, source_time_quality=MISSING.
- Current Writer/Consumer contract requires Provider Source-Time quality EXACT, with freshness limit unchanged.
- The API response contains multiple rows with row-specific cntr_tm values; the existing raw record's single source_time field cannot represent all row timestamps without a separately defined response-level aggregation rule.
- Do not synthesize a source date from request context and promote it to EXACT without documented semantics.
- Do not relax the exact-only gate or use received_at/capture_completed_at as substitutes.

## Public-source-only next step

Continue inspection only within official Kiwoom API guide pages, Kiwoom-Securities official GitHub sources and published versioned assets. If no published official source resolves timezone, date association, and point-event vs bucket semantics, preserve the fail-closed blocker and record that public documentation does not specify the required contract.

Do not contact Kiwoom by phone, email, support ticket, or inquiry board. Do not issue another Production Writer request for timestamp discovery.

## Safety

Read-only source inspection only. No credentials, OAuth, Production request, Writer run, DB write, runtime change, Gateway restart, Actions, Main update, PR merge, or cleanup. PR #99 remains Draft/Open/Unmerged.
