# AI-Kiwoom-Gateway — Live GET Diagnostics Checkpoint (2026-10-14)

## Operator-provided GET-only results
All requests were made to loopback localhost using GET. No login, restart, subscription, TR, capture, or order action was performed.

### Adapter :18765
- `GET /status`: HTTP 200.
- Response reports `AdapterVersion=0.1.0`, `State=READY`, `OcxCreated=true`, `Connected=true`, `ExecutionEnabled=false`, `BindHost=127.0.0.1`, `Port=18765`, `ServerType=PRODUCTION`, `FrontFutureCode=A016C000`, `RealtimeRegistered=true`, `SetRealRegReturnCode=0`, `RawRealtimeCallbackCount=0`, `LastRawRealtimeAt=null`, `LastRealtimeAt=null`, `AdapterSequence=0`, `LastError=null`.
- `GET /stocks/realtime/status`: HTTP 404, empty body.
- `GET /stocks/realtime/latest`: HTTP 404, empty body.
- `GET /stocks/realtime/events?after_sequence=0&limit=5`: HTTP 404, empty body.

### Consumer :18766
- `GET /health`: HTTP 200, reports `READY`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, `feature_usage_class=RESEARCH`.
- `GET /v1/quality/stock/005930`: HTTP 200, `events=[]`, `continuity_status=UNKNOWN`, trade/book-derived features are null or zero.
- `GET /v1/bundle/stock/005930`: HTTP 404, empty body.

## Source comparison and interpretation
The reviewed feature-branch source `05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs` explicitly maps all three `/stocks/realtime/*` paths and includes them in the HTTP-200 route set. Therefore, the live Adapter returning 404 for those paths is a confirmed runtime/source discrepancy. A stale or different running executable is a leading hypothesis, but its cause is not yet proven.

The same source's `OpenApiHostForm.cs` says stock real-time registration occurs only when `_options.StockSymbols.Length > 0`; futures registration is separate. The observed status shows a futures code and futures realtime registration, but no raw callbacks or sequence advancement. Historical process metadata recorded no `--stock-symbols` argument, but that metadata has not been freshly re-collected in this checkpoint. Do not treat futures `RealtimeRegistered=true` as evidence that Samsung stock realtime is registered.

The Consumer source `04_Core/src/ai_kiwoom_gateway/consumer/app.py` defines `GET /v1/bundle/{asset}/{symbol}`; this handler returns 404 when `consumer.bundle(...)` is `None`. Thus the bundle 404 is consistent with missing Consumer data/bundle and does not by itself prove that the route is absent. The stock quality endpoint returning 200 with empty events and UNKNOWN continuity confirms that the Consumer currently has no usable stock event sample for `005930`.

## Status
- Samsung Electronics stock path / realtime ingestion: **NOT VERIFIED / NOT WORKING END-TO-END** based on this sample.
- Adapter route 404: **confirmed live mismatch with reviewed source; root cause unconfirmed**.
- Consumer bundle 404: **consistent with missing bundle data; route is present in reviewed source**.
- No code/runtime fix applied.
- No build or self-test passed; previous isolated builds failed with CS0579 duplicate generated attributes. Existing validation artifacts remain preserved.

## Next safe step
Read-only identify the process owning port 18765 and report its executable path, command line, and (only if the executable is inside the authorized repository root) SHA-256. Do not execute, stop, restart, replace, or modify that process/file. Keep all activity inside `D:\\chatgpr\\AI-Kiwoom-Gateway` and preserve protected untracked directories.

Safety invariants remain `read_only=true`, `execution_enabled=false`, `orders_authorized=false`. No GitHub Actions, no main update/merge, no PR mutation, no login/realtime registration/TR/capture/orders.
