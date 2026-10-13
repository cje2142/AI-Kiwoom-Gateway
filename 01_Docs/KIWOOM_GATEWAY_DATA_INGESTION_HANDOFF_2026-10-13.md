# AI-Kiwoom-Gateway — Continuation Backup (2026-10-13)

## Scope
This checkpoint records the current investigation into why the live Consumer API has missing stock/market snapshots despite the Adapter reporting live futures callbacks. It is a documentation-only handoff; it does not change code, runtime processes, schedules, credentials, or trading settings.

## Canonical repository state checked
- Repository: cje2142/AI-Kiwoom-Gateway
- Default branch: main
- Latest commit observed at checkpoint: 51607f5a362f9ed32201cbdd46c278b2a4814b2e — “Clarify Gateway and consumer project ownership boundaries” (2026-10-13).
- Canonical operating model: 10_Ops/architecture/GATEWAY_OPERATING_MODEL.md.
- Existing handoff: 01_Docs/KIWOOM_GATEWAY_HANDOFF_2026-10-09.md.
- Architecture and data-contract frozen boundary remains v0.1. No order/execution path is authorized.

## Safety invariants
- Preserve read_only=true, execution_enabled=false, orders_authorized=false.
- Do not restart/relogin the shared Adapter while already READY/PRODUCTION/realtime registered merely to test downstream data.
- Do not run production capture without explicit approval and the required --ack-read-only-production flag.
- Never publish App Key, App Secret, access tokens, credential-bearing logs, or unnecessary high-frequency raw data.
- Do not run GitHub Actions for this investigation.

## Latest local observations supplied by operator (2026-10-13)
- Adapter PID 6200; Consumer PID 10048.
- Adapter listener/status is reachable at 127.0.0.1:18765; Consumer API at 127.0.0.1:18766.
- Adapter /status: State=READY, OcxCreated=true, Connected=true, ServerType=PRODUCTION, FrontFutureCode=A016C000, FrontFutureName=F 202612, RealtimeRegistered=true, SetRealRegReturnCode=0, RawRealtimeCallbackCount=69810, last raw event type “선물호가잔량”, last key A016C000, LastError=null; callback timestamp was 2026-10-13T01:42:58.4083195+00:00.
- Consumer /health returned READY, read_only=true, execution_enabled=false. Per app.py, READY means at least some data exists; it does not guarantee every requested symbol/market is populated.
- GET /v1/stocks/005930/snapshot -> 404 stock snapshot not found.
- GET /v1/markets/KOSPI/snapshot -> 404 market snapshot not found.
- GET /v1/quality/stock/005930 and /v1/features/stock/005930 returned 200 but empty/unknown/default-null values.
- GET /v1/bundle/stock/005930 -> 404 consumer bundle not found.
- Consumer logs indicated REST mode ON_DEMAND_READ_ONLY, credential_env_present=false and startup WAITING_FOR_OPENAPI_LOGIN earlier; stderr contained the normal Uvicorn startup and FastAPI on_event deprecation warning.
- The above is operator-supplied local evidence; it is not a fresh independent local machine check by GitHub.

## Code-path findings from static source review
1. run_consumer_api.py starts ConsumerRuntime and an OpenApiFuturesConsumerBridge. The observed live event bridge is futures-specific and polls the Adapter's futures realtime events endpoint, then calls runtime.ingest_event().
2. ConsumerRuntime creates snapshots/bundles from events that are ingested. A successful health response or an empty quality/features response does not imply stock/market events are flowing.
3. Existing code defines stock realtime events and market REST normalization/capture workflows, but code definitions and replay scripts are not proof those events are continuously delivered into the running Consumer.
4. Adapter LocalStatusServer endpoints found in previous search included /health, /status, /futures/front, /futures/realtime/latest, /futures/realtime/events, and /research/futures/history-probe. No live stock/market event route was found in that search.
5. 09_Validation/tools/capture_market_snapshot_production_readonly.py is a bounded Production read-only capture tool. It requires --ack-read-only-production; limits endpoints to ka90005, ka20001 and ka10051; requests both KOSPI and KOSDAQ (6 REST captures); initializes local SQLite and writes a manifest beneath runtime_data/validation by default; credential values are read from KIWOOM_APP_KEY and KIWOOM_APP_SECRET environment variables; execution_enabled=False. Capture is a live Production network request and must not be run without explicit operator approval.
6. 09_Validation/tools/replay_market_snapshot_production.py is an offline replay tool. It requires a DB, manifest and --ack-ka90005-runtime-freshness-evidence. It uses stored captures and a newly instantiated in-memory ConsumerRuntime; it does not itself update the already-running Consumer service. Its source currently assigns normalized_at=datetime(2026, 9, 28, tzinfo=UTC), so evaluate this hard-coded timestamp before treating replay freshness timestamps as current.
7. README says Market Snapshot / Sector Snapshot Production replay was previously promoted/READY. This previous replay checkpoint does not conflict with the current runtime observations: offline replay can pass while the live Consumer process remains unpopulated for a requested stock/market.

## Current diagnosis
Evidence is consistent with a data-plane / ingestion-path gap, not a basic Adapter connectivity failure. The proven live path is futures callbacks -> Adapter futures event endpoint -> futures Consumer bridge. The present evidence does not prove a live stock realtime bridge or a REST market capture feeding the long-running Consumer. Do not describe the exact defect as conclusively located until the bridge/source registrations and runtime event counts are inspected.

## Next work — read-only, in order
1. Inspect the exact current source in main for:
   - 09_Validation/tools/capture_market_snapshot_production_readonly.py
   - 09_Validation/tools/replay_market_snapshot_production.py
   - run_consumer_api.py and OpenApiFuturesConsumerBridge
   - stock realtime event definitions/normalizers and any stock bridge/adapter routes
   - REST capture scheduling/call sites and any manifest-to-live-consumer ingest path
2. Identify an existing supported, non-invasive way to observe event ingestion per asset/event type. Use source inspection first; do not touch the running Adapter.
3. On the Windows host, collect one read-only snapshot of Consumer API endpoints and relevant source/log metadata, then compare event counts/updated timestamps to the Adapter callback count. Redact secrets.
4. Decide whether this is missing live integration (stock/market source -> adapter -> bridge -> runtime), a symbol/key mapping discrepancy, or stale/incompatible event schema.
5. Only after evidence: propose the smallest scoped implementation/test plan. Keep frozen contracts and v0.1 architecture unchanged unless a separately approved decision says otherwise.
6. Production REST capture may be used only after explicit approval; it uses real production read-only endpoints and writes local SQLite/manifest artifacts. Offline replay must remain clearly labeled as replay and not as live Consumer evidence.

## Not completed / do not infer
- No new runtime or production REST capture was run in this checkpoint.
- No code edits, deployments, restarts, logins, scheduler changes, orders or executions were performed.
- No live stock/market feed into the long-running Consumer has been proven.
- No claim is made that a currently live Consumer can be repaired by replay alone.

## Follow-up source inspection (2026-10-13, continued)
8. The repository does contain a standalone RealtimeSubscriptionRunner for Kiwoom WebSocket realtime types 0B and 0D. It connects, sends a REG subscription, and passes REAL frames to BaseRealtimeCollector.
9. BaseRealtimeCollector.process_frame() filters the subscribed symbol/type and persists raw captures through a storage_submitter; it does not normalize events into ConsumerRuntime or call runtime.ingest_event(). The endpoint registry defaults 0B and 0D to enabled=False. Production capture has its own explicit acknowledgement gate, and the existing 2026-09-28 validation proves bounded realtime capture/normalization semantics at that checkpoint, not that the long-running Consumer receives those events today.
10. 09_Validation/tools/capture_realtime_0b0d_production_readonly.py invokes a bounded validation flow and writes capture artifacts; replay_realtime_0b0d_normalizer_quality.py is offline NDJSON replay. Neither source path is a live bridge into the long-running Consumer.
11. 09_Validation/tools/capture_market_snapshot_production_readonly.py is an explicit one-shot, bounded REST capture of six source requests for KOSPI/KOSDAQ. replay_market_snapshot_production.py creates a fresh in-memory ConsumerRuntime for each market and ingests the replayed events there. No inspected call path connects its captured manifest or replay runtime to the running API process.
12. Static inspection of the current consumer/ package found openapi_futures_bridge.py as the only dedicated source bridge, and run_consumer_api.py instantiates only that bridge. The source therefore strongly supports a missing live-ingestion integration for stock realtime and market REST data, although the exact runtime deployment and any out-of-tree process still need local confirmation.
13. Important design distinction: the existing 0B/0D collector output contract is raw-capture persistence, while ConsumerRuntime expects normalized final events (TRADE_PRINT, ORDERBOOK_SNAPSHOT) with quality metadata. A future bridge must explicitly define where normalization/DQ occurs, how persisted events are read/published, symbol/time/sequence lineage, reconnect reset behavior, and how the shared Kiwoom session lifecycle is protected. Do not simply call the current runner alongside the existing Adapter without confirming session ownership and approved connection topology.

## Updated diagnosis and implementation boundary
- Confirmed by source: standalone 0B/0D collector -> raw storage; one-shot market REST capture -> raw storage/manifest; offline replay -> isolated in-memory runtime; running Consumer API entrypoint -> futures-only bridge.
- Most likely missing connection: validated stock/market source outputs are not fed into the same long-running ConsumerRuntime used by the API. This is a strong static-code conclusion, but local process/runtime evidence is still required before declaring the operational root cause closed.
- The next implementation should not blindly add another independent production WebSocket login. First determine whether stock realtime must be exposed by the shared Windows Adapter or can be safely owned by an existing shared session, consistent with the frozen shared-runtime policy. For market REST, determine the consumer-owned bounded refresh cadence and persistence/cache owner before adding ingestion.
- Minimal safe next step: perform local read-only source/process/route/log inspection and tests; then prepare a design-only change proposal. Do not change the frozen v0.1 contract, auto-promotion, shared Adapter lifecycle, or order flags.