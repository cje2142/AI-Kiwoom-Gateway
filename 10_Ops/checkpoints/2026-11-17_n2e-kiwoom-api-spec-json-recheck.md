# N2-E kiwoom_api_spec.json Recheck — 2026-11-17

Status: COMPLETE EXTRACTION — ka90005 response schema directly parsed; Source-Time remains insufficient for N2-E EXACT

## Official asset identity

Repository: https://github.com/Kiwoom-Securities/Kiwoom-REST-API
File: `kiwoom/_data/kiwoom_api_spec.json`
Blob SHA: `15ee3a916d266a0e4c0a4f77e286e4ec9017ca84`
Declared size from Git tree: 3,850,830 bytes.
Blob response decoded length returned by GitHub tool: 3,447,628 characters.
Parsed root: `apis`; API objects contain `meta`, `request`, and `response`.

The full JSON was parsed inside the tool execution and the API object was selected by `meta["API ID"] == "ka90005"`. This supersedes the earlier partial extraction status in this checkpoint.

## Exact ka90005 schema

API metadata:
- API ID: `ka90005`
- API name: `프로그램매매추이요청 시간대별`
- Method: POST
- URL: `/api/dostk/mrkcond`
- Official overview: `프로그램매매 추이정보를 시간대별로 조회한다.`

Required request body:
| Field | Korean label | Format / description |
|---|---|---|
| date | 날짜 | String, length 8, `YYYYMMDD` |
| amt_qty_tp | 금액수량구분 | `1:금액(백만원), 2:수량(천주)` |
| mrkt_tp | 시장구분 | market/exchange-specific code |
| min_tic_tp | 분틱구분 | `0:틱, 1:분` |
| stex_tp | 거래소구분 | `1:KRX, 2:NXT, 3:통합` |

Response header has only:
- `api-id`
- `cont-yn`
- `next-key`

No server response timestamp field is defined in the response header.

Response body:
- Root list: `prm_trde_trnsn` (프로그램매매추이)
- Row field `cntr_tm`: Korean label `체결시간`, String, optional, length 20, description exactly `HHmmss`.
- Other row fields are program buy/sell/net-buy values, quantities, KOSPI200 and basis; none is a response timestamp.

Official response example contains multiple rows with `cntr_tm` values `170500` and `170400`, confirming row-level times in HHmmss format rather than one response-level timestamp.

## Comparison with ka90010 — not a substitute

The same official JSON declares:
- `ka90010` = `프로그램매매추이요청 일자별`.
- Its row `cntr_tm` description is `YYYYMMDDHHmmss`.
- Its example values include `20241125000000` and `20241122000000` (daily date records at 00:00:00).

This is a daily-series API, not the time-of-day intraday series represented by ka90005. Its midnight daily markers are not current response-generation timestamps and cannot be substituted for ka90005 freshness.

## Timestamp decision

The ka90005 official JSON confirms:
1. Request date is supplied separately as `YYYYMMDD`.
2. Each response row has a `cntr_tm` time string `HHmmss`.
3. The response header has no generated-at timestamp.
4. The response body has multiple time-stamped rows, not one response-level time.

The official JSON does not specify a timezone for `cntr_tm`, nor does it define an explicit row timestamp normalization contract beyond `HHmmss`. The response's time series has row-level times; it does not provide one unambiguous capture-level Source-Time for the whole Raw payload.

Do not:
- relabel `date + cntr_tm` as N2-E `EXACT` without an approved semantic contract;
- select an arbitrary row as the Raw capture's single Source-Time;
- use ka90010 daily 00:00 markers as a substitute;
- use `received_at` or `capture_completed_at` as Provider Source-Time;
- relax the exact-only 300-second gate.

## N2-E disposition

ka90005 is now fully schema-reviewed from the official JSON. The existing fail-closed implementation remains correct: `source_time_raw=None`, `source_time=None`, `source_time_quality=MISSING` at the REST Raw-capture envelope level.

No code change is justified. Any future row-level time use must be a separately defined row timestamp/interval field and must not be conflated with response-level exact Source-Time.

## Safety
Read-only official source inspection and GitHub documentation update only. No Production Writer rerun, OAuth, credential read, DB write, Gateway restart, Actions, Main update, merge, or cleanup. PR #99 remains Draft/Open/Unmerged.
