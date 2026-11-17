# N2-E REST Source-Time Root Cause — 2026-11-17

## Finding

**ROOT CAUSE IDENTIFIED IN CANDIDATE CODE — REST RAW BUILDER HARD-CODES SOURCE-TIME AS MISSING**

Candidate branch:
`integration/n2e-credential-provider-source-time-20261116`

Inspected source files and blob SHAs:

- `04_Core/src/ai_kiwoom_gateway/collectors/rest/base.py`
  - Blob: `03ff473e4c39a24bb3f2f730f0f5fd470cac82f2`
  - `BaseRestCollector.collect()` obtains the transport response and passes it to `RawCaptureBuilder.build_rest_capture(..., response=response)`.
- `04_Core/src/ai_kiwoom_gateway/capture/raw_builder.py`
  - Inspected directly on the candidate branch.
  - In `RawCaptureBuilder.build_rest_capture()`, the constructed `PendingRawCapture` sets:
    - `source_time_raw=None`
    - `source_time=None`
    - `source_time_quality="MISSING"`
  - The response body is retained as `payload_raw`, but no Provider Source-Time extraction or mapping occurs in this builder.
- `04_Core/src/ai_kiwoom_gateway/storage/sqlite_store.py`
  - Blob: `5d890117c3b029d3f200c981f1a3adff865145c0`
  - Persists `capture.source_time_raw`, `capture.source_time`, and `capture.source_time_quality` directly to SQLite. No Source-Time synthesis occurs in storage.
- `04_Core/src/ai_kiwoom_gateway/collectors/rest/ka90005.py`
  - Blob: `859a11603caee2765dafb49638e06bd33b30b986`
- `04_Core/src/ai_kiwoom_gateway/collectors/rest/ka20001.py`
  - Blob: `d903a82a3b6dddcd7292fbe82a777380ecee2a04`
- `04_Core/src/ai_kiwoom_gateway/collectors/rest/ka10051.py`
  - Blob: `897fea4f6a36c5564b42bf50521ed18579614fb1`
  - These are request builders; they do not supply a Provider Source-Time mapping.

## Causal chain

1. REST transport returns the response.
2. `BaseRestCollector` passes the response to `RawCaptureBuilder`.
3. `RawCaptureBuilder` unconditionally sets Source-Time fields to null/MISSING.
4. `SQLiteStore` persists those values unchanged.
5. Shadow Poller reads the six new rows and rejects them under the existing fail-closed exact Provider Source-Time policy.

This matches runtime evidence for sequences 201–206: all six rows had `source_time=NULL` and `source_time_quality=MISSING`; Shadow observed six rows and rejected all six as unverified.

## What is and is not established

Established:
- The current candidate REST Raw Builder does not extract or map Source-Time at all.
- Storage is not dropping a populated timestamp; it stores the builder's explicit missing values.
- Shadow same-physical-DB handshake remains MATCH.
- The Source-Time Gate correctly rejects these captures.

Not yet established:
- Whether the three Kiwoom endpoint response payloads contain a documented authoritative provider timestamp field suitable for exact Source-Time.
- The endpoint-specific field name, semantics, timezone, and parsing rules.
- Whether one common response field exists across all three endpoints or endpoint-specific mappings are required.

## Next minimal implementation path

1. Verify official/provider response specifications and real captured response payload structure for `ka90005`, `ka20001`, and `ka10051`; do not infer timestamp fields from arbitrary date values.
2. Only if an authoritative Provider Source-Time field is documented and present, implement narrow extraction/normalization in the candidate REST capture path and preserve raw source value plus exact quality classification.
3. Add focused offline tests for exact, missing, malformed, derived-date, and timezone cases.
4. Keep the current 300-second Source-Time Gate unchanged.
5. Do not rerun Production Writer until the mapping is implemented and separately approved for a new bounded Production capture.
6. Do not modify Main, merge PR #99, restart Adapter/Main/Shadow, or alter existing runtime evidence.

No implementation changes were made in this root-cause investigation. This checkpoint is documentation-only.
