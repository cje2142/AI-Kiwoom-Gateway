# N2-E ka90005 Official Example Timestamp Review — 2026-11-17

Status: PARTIAL — official example confirms row field cntr_tm ("체결시간"); absolute timestamp semantics remain unproven

## Official source located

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

The documented example uses the supplied date request parameter and returns cntr_tm per row. It does not document:
- an explicit timestamp timezone for cntr_tm;
- whether cntr_tm is exchange event time, aggregation bucket start, or response-generation time;
- a date embedded in cntr_tm;
- a full RFC3339/epoch timestamp in response headers or body.

Consequently, cntr_tm is a time-of-day field in the official example, but the available file alone does not prove an exact absolute Provider timestamp contract for N2-E.

## Relevance to existing captured samples

Previously inspected Raw payloads for sequences 201 and 204 contain cntr_tm values such as 110900. These are consistent with HHMMSS time-of-day formatting. Do not silently assume this plus request.date is equivalent to an exact response timestamp or use it as a wall-clock freshness timestamp without authoritative semantics.

## N2-E decision

- REST RawCaptureBuilder currently stores source_time_raw=None, source_time=None, source_time_quality=MISSING.
- Current Writer/Consumer contract requires Provider Source-Time quality EXACT, with the freshness limit unchanged.
- Do not synthesize a source date from request context and promote it to EXACT without formal semantics.
- Do not relax the exact-only gate or use received_at/capture_completed_at as substitutes.

## Minimum remaining evidence

Request written confirmation from Kiwoom or obtain an official API field specification explicitly stating:
1. cntr_tm's timezone and date association;
2. whether it denotes the provider event/transaction time or interval bucket;
3. whether it can serve as the exact source event time for this response.

If it is only an interval label, keep it as a distinct row-level interval_time field rather than N2-E Source-Time.

## Safety

Read-only source inspection only. No credentials, OAuth, Production request, Writer run, DB write, runtime change, Gateway restart, Actions, Main update, PR merge, or cleanup. PR #99 remains Draft/Open/Unmerged.
