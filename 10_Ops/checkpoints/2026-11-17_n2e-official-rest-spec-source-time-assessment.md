# N2-E Official REST Spec Source-Time Assessment — 2026-11-17

Status: PARTIAL BLOCKER — ka10051 inspected; ka20001 time index not absolute; ka90005 individual official page not yet obtained

## Scope
Read-only public documentation and candidate-source inspection. No credentials, OAuth, production requests, database writes, process lifecycle operations, runtime configuration changes, or GitHub Actions.

## Official source findings

### ka10051 — official Kiwoom individual guide
URL: https://openapi.kiwoom.com/m/guide/apiguide/04/ka10051
- The official response header enumerates cont-yn, next-key, api-id.
- The response body enumerates inds_netprps and its industry/price/volume/investor net-buy fields.
- No response-generation timestamp field appears in the documented header or body.
- This is evidence from the accessible official guide page, not from inference based solely on a captured payload.

### ka20001 — official Kiwoom distribution example
URL: https://github.com/Kiwoom-Securities/Kiwoom-REST-API/blob/main/examples/%EA%B5%AD%EB%82%B4%EC%A3%BC%EC%8B%9D/%EC%97%85%EC%A2%85/get_domestic_sector_price.py
- Example identifies the response list as inds_cur_prc_tm.
- Row field tm_n is named as time index in the example (시간n).
- The example does not establish that tm_n is a full event timestamp, response-generation timestamp, or value with date/timezone semantics.
- Do not map tm_n to EXACT Provider Source-Time.

### ka90005 — official individual guide
- The direct official page URL attempted during this review was not accessible through the current read channel.
- No authoritative endpoint-specific response-field conclusion is recorded here.
- Previously inspected captured payloads do not establish a response-generation timestamp; that remains a payload observation rather than a full official contract conclusion.

## Candidate implementation facts
- REST RawCaptureBuilder preserves full response payload but writes source_time_raw=None, source_time=None, source_time_quality=MISSING.
- received_at and capture_completed_at remain transport timestamps and must not be substituted.
- Existing Shadow freshness gate remains exact-only, maximum 300 seconds.

## Decision
No source-time code change is justified. N2-E remains BLOCKED pending:
1. the official ka90005 endpoint response specification or written Kiwoom confirmation of a full response/event timestamp field; and
2. any Provider timestamp field for ka10051/ka20001, or confirmation none exists, if these endpoints remain in N2-E scope.

A row-level time bucket or time-of-day without a Provider-supplied date and timezone is not equivalent to an absolute timestamp.

## Next minimum action
Obtain the official ka90005 guide content (or an official downloadable schema/export) and verify whether response body/header includes a full timestamp. Do not issue another Production Writer request for this purpose.

## Safety
Main untouched. Candidate branch only. PR #99 stays Draft/Open/Unmerged. No runtime, DB, credential, OAuth, production API, Actions, restart, or cleanup operation.
