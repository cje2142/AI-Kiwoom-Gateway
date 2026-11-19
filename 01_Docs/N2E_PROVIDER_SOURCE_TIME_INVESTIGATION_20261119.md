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

## Current conclusion

The REST raw-capture builder does not extract Provider Source-Time. The exact response body is preserved, so the next investigation should inspect actual payload field names and determine whether any provider-supplied time value exists for the target endpoints. Do not treat `created_at`, `received_at`, or `capture_completed_at` as Provider Source-Time.

## Next minimal investigation
Trace `TransportResponse.body_bytes` for the target endpoint payloads and inspect the existing captured raw records read-only, if available. Identify an exact provider timestamp field and documented semantics before proposing extraction. Do not make API requests or modify runtime data as part of this step.

## Guardrails
- Read-only investigation only.
- No synthetic date/time or timezone composition.
- No fallback from Provider Source-Time to Collector/transport timestamps.
- No main-branch edits, PR merges, or execution/trading enablement.
