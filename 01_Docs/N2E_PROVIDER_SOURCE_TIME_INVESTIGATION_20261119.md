# N2-E Provider Source-Time Investigation

Date: 2026-11-19
Scope: Read-only code-path investigation. No API calls, login, gateway process changes, database writes, or trading actions were performed.

## Confirmed findings

### Collector request builders
Inspected:
- `collectors/rest/ka90005.py`
- `collectors/rest/ka20001.py`
- `collectors/rest/ka10051.py`

These files build request bodies and assign `created_at=datetime.now(timezone.utc)`. This is Collector request creation time, not authoritative Provider Source-Time. No provider timestamp mapping was identified in these request-builder files.

### REST collection flow
Inspected `collectors/rest/base.py`:
1. `BaseRestCollector.collect()` resolves the endpoint and obtains a token.
2. It builds the HTTP request and calls `self._transport.request(transport_request)`.
3. The returned response is passed to `RawCaptureBuilder.build_rest_capture(..., response=response)`.
4. The resulting capture is submitted to `StorageWriter.submit(capture)`.

### Raw capture behavior
Inspected `capture/raw_builder.py`:
- Response bytes are preserved via `payload = bytes(response.body_bytes)` and `payload_raw=payload`.
- Payload SHA-256 and byte size are recorded.
- Capture fidelity is marked `WIRE_EXACT`.
- `received_at` and `capture_completed_at` come from the transport response.
- Source-time fields are currently hardcoded:
  - `source_time_raw=None`
  - `source_time=None`
  - `source_time_quality="MISSING"`

### Normalizer behavior
Inspected `normalizer/ka20001.py`:
- Provider JSON payload is loaded from `payload_raw`.
- Output fields are currently `source_time=None` and `source_time_quality="MISSING"`.
- `received_at` is copied separately.
- Normalizer note states: "No response source timestamp exists in the summary; runtime freshness uses received_at."

## Read-only raw DB inspection (2026-11-19)

Database:
`runtime_data/market_capture/market_raw.sqlite3`

Read-only SQLite inspection confirmed the `raw_capture` table includes:
- `source_endpoint`
- `source_time_raw`, `source_time`, `source_time_quality`
- `received_at`, `capture_completed_at`
- `payload_raw` (BLOB)
- `payload_sha256`, `payload_size_bytes`
- `request_context_json`, `metadata_json`, `validation_json`

Observed endpoint record counts: `ka90005=6`, `ka20001=6`, `ka10051=6`. The inspection displayed up to five recent payload records per endpoint. All inspected rows had `source_time_raw=None`, `source_time=None`, and `source_time_quality=MISSING`.

Actual payload field observations:
- **ka90005:** JSON root keys include `prm_trde_trnsn`, `return_code`, `return_msg`. Within `prm_trde_trnsn[]`, `cntr_tm` was observed repeatedly (examples: `110900`, `110700`, `110500`). This is a time-field candidate, not yet formally confirmed as Provider Source-Time.
- **ka20001:** JSON root includes `inds_cur_prc_tm`. Its array items include `tm_n` (examples: `111000`, `105300`, `112920`). Also present were `52wk_hgst_pric_dt` and `52wk_lwst_pric_dt`, which appear to be date fields for 52-week high/low context and are not accepted as Source-Time. `tm_n` remains a candidate pending authoritative field semantics.
- **ka10051:** JSON root keys in the inspected records included `inds_netprps`, `return_code`, and `return_msg`. The inspected payloads did not expose timestamp-named fields in this scan. This is not proof that no provider time exists anywhere in the payload/schema.

The pasted inspection output contains payload sizes and candidate field values, but not the full response payloads or official field definitions.

## Current conclusion
The REST raw-capture builder does not extract Provider Source-Time. The exact response body is preserved, so raw payload inspection confirms that at least two endpoints contain time-shaped fields. However, **Provider Source-Time is not yet validated or accepted** because official field definitions/semantics, date basis, and timezone interpretation remain unverified. Do not convert these candidates into a normalized timestamp by inventing a date or timezone.

`ka90005.prm_trde_trnsn[].cntr_tm` and `ka20001.inds_cur_prc_tm[].tm_n` are evidence-backed candidates for further validation. `ka10051` remains unconfirmed.

## Next minimal investigation
Verify the exact candidate field semantics against authoritative Kiwoom API documentation/schema (without making API calls), including whether the field is a time-only value and what date/time basis applies. Then determine whether the existing capture model can safely represent time-only data without synthesizing date/time. Keep endpoint-specific findings separate. No runtime changes until semantics are confirmed.

## Guardrails
- Read-only investigation only.
- No synthetic date/time or timezone composition.
- No fallback from Provider Source-Time to Collector/transport timestamps.
- No main-branch edits, PR merges, or execution/trading enablement.
- Existing raw DB was queried in read-only mode; no DB writes performed.

## Official documentation cross-check (2026-11-19)

Read-only web review of Kiwoom's official REST API guide and Kiwoom-Securities official GitHub examples:
- Official guide lists `ka90005` as `프로그램매매차익잔고추이요청`. The listing does not establish the detailed response-field semantics for `cntr_tm`; that field remains unverified from official detail documentation.
- Official example for `ka20001` (`업종현재가요청`) maps response table `inds_cur_prc_tm` and columns including `tm_n: 시간n`, `cur_prc_n`, `pred_pre_sig_n`, `pred_pre_n`, `flu_rt_n`, and `trde_qty_n`. This supports that `tm_n` is a time field within time-series rows, not proof of whole-response generation time.
- The meaning of a provider response generation timestamp, the date basis, and timezone semantics were not established.
- No API requests were made; this was documentation/code-example review only.

## Updated decision
- `ka20001.inds_cur_prc_tm[].tm_n`: officially labeled `시간n`; accepted only as a time-series row time, **not** as response-level Provider Source-Time.
- `ka90005.prm_trde_trnsn[].cntr_tm`: observed in captured payloads but official field semantics still unverified.
- Source-Time normalization remains **NOT ACCEPTED**. No date/timezone synthesis and no received_at fallback.



## Official example cross-check: ka90005 field label (2026-11-19)

Fetched the Kiwoom-Securities official REST API example `get_domestic_program_trade_intraday_trend.py` for API `ka90005` from the official repository.

- API ID/name: `ka90005` / `프로그램매매추이요청 시간대별`
- Response table key: `prm_trde_trnsn` (display label: 프로그램매매추이)
- Official example maps `cntr_tm` to Korean display label `체결시간`.
- Other mapped fields include arbitrage/non-arbitrage buy/sell/net-buy values and aggregate totals.

Interpretation boundary: the official example supports `cntr_tm` as a trade/row time label. It does **not** establish that it is a response-generation timestamp, nor establish date composition or timezone semantics. Therefore it remains **not accepted as Provider Source-Time**.

Source: https://github.com/Kiwoom-Securities/Kiwoom-REST-API/blob/main/examples/%EA%B5%AD%EB%82%B4%EC%A3%BC%EC%8B%9D/%EC%8B%9C%EC%84%B8/get_domestic_program_trade_intraday_trend.py

No API call or runtime/database change was made.


## Cross-endpoint semantic corroboration (2026-11-19)

A second official Kiwoom-Securities example, `get_domestic_program_trade_daily_trend.py` (API `ka90010`, `프로그램매매추이요청 일자별), also maps `cntr_tm` to `체결시간` in the `prm_trde_trnsn` table. This corroborates the Korean label as trade-time/row-time terminology across the related program-trade endpoint examples; it still does not document a response-generation timestamp.

The official packaged JSON specification file is visible in GitHub but is 3.67 MB and the web UI reports it cannot display the file. A targeted official-repository search did not return a field-level response schema for `ka90005`. Detailed type, date basis, and timezone remain unresolved. No schema claims are made from this failed retrieval.

Source: https://github.com/Kiwoom-Securities/Kiwoom-REST-API/blob/main/examples/%EA%B5%AD%EB%82%B4%EC%A3%BC%EC%8B%9D/%EC%8B%9C%EC%84%B8/get_domestic_program_trade_daily_trend.py
