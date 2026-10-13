# AI-Kiwoom-Gateway — Next-Step Design Note (2026-10-13)

## Purpose
Plan a safe future connection from the existing shared Adapter to the already-running ConsumerRuntime for stock 0B/0D events. This is a design note only; it makes no runtime change.

## Verified branch checkpoint
- Repo: `cje2142/AI-Kiwoom-Gateway`
- Branch: `test/stock-ingestion-runtime-20261013`
- Test result reported by operator after fixing Python import precedence: 10 passed, 0 failed, 1 StarletteDeprecationWarning.
- The handoff document was updated in commit `1b180f7048ab82b7e2a842d8a879737323f76b3b`; this design note was committed as `c986876cf7efebf8f01ed8d3ec681643de58ca1a`.
- Latest compare after both documentation commits: feature branch is five commits ahead of `main`, zero commits behind; no PR or merge was created.

## Existing source patterns
- `09_Validation/tools/run_consumer_api.py` starts one `ConsumerRuntime` and only `OpenApiFuturesConsumerBridge`.
- `OpenApiFuturesConsumerBridge` polls `GET /futures/realtime/events?after_sequence=<cursor>&limit=1000`, normalizes adapter payload to final canonical events, runs event-type quality checks, and calls `runtime.ingest_event(final_event)`.
- It advances its cursor from `AdapterSequence`, records ingested/rejected/error counters, and marks continuity `RESET_REQUIRED` when adapter reports `overflow_detected`.
- Its normalizer currently dispatches only futures trades and futures orderbook records based on `source_endpoint`; it uses futures-specific raw builder, normalizers, and quality evaluators.
- `ConsumerRuntime.ingest_event()` already accepts canonical stock event types `TRADE_PRINT` and `ORDERBOOK_SNAPSHOT`, invokes the shared latest-event state and feature engine, then builds/publishes stock snapshots and bundles.
- 0B/0D standalone capture and replay are not proof of an operational adapter-to-consumer stream; raw collector records must be normalized and quality-gated first.

## Design questions that must be answered from source before implementation
1. Does the shared Adapter currently own stock 0B/0D subscriptions/routes/events, or are the only available 0B/0D definitions standalone runner routes? Inspect Adapter runtime and endpoint registry. Do not initiate a second production WebSocket session to find out.
2. If a shared Adapter stock event route exists, define response schema, cursor semantics, event retention/overflow signals, and how sequence IDs are unique/monotonic across futures and stock streams.
3. Select the raw-builder/normalizer/quality evaluator for 0B and 0D; ensure their input contract is an Adapter event, not an offline capture artifact that requires unavailable fields.
4. Specify event type mapping:
   - 0B -> canonical `TRADE_PRINT`
   - 0D -> canonical `ORDERBOOK_SNAPSHOT`
   and preserve market, symbol, source time, receive time, store sequence, source verification, continuity status, and quality report.
5. Decide whether a single bridge polls one unified event queue or separate asset queues. Avoid competing cursors that miss records or over-count shared sequences.
6. Define cursor initialization and reset/reconnect behavior. Avoid initializing at latest sequence if that discards required first events without an explicit design decision.
7. Test error handling: malformed records, unknown endpoint/type, stale and duplicate sequence, overflow/reset-required continuity, blocked quality reports, symbol normalization, and shutdown.
8. Verify status/readiness semantics carefully: stock not yet received should remain missing/404; health READY must not be interpreted as every asset populated.

## Required offline tests before wiring
- Normalize synthetic Adapter 0B and 0D events into canonical events.
- Verify the generated canonical schema and quality report exactly matches `ConsumerRuntime.ingest_event()` and snapshot builders.
- Verify accepted records create API stock snapshots; BLOCK records never overwrite existing state.
- Verify cursor handles duplicate/out-of-order/overflow conditions without silently skipping unseen data.
- Verify normalizing stock events does not affect futures events or the existing safety properties.
- Run existing bridge/runtime tests offline with `PYTHONPATH=D:\\chatgpr\\AI-Kiwoom-Gateway\\04_Core\\src`.

## Non-negotiable safety constraints
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- Do not enable stock endpoint registry entries or production capture during this design phase.
- Do not start a standalone runner, add a second Kiwoom login/session, restart or relogin the shared Adapter/Consumer, or change schedules.
- Do not invoke GitHub Actions; usage is exhausted.
- Do not change frozen v0.1 data contracts or merge to `main` without a separate reviewed checkpoint.


## Additional source confirmation (2026-10-13)
- Existing 0B normalizer `normalize_0b_record` requires a raw-capture record whose `source_endpoint` is `0B` and whose raw WebSocket entry has type `0B`. It produces canonical `TRADE_PRINT`, a candidate schema (not final event by itself), timestamp and lineage fields.
- Existing 0D normalizer `normalize_0d_record` similarly requires a raw-capture record with endpoint/type `0D`, and produces candidate `ORDERBOOK_SNAPSHOT` data with explicit level-1 quote values.
- Existing quality evaluators `evaluate_0b_candidate` and `evaluate_0d_candidate` apply live-trade/orderbook freshness profiles and pass through source verification and continuity status. 0D is configured with stricter stale/block thresholds than 0B.
- The current futures bridge's `normalize_adapter_event` path is not drop-in reusable for stock: it builds a futures raw record using `OpenApiFuturesRawBuilder`, switches on futures source endpoints, and uses futures quality evaluators. A stock bridge must not simply relabel an adapter frame; it needs the right raw builder/capture contract, normalizer, and quality evaluator, then convert a candidate + evaluation into the final event schema accepted by `ConsumerRuntime`.
- The normalizer `lineage(record)` requires `capture_id`, `collector_id`, `collector_sequence`, and `store_sequence`. The proposed adapter-facing contract must produce these fields or explicitly adapt the storage-backed capture record without weakening lineage.
- Adapter stock event-route presence remains **unverified** in this connector-only source check. Static evidence confirms the Consumer entrypoint only starts the futures bridge, but the specific Adapter route contract and current process state need further local read-only inspection before implementation.
