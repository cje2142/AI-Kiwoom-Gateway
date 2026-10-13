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


## Adapter source audit — concrete result (2026-10-13)
Reviewed `05_Adapters/kiwoom_openapi_windows/Program.cs`, `OpenApiHostForm.cs`, `FuturesRealtimeExtractor.cs`, `FuturesRealtimeEventStore.cs`, and `LocalStatusServer.cs` on this branch.

### Confirmed current behavior
- `Program.cs` creates only `FuturesRealtimeEventStore` and passes it to `LocalStatusServer` and `OpenApiHostForm`.
- `OpenApiHostForm.OnShown()` registers only the front futures contract using `FuturesRealtimeSpec` and one `SetRealReg` call. The current callback always calls `FuturesRealtimeExtractor.Extract`.
- `FuturesRealtimeExtractor` classifies only `FuturesRealtimeSpec` types; unsupported real types return null. It emits only `FUTURES_TRADE_RAW` and `FUTURES_ORDERBOOK_RAW`.
- `FuturesRealtimeEventStore` is typed as futures events and holds a bounded 4096-event FIFO. Its cursor and overflow response is scoped to that futures-only queue.
- `LocalStatusServer` exposes `/futures/realtime/latest` and `/futures/realtime/events`, but no stock realtime route.
- Thus the current shared Adapter does **not** expose stock 0B/0D events through its existing localhost API. The standalone Python `RealtimeSubscriptionRunner` is a different transport/session path; starting it is not an acceptable workaround because it may create a second production WebSocket session.
- Adapter callback sequence is currently allocated once per raw callback by `AdapterStateStore.NextSequence()`, before futures extraction. Reusing this global sequence in a separate stock-only queue could create misleading gaps because unrelated event types consume sequence numbers.

### Safest architectural direction (design decision, not implemented)
Extend the existing Windows Adapter and its already-owned Kiwoom OCX session, rather than starting a second realtime runner. Keep stock subscription opt-in and explicitly configured; do not hard-code a production stock symbol list or enable 0B/0D by default.

Implementation should be staged:
1. **Adapter event contract first:** add typed stock raw event model/extractor for verified Kiwoom real types and FIDs; add an explicit stock subscription configuration/opt-in; keep current futures subscription behavior unchanged.
2. **Sequence/cursor isolation:** preserve the existing futures queue and cursor contract unchanged. Give stock events their own monotonic stock-stream sequence (or another formally specified per-stream cursor) so unrelated futures callbacks cannot be misread as missing stock events. Expose a dedicated localhost-only GET route such as `/stocks/realtime/events?after_sequence=N&limit=...` with the same bounded-buffer and explicit overflow semantics. The route name is a proposal until contract tests pin it.
3. **Consumer bridge:** add a stock-specific polling bridge with an independent cursor. Convert adapter fields into the exact raw-capture record required by `normalize_0b_record` / `normalize_0d_record`, run `evaluate_0b_candidate` / `evaluate_0d_candidate`, and pass only the final quality-enriched event to `ConsumerRuntime.ingest_event()`.
4. **Continuity and safety:** define what overflow/reconnect does to continuity status and ensure a gap causes quality to reject/block or explicitly mark data unusable; do not advance a cursor past an event that failed normalization without recording a rejection/error and preserving the ability to diagnose it.
5. **Offline-first tests:** C# structural self-test for extractor classification and subscription guard; Python fake-adapter bridge tests for cursor, overflow, normalization, quality BLOCK, and API snapshot; regression tests proving futures cursor/event contract remains unchanged.
6. **Local compile/test gate:** because GitHub Actions is unavailable, the operator must run the Windows x86 Adapter structural self-test/build and Python offline tests locally before any live subscription is considered.
7. Only after these gates pass should any operator-approved market-time validation be planned. Do not perform it as part of this work.

### Explicitly out of scope
- No change to current `SetRealReg` behavior, no 0B/0D registration, no new route, and no Consumer runtime wiring in this documentation-only audit.
- No production request, second WebSocket connection, login, process restart, scheduler change, order or execution.
- Frozen v0.1 contract and all execution flags remain unchanged.

## Implementation checkpoint — Adapter stock raw stream (2026-10-13, not locally validated)
- Added StockRealtimeSpec, StockRealtimeEvent, StockRealtimeExtractor, and StockRealtimeEventStore in the Windows Adapter.
- Added explicit `--stock-symbols` parsing (1-100 unique six-digit numeric codes). Empty/default configuration leaves stock registration disabled; login is still separately opt-in with `--login`.
- Added localhost GET routes `/stocks/realtime/status`, `/stocks/realtime/latest`, and `/stocks/realtime/events?after_sequence=N&limit=...`.
- OpenApiHostForm now dispatches stock native real types through a stock-specific extractor and a separate stock event sequence/queue, while preserving the existing futures event store and futures route.
- Added synthetic checks to AdapterSelfTest for opt-in parsing, invalid symbol rejection, FID registry presence, raw field preservation, independent stock sequence, and execution-disabled status.
- Important: these changes are remote branch source edits only. The Windows x86 build and `--self-test` have **not** been run locally. No GitHub Actions were used.
- At this first Adapter-only checkpoint, the Consumer bridge was not yet implemented. The following checkpoint below records its subsequent source implementation. The new Adapter route still returns raw FID strings; canonicalization and DQ are performed by the new Python bridge, which remains locally unvalidated.
- Do not start/restart the Adapter or pass `--login --stock-symbols` on Production. First fetch this branch into the local checkout, inspect the diff, run the Windows x86 build and structural self-test, and run Python offline tests. Market-time subscription remains a separately approved action.

## Implementation checkpoint 2 — Python Consumer bridge (2026-10-13, not locally validated)
- Added consumer/openapi_stock_bridge.py. It polls the new localhost stock events route, maps raw Adapter FID fields into the existing 0B/0D raw-capture input contract, calls the existing endpoint normalizer and DQ evaluator, and submits quality-enriched canonical events through ConsumerRuntime.ingest_event().
- Source verification is deliberately set to PENDING_DIRECT_RUNTIME for this new adapter-to-consumer path. Until the Windows build and local verification are complete, candidates are PARTIAL/DEGRADED rather than promoted to VERIFIED/ACCEPT.
- The bridge uses its own cursor, carries RESET_REQUIRED when the Adapter reports overflow, counts ingested/rejected/errors, and retries initialization if an older Adapter does not yet expose the stock route.
- Added 08_Tests/unit/consumer/test_openapi_stock_bridge.py for synthetic normalization, snapshot ingestion, and overflow continuity behavior.
- Updated run_consumer_api.py source to start/stop the stock bridge alongside the existing futures bridge. This is a source change only; the currently running Consumer process was not restarted.
- Still unverified: Python tests have not been run against this new bridge; the Windows x86 Adapter has not been built or self-tested locally. Do not merge, deploy, restart the Consumer, or start Production stock subscriptions until the local test gate passes.


## Checkpoint 3 — verified local build/tests and source-audit follow-up (2026-10-13)

### Latest operator evidence
- Branch `test/stock-ingestion-runtime-20261013`; local HEAD and `origin/test/stock-ingestion-runtime-20261013` both reported `429c14cb1486a829cc9dc3b7eb8583502838a7a0`; working tree clean.
- Isolated .NET publish succeeded in `%TEMP%\AI-Kiwoom-Gateway-Adapter-buildcheck-20261013-v2\publish`; adapter `--self-test` printed `OPENAPI_ADAPTER_SELF_TEST_PASS`.
- Focused Python regression suite: **26 passed, 1 StarletteDeprecationWarning in 0.54s** with session-only `PYTHONPATH` set to the active repository's `04_Core\src`.
- UTF-8 inspection showed `주식체결` and `주식호가잔량` intact.
- Existing Adapter PID 6200 was observed on normal `bin\Release` path using `--bind 127.0.0.1 --port 18765 --login --research-history-probe`; do not interfere with it.

### New static findings
- In `OpenApiHostForm.cs`, stock callbacks use `_stockRealtime.NextSequence()`, while futures callbacks use `_state.NextSequence()`. This source shape appears to separate the streams' sequence allocation. Do not infer live correctness from static evidence alone.
- `StockRealtimeEventStore.QueryAfter()` correctly detects overflow using `afterSequence < _droppedThroughSequence`, where the dropped-through marker advances from actual records removed from the stock queue.
- `OpenApiStockConsumerBridge.poll_once()` propagates `RESET_REQUIRED` only to events included in that response. If the Adapter says `overflow_detected=true` but returns an empty event list, Consumer quality state is not updated in that poll. This must be explicitly designed/tested.
- `initialize_cursor()` sets cursor to the latest sequence returned from `?after_sequence=0&limit=1`; this deliberately skips retained events that predate bridge initialization. Record this as policy or change it only with tests/design decision.
- The route returns both `oldest_sequence`, `latest_sequence`, and `overflow_detected`, but bridge initialization currently uses only `latest_sequence`; consider whether it should use oldest minus one to replay retained records and mark continuity if loss already occurred.
- FID meanings are not independently confirmed from an authoritative Kiwoom OpenAPI+ reference. Current structural Self-Test validates registration-list presence, not actual native field semantics or real event values.
- `StockRealtimeExtractor` raw events carry `SourceVerification="VERIFIED_DIRECT_FID_REGISTRY"`, while the Python bridge correctly overrides the DQ evaluator input to `PENDING_DIRECT_RUNTIME`. Search downstream for any consumer of the raw marker before considering it harmless.
- Existing canonical normalizers identify `source_channel="KIWOOM_REST"` and `transport="WEBSOCKET"`. Current stock bridge ingests from local Adapter HTTP polling and upstream OCX callback; whether these field names describe upstream acquisition versus immediate bridge transport needs explicit lineage review, not an undocumented string rewrite.

### Next tasks (priority)
1. Resolve source and canonical lineage metadata semantics; make sure unverified raw marker cannot be mistaken for final direct-runtime verification.
2. Add focused unit tests for: overflow=true + empty events; overflow reset on the next event; cursor initialization with retained events; adapter poll exception/retry; runtime ingest rejection/exception and cursor advancement; malformed event observability.
3. Decide retention startup behavior: replay retained events from oldest-1 (mark RESET_REQUIRED if overflow history means a gap) versus start-at-latest with explicit intentional-drop policy. Keep choice documented and tested.
4. Confirm every trade and 10-level orderbook FID from a trustworthy Kiwoom OpenAPI+ FID reference. Do not claim that mapping is validated until source reference and field meaning checks are recorded.
5. Re-run the focused offline Python tests after any source change and update this handoff. Keep current Consumer and Adapter processes untouched.

### Safety gate
No Actions, PR, merge/main change, login, new stock subscription, production capture, process restart, or execution flag change. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`. Live runtime verification must remain PENDING until explicitly approved.


## Checkpoint 4 — implementation and local verification gate (2026-10-13)
- Feature commit `9b628c5f6581bb83f459526da645e7df090126f3` hardens the stock bridge cursor/continuity/error diagnostics and adds tests for empty overflow, cursor policies, normalization/runtime errors, rejection and duplicate sequences.
- Startup behavior is now explicit: `replay_retained_events=False` preserves start-at-latest compatibility; `True` starts from oldest retained sequence minus one. Both are explicit options, and cursor initialization preserves RESET_REQUIRED if Adapter reports prior overflow. The deployment/default choice still needs operator acceptance and local review.
- A poll reporting overflow with an empty events list keeps an observable bridge-level RESET_REQUIRED state; it does not synthesize a fictitious market event. RESET_REQUIRED remains latched; an explicit reset/resynchronization policy is still required before safely clearing it.
- Canonical contract fields `source_channel` and `transport` were intentionally not rewritten. The bridge adds `bridge_diagnostics` to distinguish local Adapter HTTP ingress and Kiwoom OCX upstream while keeping `PENDING_DIRECT_RUNTIME`.
- Official field source audit created `01_Docs/KIWOOM_GATEWAY_STOCK_FID_AUDIT_2026-10-13.md`. Core stock trade and orderbook level mappings match the official Kiwoom OpenAPI+ developer manual sections 5.2/5.4. Extra trade FIDs 9081/1030/1031/1314/1315/1316 need comparison with installed KOA Studio metadata.
- Tests have been added but not run after this update. The prior `26 passed` result predates this new code.
- Local PC verification is blocked because the Desktop Commander device currently reports offline (last seen 102 hours ago); no attempt was made to restart, login, register stocks, or otherwise touch the live Adapter.
- Branch remains separate from `main`; current GitHub compare reports 44 commits ahead and zero behind. No PR, merge, Actions, production capture or execution settings changed.

## Checkpoint 5 — source schema preserved and error counters aligned (2026-10-13)
- Commit `93f758c129b4ad09dae3c3dc6f8c24ce4fcf6732` keeps canonical event v0.1 unchanged by removing the added `bridge_diagnostics` field; known ingress/upstream source path is now exposed only from the bridge diagnostics method.
- The bridge records cursor initialization and poll failures in `errors`/ `last_error`; background polling avoids double-counting.
- Tests now expect fail-closed errors to return 0 accepted and retain cursor for normalization/runtime failures, and expect direct polling errors to be observable.
- Local tests have not been rerun after these updates. PC connection currently offline; do not describe them as passing.


## Checkpoint 6 — sequence-gap detection and poison-event policy (2026-10-13)
- `OpenApiStockConsumerBridge` now treats any forward sequence jump on the dedicated stock stream as `RESET_REQUIRED`, even if the Adapter response omits an overflow flag.
- Malformed event normalization and unexpected `ConsumerRuntime.ingest_event` exceptions latch a blocked event while preserving the cursor. The bridge does not automatically replay a known poison event every poll or progress silently past it. Diagnostics show `blocked_event`, `blocked_sequence`, `last_error`, and stream continuity.
- `retry_blocked_event()` explicitly releases the block after operator review; it does not clear a prior continuity reset. A formal reset/resynchronization rule remains a separate design decision.
- Unit tests now include a sequence gap without the overflow flag plus non-hot-loop blocked event behavior. They have not yet been run against the latest code; the PC agent is currently offline.
- The FID audit now correlates the official Kiwoom manual with the repository's prior 2026-09-28 0B/0D direct-runtime evidence. Existing runtime proof is historical and must not be treated as validation of the new Windows OCX Adapter.
