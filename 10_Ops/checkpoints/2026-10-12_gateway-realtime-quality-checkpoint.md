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

## Market-open follow-up evidence — 2026-10-12 09:26–09:28 KST

Source: PowerShell outputs supplied by the user. This is a user-observed runtime checkpoint, not a direct connection from GitHub to the user's PC.

### Gateway and event buffer
- At 09:26:42 KST, /status reported State=READY, OcxCreated=true, Connected=true, RealtimeRegistered=true, ExecutionEnabled=false, LastError=null.
- RawRealtimeCallbackCount=45447; last callback type 선물호가잔량, symbol A016C000; LastRawRealtimeAt=2026-10-12T00:26:42.3421845+00:00 (09:26:42 KST).
- Event buffer query returned oldest_sequence=39803, latest_sequence=45447, event_count=10, overflow_detected=false. The 10 returned events included FUTURES_ORDERBOOK_RAW / 선물호가잔량 and FUTURES_TRADE_RAW / 선물시세. This confirms these event types existed in the sampled buffer, not that every event was consumed downstream.
- Example raw trade records carried fields including last price (FID 10), signed trade quantity (FID 15), cumulative volume (FID 13), and turnover (FID 14); SourceVerification=VERIFIED_DIRECT_FID_REGISTRY. Raw field semantics should continue to be checked against the repository field registry.

### Consumer quality and bundle
- /v1/quality/futures/A016C000: FUTURES_TRADE_PRINT and FUTURES_ORDERBOOK_SNAPSHOT both VERIFIED, ACCEPT, and CONTIGUOUS; source time 09:26:42 KST; store sequences 45445 and 45447 respectively.
- /v1/bundle/futures/A016C000: readiness READY, no reasons, required event types both ACCEPT, continuity CONTIGUOUS, generation and snapshot generation 33499.
- Snapshot reported last=1038.7, best bid=1038.65, best ask=1038.8, cumulative volume=17921, cumulative turnover=4645967.0, open interest=138339. Participant flow foreign/institution values remained null and verification status HOLD.
- Features were usage_class=RESEARCH; trade imbalance approximately 0.05541, signed trade quantity since reset 993, absolute quantity 17921, level1 OFI 4.0, position flow UNCLASSIFIED. These are research features, not trade authorization.
- Capabilities contract version 0.1; read-only true, execution disabled, localhost-only runner true, raw market stream not exposed.

### Ten-second continuity sample — 2026-10-12 09:28 KST
- Callback counter increased from 47037 to 47238 over 10.2 seconds: delta +201 (about 19.7 callbacks/sec over this sample).
- Connected=true, RealtimeRegistered=true, LastError empty; last raw callback timestamp advanced from 00:28:04.2533221+00:00 to 00:28:14.4543052+00:00.
- This supports continuous callback activity during that sampled interval only; it does not prove all downstream consumers or REST OAuth remain healthy.

### Current assessment and follow-up
- The earlier FUTURES_TRADE_PRINT_MISSING state is resolved in this supplied 09:26 KST Consumer quality/bundle output. Do not retain the old DEGRADED conclusion as current.
- Gateway / Adapter callback path and Consumer futures trade/orderbook quality were observed healthy at the times above.
- Separate Kiwoom REST OAuth is not tested by /status, /health, or futures bundle endpoints. Prior repository checkpoint from 2026-10-09 records a successful production OAuth token issuance at that earlier time, but its token expiry was 2026-10-10; it must not be reused or assumed valid now.
- Next task: inspect existing REST auth issuer/provider/transport and scheduled automation in the repository; identify a safe token-status or token-issuance smoke test that uses existing secret-provider sources and does not print or persist app secrets or token values. Do not run the combined 1800-second production shadow script for an auth-only check.
- Any live production token issuance or REST market-data request should be explicitly bounded, read-only, and should not submit orders. Verify HTTP/provider return status and schema without displaying credentials. Record only redacted result, expiry metadata, and timestamp.
- Investigate Task Scheduler return code 3221225786 (0xC000013A) for AI-Kiwoom-Daily-Automation separately; do not infer success from task start/completion events alone.

### Safety invariants reaffirmed
- read_only=true, execution_enabled=false, orders_authorized=false.
- No orders, no process restart, no Adapter registration change, and no credential/token values written to GitHub.
