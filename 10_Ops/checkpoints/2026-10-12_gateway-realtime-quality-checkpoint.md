# Gateway Runtime and Realtime Data Checkpoint — 2026-10-12

## Scope
Read-only operational checkpoint captured from the user's Windows PowerShell output on 2026-10-12 KST. This records observed API responses; it does not claim repository-local files were inspected or changed on the user's PC.

## Runtime and connection evidence
- Adapter UI: `State=READY`, `OCX=True`, `Connected=True`, `Realtime=True`, `Execution=DISABLED`.
- Gateway `GET http://127.0.0.1:18765/status`: `State=READY`, `Connected=True`, `ExecutionEnabled=False`, `RealtimeRegistered=True`, `SetRealRegReturnCode=0`, `LastError` empty.
- Observed callback counter increased from 38 to 62 over approximately 10.8 seconds; `LastRawRealtimeType=선물호가잔량`, key `A016C000`. The later status response timestamp was `2026-10-11T23:38:12.9038133+00:00` (2026-10-12 08:38:12.903 KST).
- Consumer `GET http://127.0.0.1:18766/health`: `status=READY`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, `feature_usage_class=RESEARCH`.

## Adapter event-buffer evidence
- `GET /futures/realtime/events?after=0&limit=5` returned five `FUTURES_ORDERBOOK_RAW` records for symbol `A016C000`, `RealType=선물호가잔량`.
- At that query, `latest_sequence=88`, `oldest_sequence=1`, `overflow_detected=false`. Only 5 events were requested/returned; this is not evidence that all 88 events remain buffered.
- Events included FID-keyed fields and `SourceVerification=VERIFIED_DIRECT_FID_REGISTRY`; `ExecutionEnabled=false`.

## Consumer context, quality, features and bundle
- `/v1/capabilities` reported `futures_context`, `quality_state`, and `consumer_bundle` as `AVAILABLE`; default feature usage is `RESEARCH`, automatic promotion false.
- `/v1/futures/A016C000/context` returned orderbook values and microstructure fields, but `quote.last`, trade volume/turnover, open interest, basis and participant-flow values were null.
- Context `data_quality`: trade `MISSING`; orderbook `VERIFIED`; continuity `CONTIGUOUS`; usage class `RESEARCH`.
- `/v1/quality/futures/A016C000` returned an accepted `FUTURES_ORDERBOOK_SNAPSHOT`, quality `VERIFIED`, continuity `CONTIGUOUS`, store sequence 166. Trade-print event was not present in the returned latest-event list.
- `/v1/features/futures/A016C000` returned `microstructure-0.1.0`, usage `RESEARCH`, `trade_imbalance=null`, signed/absolute trade quantity since reset both 0, OFI/top-book imbalance 0.0. These zeros must not be treated as directional signals while trade data is missing.
- `/v1/bundle/futures/A016C000`: generation/snapshot_generation 115, readiness `DEGRADED`, reason `FUTURES_TRADE_PRINT_MISSING`; required event types are `FUTURES_TRADE_PRINT` and `FUTURES_ORDERBOOK_SNAPSHOT`; latest gates: trade print `MISSING`, orderbook `ACCEPT`; continuity `CONTIGUOUS`.
- Bundle constraints: `read_only=true`, `execution_enabled=false`, `broker_native_fields_exposed=false`, `raw_market_stream_exposed=false`, usage `RESEARCH`.

## Verified conclusions
1. Kiwoom login/reconnection succeeded and Gateway is connected.
2. Raw realtime orderbook callbacks were observed and increased during the sampled interval.
3. Adapter event query returned real-type-tagged raw orderbook events.
4. Consumer context/quality/features/bundle endpoints responded with data.
5. Orderbook path is accepted and marked contiguous by Consumer quality output.
6. Full futures bundle is NOT ready: trade-print data is missing, several fields are null, and readiness remains DEGRADED.

## Unverified / unresolved
- Whether trade prints are absent at OCX subscription/callback, absent in the Adapter event mapping, or lost/omitted downstream in Consumer storage/quality processing.
- Whether the currently registered real-time types include the needed trade-print stream (`선물시세`) and whether it produces callbacks.
- Freshness after the exact checkpoint timestamps; repeat current status/event-type checks during the active market session.
- Whether Consumer actually ingests every Adapter event; health READY alone does not establish ingestion.
- `SetRealRegReturnCode=0` is a raw observed return value; do not infer official success semantics solely from the number.

## Required next steps
1. Read-only inspect recent Adapter events and aggregate `EventType` / `RealType` to determine whether any `FUTURES_TRADE_PRINT` records exist.
2. Verify trade real-type registration and callback path before changing registration or restarting the shared Adapter.
3. If raw trade callbacks exist, trace extractor/FID mapping and Consumer store/quality handling; if absent, inspect subscription configuration and callback wiring.
4. Keep the bundle readiness gate at DEGRADED until verified trade-print data and freshness pass explicit checks.
5. Keep both child projects informed using this checkpoint as the canonical source.

## Safety invariants
- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Bind/listen only on localhost as configured.
- `AI-Kiwoom-Gateway` owns shared Adapter lifecycle. Consumer projects must not independently restart, replace, or deploy the Adapter.
- No live order execution, order authorization, binary deployment, or process restart is authorized by this checkpoint.
