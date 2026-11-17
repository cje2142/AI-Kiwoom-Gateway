# N2-E kiwoom_api_spec.json Recheck — 2026-11-17

Status: PARTIAL — official JSON asset verified and readable, but exact ka90005 JSON sub-object not isolated in this connector session; official API example independently inspected

## Official asset identity

Repository: https://github.com/Kiwoom-Securities/Kiwoom-REST-API
File: `kiwoom/_data/kiwoom_api_spec.json`
Blob SHA: `15ee3a916d266a0e4c0a4f77e286e4ec9017ca84`
Declared file size from official Git tree: 3,850,830 bytes.

The GitHub Blob API was successfully called and returned the JSON base64 envelope. The decoded document begins with a root `apis` object and per-API objects containing `meta`, `request`, and `response` blocks. Tool output truncation prevented reliable isolation of the ka90005 object from the full response. GitHub code search on this large JSON did not index or return the exact API object. Therefore, this checkpoint does not claim that the ka90005 JSON sub-object was successfully parsed.

## Official per-API source independently retrieved

File:
https://github.com/Kiwoom-Securities/Kiwoom-REST-API/blob/main/examples/%EA%B5%AD%EB%82%B4%EC%A3%BC%EC%8B%9D/%EC%8B%9C%EC%84%B8/get_domestic_program_trade_intraday_trend.py

Fetched complete source from official GitHub (blob SHA `cbae9d7ade85b03e757592b0c0e4c2443f1556c6` as returned by GitHub fetch):
- api_id = ka90005
- api_name = 프로그램매매추이요청 시간대별
- API_URL = /api/dostk/mrkcond
- response table key = prm_trde_trnsn
- row field `cntr_tm` mapped to Korean label `체결시간`
- request parameters: date (YYYYMMDD), amt_qty_tp, mrkt_tp, min_tic_tp, stex_tp.
- The example retrieves records from `response.body` and handles continuation via response.continuation.cont_yn and next_key.
- The example does not parse or normalize `cntr_tm` and does not document timezone/date association or exact interval semantics.

A second official example, `get_domestic_program_trade_daily_trend.py` (ka90010), uses the same row field `cntr_tm` labelled `체결시간`; this is related public-source corroboration but is not the same API and does not define ka90005 timestamp semantics.

## N2-E conclusion

The public official material confirms that ka90005 returns row-level `cntr_tm` labelled "체결시간" and takes a separate requested `date`. The inspected example does not establish whether the row time is full point-event time, time bucket/interval label, or how timezone/date association is defined.

Do not promote `request.date + cntr_tm` to `EXACT` based only on this example. Raw REST response has multiple rows and potentially multiple row times; a single capture-level `source_time` needs a separately defined response-level semantics.

## Exact remaining technical action

To fully recheck the JSON, retrieve/decode the 3.85MB Blob locally (or with a bounded GitHub API method) and extract only:
`apis[* where meta["API ID"] == "ka90005"].response.header`
and
`apis[* where meta["API ID"] == "ka90005"].response.body`.
Do not dump the entire JSON to the conversation. Once isolated, inspect element names, Korean labels, and descriptions for time/date semantics.

No Production Writer rerun, OAuth, credential read, DB write, Gateway restart, Actions, or Main update is required.

## Safety
Candidate branch only. PR #99 remains Draft/Open/Unmerged. Main remains unchanged. No external contact or support inquiry was made.
