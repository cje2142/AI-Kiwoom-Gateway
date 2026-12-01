# Stock Realtime Transport Contract and Continuity Recovery Design

Date: 2026-12-01
Status: DESIGN ONLY / NOT IMPLEMENTED / NOT RUNTIME-VALIDATED

## 1. Purpose and non-goals

This document compares the existing production-validated 0B/0D WebSocket lineage with the current OCX callback -> Windows Adapter local HTTP queue -> Consumer bridge path. It defines a fail-closed continuity state model and a safe recovery procedure.

This is a design record only. It does not change canonical v0.1 fields, normalizers, DQ policy, Adapter behavior, Consumer behavior, running processes, subscriptions, database contents, or execution authorization.

Non-goals:
- Claim provider-level sequence completeness. The inspected 0B/0D contract contains no provider source sequence.
- Treat AdapterSequence as a Kiwoom/provider sequence.
- Replay retained events as a substitute for missing events.
- Automatically clear RESET_REQUIRED.
- Promote OCX/HTTP events to DIRECT_RUNTIME based solely on historical WebSocket evidence.
- Add a new polling path, retry loop, persistence layer, or deployment action.

Safety invariants:
- read_only=true
- execution_enabled=false
- orders_authorized=false
- localhost-only Adapter/Consumer HTTP
- no credentials, TR, account operations, orders, or production DB writes
- no Adapter or Consumer restart/deployment in this design task

## 2. Evidence basis

Reviewed source files on main:
- 05_Adapters/kiwoom_openapi_windows/StockRealtimeSpec.cs
- 05_Adapters/kiwoom_openapi_windows/StockRealtimeExtractor.cs
- 05_Adapters/kiwoom_openapi_windows/StockRealtimeEvent.cs
- 05_Adapters/kiwoom_openapi_windows/StockRealtimeEventStore.cs
- 05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs
- 05_Adapters/kiwoom_openapi_windows/OpenApiHostForm.cs
- 04_Core/src/ai_kiwoom_gateway/consumer/openapi_stock_bridge.py
- 04_Core/src/ai_kiwoom_gateway/quality/realtime_common.py
- 09_Validation/REALTIME_0B0D_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md

Important source facts:
1. StockRealtimeSpec maps native RealType 주식체결 to STOCK_TRADE_RAW (0B) and 주식호가잔량 to STOCK_ORDERBOOK_RAW (0D).
2. OpenApiHostForm receives OnReceiveRealData, reads FIDs through GetCommRealData, requests a stock-local sequence, extracts an event and publishes it.
3. StockRealtimeExtractor records AdapterSequence and ReceivedAt=DateTimeOffset.UtcNow. This is Adapter callback processing/receipt time, not a provider sequence or provider timestamp.
4. StockRealtimeEventStore uses a bounded 4096-event FIFO. When full it removes oldest events and advances droppedThroughSequence. QueryAfter exposes oldest/latest sequence and overflow_detected.
5. LocalStatusServer exposes GET-only localhost endpoints for stock status/latest/events. The event query limit is 1..1000.
6. OpenApiStockConsumerBridge consumes AdapterSequence, detects overflow and sequence jumps, blocks on malformed/runtime ingest failures, and keeps RESET_REQUIRED latched. It does not infer recovery from later contiguous polls.
7. The normalizers still emit the frozen historical source_channel/transport values (KIWOOM_REST/WEBSOCKET). Bridge comments explicitly prohibit silently rewriting those fields before a versioned and reviewed contract change.
8. The existing 2026-09-28 Production DIRECT_RUNTIME evidence validates 0B/0D payload/field/sign/freshness semantics and Gateway transport/reconnect continuity for the previously validated WebSocket route. It explicitly does not claim provider sequence completeness and defines gap capability as HEARTBEAT_TRANSPORT_ONLY.
9. The current OCX/HTTP path is not certified by the 2026-09-28 WebSocket evidence. Its source verification must remain PENDING_DIRECT_RUNTIME until direct runtime evidence for this ingress is reviewed.

## 3. Event contract comparison

| Contract dimension | Previously validated WebSocket route | Current OCX -> local HTTP route | Design interpretation |
|---|---|---|---|
| Upstream callback | Existing validated Kiwoom realtime WebSocket path | Kiwoom OpenAPI+ OCX OnReceiveRealData | Distinct ingress lineage |
| Raw event family | 0B / 0D | STOCK_TRADE_RAW / STOCK_ORDERBOOK_RAW mapped to 0B / 0D | Same semantic endpoint labels only |
| Event identity | Historical normalized capture identity | Adapter-generated adapter-stock-{endpoint}-{AdapterSequence} | Do not conflate IDs |
| Provider source sequence | Unavailable | Unavailable | Never fabricate |
| Transport sequence | Gateway transport/reconnect evidence only | Adapter-local monotonically incremented sequence | Different sequence domains |
| Receipt time | Gateway receive timestamp from validated capture | DateTimeOffset.UtcNow in OCX callback extraction | Record as Adapter receipt time, not provider event time |
| Payload capture | Existing WebSocket Raw payload | Requested FIDs read via GetCommRealData and serialized as strings | Validate FID parity and semantics per endpoint |
| Buffering | Existing capture/replay path | Bounded 4096 FIFO in Adapter process | HTTP polling can lose retained history on overflow |
| Overflow evidence | Historical evidence's transport continuity only | droppedThroughSequence and overflow_detected relative to requested cursor | Local queue loss is explicitly detectable only within this queue's retained boundary |
| Continuity claim | Transport/reconnect continuity only | Adapter queue/cursor continuity only | Neither proves provider sequence completeness |
| Source lineage fields | Historical KIWOOM_REST / WEBSOCKET canonical values | Bridge currently reuses frozen normalizer values despite OCX/HTTP ingress | Mismatch must be versioned; do not silently rewrite v0.1 |
| DQ promotion | DIRECT_RUNTIME evidence for legacy route | PENDING_DIRECT_RUNTIME | Legacy evidence does not promote new ingress |
| Persistence | Historical validation artifacts, separately retained | Bridge runtime is in-memory; Adapter FIFO is in-memory | No durable replay or physical DB identity proof |

### 3.1 Shared semantic contract candidate

The following may be compared across transports after exact field mapping:
- endpoint identity: 0B trade and 0D orderbook
- symbol identity and required field presence
- raw FID string preservation
- 0B price-sign interpretation already validated for the documented legacy evidence
- 0D absolute-price book ordering and best bid/ask semantics already validated for the documented legacy evidence
- source-time parsing/freshness semantics, provided the OCX FID sample and timestamp construction are independently validated

The shared semantic candidate is not permission to reuse source lineage, transport identity, continuity proof, or DIRECT_RUNTIME status across paths.

### 3.2 Versioned lineage contract required before promotion

A future reviewed contract should add explicit, non-ambiguous provenance fields rather than overwrite frozen v0.1 semantics. Candidate names for review only:
- source_channel: KIWOOM_OPENAPI_PLUS_OCX
- transport: WINDOWS_ADAPTER_LOCAL_HTTP
- adapter_sequence: integer, scoped to one Adapter stock event stream instance
- adapter_received_at: timezone-aware UTC timestamp
- adapter_instance_id or stream_epoch: stable per process/stream lifetime, if safely available
- provider_source_sequence: null / unavailable; must not be synthesized
- continuity_scope: ADAPTER_QUEUE_AND_CONSUMER_CURSOR_ONLY

Names and schema version are proposals, not an approved contract. Do not add them to production output until schema/version ownership and backward compatibility are reviewed.

## 4. Continuity model

Continuity must be evaluated in separate layers:

A. Provider/source continuity:
- Status: UNPROVEN for both inspected 0B/0D contracts because provider sequence is unavailable.
- No local sequence or HTTP poll cadence can prove every provider event was emitted.

B. Adapter queue continuity:
- Track Adapter process/stream epoch, local sequence, oldest retained, latest retained, and dropped-through boundary.
- A process restart creates a new local sequence domain unless an explicit durable epoch/sequence contract exists.
- overflow_detected or a gap in AdapterSequence means local queue/cursor continuity is broken.

C. Consumer processing continuity:
- Track the last successfully handled AdapterSequence within the same stream epoch.
- Duplicate/out-of-order records must not be re-ingested.
- A forward jump must latch RESET_REQUIRED.
- A malformed event or ambiguous runtime-ingest exception must block automatic advancement because partial side effects may have occurred.
- A deterministic policy rejection may be recorded and cursor advanced only if the existing contract's rejection semantics remain explicit and tested.

D. Sequential feature readiness:
- RESET_REQUIRED blocks sequential features that depend on uninterrupted observations.
- A fresh valid snapshot may initialize a new baseline only after the resynchronization procedure below. It cannot reconstruct missed trades or book transitions.

## 5. State machine

States:
- UNKNOWN: no trustworthy baseline for this stream epoch.
- CONTIGUOUS: no known Adapter-local gap from the accepted baseline to the current cursor; this is not provider completeness.
- RESET_REQUIRED: a known overflow, sequence jump, stream-epoch change, or continuity-breaking reconnect/restart has occurred.
- BLOCKED_EVENT: processing stopped at a poison/ambiguous event. This is an orthogonal processing latch and may coexist with RESET_REQUIRED.
- RESYNC_PENDING: operator-authorized re-baselining procedure is in progress; no sequential feature is ready.

Transitions:
1. Startup without a trusted same-epoch cursor -> UNKNOWN; initial tip-start policy means earlier retained events are intentionally not replayed and must not be described as complete history.
2. UNKNOWN -> CONTIGUOUS only after a bounded read establishes a same-epoch baseline and the selected startup policy explicitly accepts that baseline as a new observation window. Do not infer earlier continuity.
3. CONTIGUOUS -> RESET_REQUIRED on Adapter overflow, AdapterSequence jump, stream epoch change, or known Consumer cursor loss.
4. Any state -> BLOCKED_EVENT when parsing/normalization fails or runtime ingest raises with ambiguous side effects.
5. BLOCKED_EVENT clears only after explicit operator review decides whether the event can be retried, quarantined, or the stream must be re-baselined. No automatic poison-event skip.
6. RESET_REQUIRED -> RESYNC_PENDING only through explicit operator authorization after recording the loss boundary and affected symbol/endpoint.
7. RESYNC_PENDING -> CONTIGUOUS only after a new baseline snapshot is received, validated, tied to the current Adapter stream epoch, and sequential features are reset/reinitialized. The CONTIGUOUS claim applies only from that new baseline forward.
8. If the epoch cannot be established, a baseline is stale/partial, or loss boundaries are ambiguous, remain RESET_REQUIRED.

No transition may label missing events as recovered. Retained FIFO replay can process only retained events; it cannot recover events already dropped or events before bridge startup under tip-start policy.

## 6. Safe resynchronization procedure

This is a future operational procedure, not authorized for execution by this design document.

Preconditions:
- Obtain separate explicit approval for any Consumer lifecycle change or new runtime observation that could poll/mutate in-memory cursors.
- Adapter remains in its existing authorized state; no relogin, reconnect, re-registration or induced disconnect for test purposes.
- No production DB write, REST credential, TR, account action, order path, or strategy execution.
- Confirm the exact source revision and current process/stream epoch using an approved evidence mechanism. Process command line alone is not module identity proof.

Procedure:
1. Freeze sequential feature consumption for affected symbol(s) and endpoint(s) while RESET_REQUIRED is latched.
2. Record Adapter stream epoch if available, previous Consumer cursor, overflow flag, dropped-through sequence, oldest/latest retained sequence, blocked sequence/error, and observation timestamp. If any required value is unavailable, record it as unavailable; do not infer.
3. Determine whether the event failure is a poison/ambiguous event or actual queue/cursor discontinuity. Do not skip a failed event merely to restore flow.
4. If the failure is a deterministic malformed record, preserve it as evidence and require an explicit reviewed quarantine/retry decision. An ingest exception with possible partial side effects requires a conservative new baseline unless idempotency is proven.
5. After approval, acquire a current 0B trade state and 0D orderbook snapshot for each affected symbol using the existing read-only source path. Check symbol, endpoint, required FIDs, source-time quality, freshness, normalization, and cross-endpoint consistency where applicable.
6. Establish the new Adapter stream epoch and baseline sequence. Do not combine sequences from different epochs.
7. Reset/reinitialize sequential calculations (rolling deltas, OFI/CVD-like state, trade/book sequencing, and other path-dependent features) from the new accepted baseline. A current book snapshot can seed book state; it cannot recreate missing trades or previous path-dependent history.
8. Resume only from the baseline forward. Mark prior interval as discontinuous/unknown, preserve RESET_REQUIRED history in the audit record, and do not rewrite historical quality.
9. Review the first bounded post-baseline window for monotonic sequence, no new overflow, valid events, acceptable freshness, and consistent runtime acceptance. This is direct evidence for the new window only.
10. Retain a review record with source revision, Adapter epoch, baseline sequence/time, symbols/endpoints, quality results, and explicit operator decision.

## 7. Acceptance gates for OCX/HTTP direct runtime evidence

All gates are required before the OCX/HTTP route can receive DIRECT_RUNTIME promotion for its own provenance:
1. Exact Adapter and Consumer source revision identities are recorded; process command line alone is insufficient.
2. Current source channel/transport is represented accurately in a versioned contract, without mutating frozen v0.1 lineage semantics.
3. Direct Production read-only samples show both 0B and 0D for the same intended symbol(s), with raw FID strings preserved and required FID completeness recorded.
4. 0B sign and price semantics are independently checked against the documented rule; 0D full-depth ordering and best bid/ask semantics independently checked.
5. Source-time and Adapter-receipt-time meaning, timezone, age, and clock anomalies are assessed. Adapter receipt time must not be mislabeled as provider time.
6. A bounded same-epoch sequence window shows no Adapter queue overflow or Consumer sequence jump during that window.
7. Consumer acceptance/publication is correlated to the same Adapter event identities; counters alone are insufficient.
8. Restart/epoch boundaries are either explicitly observed as reset boundaries or proven irrelevant to the tested window. No artificial production reconnect is required.
9. All evidence remains read-only, no production payload is persisted, and execution/order flags remain disabled.
10. Explicit human review approves promotion. No automatic promotion.

The historical 2026-09-28 WebSocket DIRECT_RUNTIME result may be reused only for the specific semantics it tested. It does not satisfy gates 1-9 for the OCX/HTTP path.

## 8. Required tests before implementation

Offline tests, no live OCX:
- 0B/0D mapping and unsupported RealType rejection.
- AdapterSequence duplicate, out-of-order, jump, and epoch-change handling.
- FIFO boundary: exactly capacity, capacity+1, dropped-through and overflow result.
- Tip-start versus retained replay semantics; no false claim of complete history.
- Empty response with overflow; RESET_REQUIRED remains latched.
- RESET_REQUIRED remains latched across later gap-free polls absent explicit reset.
- Malformed event and runtime exception block cursor advancement and later events.
- Deterministic rejection behavior and counter/cursor audit.
- Baseline acceptance resets sequential state but does not backfill missed trades.
- Source lineage contract validation rejects legacy values being presented as OCX/HTTP provenance.

Direct runtime tests are separately authorized and must be bounded/read-only. Do not run them through GitHub Actions or by restarting the currently running processes as part of this design task.

## 9. Current decision

- Legacy WebSocket 0B/0D semantic evidence: reusable within its documented scope.
- OCX/HTTP ingress provenance: PENDING_DIRECT_RUNTIME.
- Provider-level sequence completeness: UNPROVEN / NOT AVAILABLE.
- Adapter queue and Consumer cursor continuity: locally measurable for a bounded same-epoch window.
- RESET_REQUIRED auto-clear: NOT ALLOWED.
- Replay retained events: not a repair for dropped history.
- Frozen v0.1 source_channel/transport values: unchanged pending a versioned contract review.
- Production implementation/deployment: NOT AUTHORIZED by this document.

## 10. Source references

- StockRealtimeSpec.cs — native event classification and FID set.
- StockRealtimeExtractor.cs — OCX FID extraction and Adapter receipt timestamp.
- StockRealtimeEvent.cs — Adapter event envelope.
- StockRealtimeEventStore.cs — 4096-event FIFO, sequence, drop boundary and query.
- LocalStatusServer.cs — GET-only local HTTP routes.
- OpenApiHostForm.cs — OCX callback and publication path.
- openapi_stock_bridge.py — cursor, overflow, sequence gap, blocking and latched continuity behavior.
- realtime_common.py — DQ caps for source verification and continuity.
- REALTIME_0B0D_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md — legacy WebSocket evidence and explicit provider-sequence limitation.
