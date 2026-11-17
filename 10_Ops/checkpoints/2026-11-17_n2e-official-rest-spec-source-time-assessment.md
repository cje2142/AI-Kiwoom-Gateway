# N2-E Official REST Spec Source-Time Assessment — 2026-11-17

Status: BLOCKED — official schemas directly inspected; no valid capture-level EXACT Provider Source-Time for the three REST endpoints in scope

## Scope
Read-only inspection of Kiwoom official REST API guide and the complete official GitHub `kiwoom_api_spec.json` asset, plus candidate implementation. No external contact/inquiry, credentials, OAuth, production requests, database writes, process lifecycle operations, runtime configuration changes, or GitHub Actions.

## Official JSON asset

- Repository: https://github.com/Kiwoom-Securities/Kiwoom-REST-API
- File: `kiwoom/_data/kiwoom_api_spec.json`
- Blob SHA: `15ee3a916d266a0e4c0a4f77e286e4ec9017ca84`
- The 3.85MB JSON was parsed inside the tool execution; selected objects were extracted by `meta["API ID"]`.

## Endpoint-by-endpoint findings

### ka90005 — 프로그램매매추이요청 시간대별

Official schema:
- Required request `date`: `YYYYMMDD`.
- Request `min_tic_tp`: `0:틱, 1:분`.
- Response root: `prm_trde_trnsn` (LIST).
- Row field `cntr_tm`: label `체결시간`, String, optional, description exactly `HHmmss`.
- Response headers: only `api-id`, `cont-yn`, `next-key`; no response-generation timestamp.
- Official response example contains multiple rows with `cntr_tm` values `170500`, `170400`.

Interpretation boundary:
- The field is row-level time-only (HHmmss), not a full absolute timestamp.
- Date is a separate request parameter; JSON does not specify a timezone or an exact row date-association contract for the timestamp.
- A response contains multiple rows and therefore multiple row times; the API does not expose one response-level Source-Time.

### ka90010 — comparison only, not interchangeable

- API name: `프로그램매매추이요청 일자별`.
- Its row field `cntr_tm` is described as `YYYYMMDDHHmmss`.
- Its examples are daily records at `00:00:00` (e.g. `20241125000000`).
- It is a daily-series endpoint and does not represent the same intraday time series or a fresh response timestamp. Do not substitute it for ka90005 N2-E freshness.

### ka20001 — 업종현재가요청

Official JSON:
- `inds_cur_prc_tm` is a list of hourly/time-series sector data.
- Row `tm_n` is labelled `시간n`, described as `HHmmss`.
- No date/timezone or response-generation timestamp semantics are defined for `tm_n`.
- Other top-level date fields are 52-week high/low dates, not current response timestamps.

Therefore `tm_n` is a time index, not an EXACT capture-level Source-Time.

### ka10051 — 업종별투자자순매수요청

Official JSON response:
- Header: `api-id`, `cont-yn`, `next-key`.
- Body: `inds_netprps` list with industry, price, volume, and investor net-buy values.
- No response/event timestamp field is defined.

## Candidate implementation facts

- `BaseRestCollector` passes each HTTP response to `RawCaptureBuilder`.
- `RawCaptureBuilder` preserves the full wire response but intentionally writes:
  - `source_time_raw=None`
  - `source_time=None`
  - `source_time_quality=MISSING`
- `received_at` and `capture_completed_at` are transport times and are not Provider Source-Time.
- Existing Shadow freshness gate remains EXACT-only, maximum 300 seconds.

## Global timezone scan of the complete official JSON

The entire 337-API `apis` collection was recursively scanned for explicit timezone references:
- `KST`
- `UTC`
- `Asia/Seoul`
- Korean terms for Korea/Seoul time, standard time, and timezone
- `timezone` / `time zone`

Result: zero matches in any API `meta`, `request`, or `response` object.

This confirms that the inspected official JSON asset provides no global timezone convention that can be attached to ka90005 `cntr_tm` by reference. It does not prove a timezone can never be defined elsewhere in Kiwoom material, but this versioned public schema asset does not supply one.

## N2-E decision

No code-level promotion is supported:
- ka90005: multiple row-level HHmmss values, no response-level timestamp.
- ka20001: time-of-day row index, not absolute.
- ka10051: no timestamp field.

Combining request date with a row time or choosing one row from a multi-row response would create a derived capture timestamp, not an official response-level EXACT timestamp. The current fail-closed Raw capture behavior and freshness gate are correct.

N2-E remains BLOCKED. Any row-level timestamps should be preserved/normalized as row-level event or interval fields under a separately defined contract, not misrepresented as the REST Raw response's Source-Time.

## Next minimum action

No additional work on this timestamp field is justified without an approved change to the N2-E capture timestamp contract or new official public Kiwoom schema evidence. Continue with other N2-E gates only if independently possible without treating these REST captures as Source-Time verified.

## Safety
Main unchanged. PR #99 remains Draft/Open/Unmerged. No runtime, DB, credential, OAuth, production API, Actions, restart, merge, retarget, or cleanup operation.
