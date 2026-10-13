# Stock Continuity Recovery and Snapshot Policy — Proposal (2026-10-13)

## Status

**Design proposal only — not approved for implementation.** This document records a source review and recommends a fail-closed recovery contract. It does not change the frozen canonical event v0.1 contract, runtime behavior, quality weights, execution settings, or production configuration.

Repository: `cje2142/AI-Kiwoom-Gateway`  
Working branch: `test/stock-ingestion-runtime-20261013`  
Prior source-validation evidence: operator-reported 49 passing focused offline tests at local HEAD `92e28febd35a51eed2f948b5b681d1f2bb238b0d`. This is not live OCX/runtime validation.

## 1. Source review findings

### 1.1 Bridge continuity latch
`OpenApiStockConsumerBridge` sets its own `continuity_status` to `RESET_REQUIRED` when the Adapter reports overflow or when a forward sequence gap is observed. An overflow response with no events leaves the latch set and deliberately does not fabricate a trade/quote event. The bridge keeps the latch after delivering events; it has no approved resynchronization/reseed operation yet.

### 1.2 Quality gate and snapshot advancement
The shared realtime quality evaluator adds `SEQUENTIAL_FEATURE_RESET_REQUIRED` as a warning for `RESET_REQUIRED`/`GAP_DETECTED`. When other required fields are valid and the candidate is not too stale, the pending direct-runtime verification plus continuity warning yields `PARTIAL` / `DEGRADED`, not `BLOCK`.

`ConsumerRuntime.ingest_event()` blocks snapshot advancement only for `gate_action == "BLOCK"`. A `DEGRADED` event may still update latest-event state and snapshots. The existing synthetic test explicitly characterizes this behavior after a sequence gap.

### 1.3 Sequential feature state
`FeatureEngine.ingest()` resets sequential accumulators and returns when the event continuity marker is `RESET_REQUIRED` or `GAP_DETECTED`. For a standalone canonical event marked `CONTIGUOUS`, it can set the engine state back to `CONTIGUOUS`. Characterization tests cover that behavior.

In the current stock bridge path, however, the bridge's own reset latch remains set and subsequent events continue to be marked `RESET_REQUIRED`. Thus the standalone FeatureEngine recovery test must not be misread as proof that the bridge can safely recover. A future path that sends `CONTIGUOUS` prematurely could nevertheless clear the feature latch without explicit reseed evidence.

### 1.4 Provenance and live status
- Stock Adapter ingress is local HTTP polling; upstream acquisition is Kiwoom OpenAPI+ OCX.
- The bridge correctly caps source verification at `PENDING_DIRECT_RUNTIME`.
- Core trade/orderbook FID formulas have been matched to the official OpenAPI+ manual; additional trade FIDs still require checking against the installed KOA Studio registry.
- The 49 passing tests are offline synthetic/source regressions. They do not validate live OCX callback semantics, current installed FID values, or production readiness.

## 2. Policy decision A — what clears continuity reset?

### Options
1. **Automatic clear on the next `CONTIGUOUS` event.** Simple, but a continuity label alone is not evidence that the missing interval has been repaired.
2. **Explicit recovery/reseed barrier (recommended).** Keep sequential features reset-required until a separately defined recovery event/operation proves a valid baseline. The barrier must be explicit and auditable; ordinary contiguous events alone cannot clear it.
3. **Operator restart/reinitialize.** Operationally simple but can discard retained data and may affect shared processes. It is not appropriate as an implicit recovery mechanism and is out of scope for this offline change.

### Proposed acceptance criteria
- A gap/overflow immediately invalidates sequential accumulators (trade imbalance, OFI previous-top, futures price/OI deltas).
- The reset latch is sticky until an explicit, tested recovery barrier succeeds.
- Recovery evidence identifies the stream and sequence baseline and records whether retained data was replayed or intentionally skipped.
- Rejected, malformed, stale, or unverified events cannot satisfy the barrier.
- A normal `CONTIGUOUS` marker by itself never proves recovery.
- Canonical v0.1 remains frozen; any new externally visible marker requires a versioned contract review. Prefer internal typed state/control over silently adding a canonical field.

## 3. Policy decision B — may snapshots advance while degraded?

### Options
1. **Allow latest-observation snapshots with explicit degraded status.** This preserves visibility of the latest received market observation, but every consumer must distinguish a latest observation from a continuity-safe sequence-derived feature.
2. **Block all snapshot advancement until recovery.** Strong fail-closed behavior, but the display may remain stale while new observations are arriving; observability must still show the new event and reason for blocking.
3. **Split raw/latest observation from trusted snapshot.** Recommended if the API contract can support it: continue recording the latest received observation and diagnostics, while publishing no trusted sequential feature update until recovery. Do not silently mix the two trust levels.

### Proposed acceptance criteria
- The API must make `RESET_REQUIRED`/degraded status visible; it must not imply that a fresh timestamp means continuity is restored.
- Sequential features derived across a gap remain unavailable/reset until the recovery barrier succeeds.
- The consumer-facing contract states whether a snapshot is latest-observation data or continuity-safe data.
- Tests assert both the published payload and snapshot-generation behavior for `ACCEPT`, `DEGRADED`, and `BLOCK`.
- A `BLOCK` event may update diagnostic/quality state, but must not advance the trusted snapshot generation.

## 4. Required offline tests before any implementation is accepted

1. Overflow with empty event list: reset latch persists, cursor unchanged, no synthetic event.
2. Gap event: sequential features reset; snapshot behavior matches the selected policy.
3. Multiple subsequent ordinary events: reset does not clear without explicit recovery.
4. Explicit recovery barrier: only valid baseline evidence clears reset; invalid/stale/blocked baseline is rejected.
5. Poison event and runtime exception: cursor does not skip the blocked sequence; retry remains explicit.
6. Startup modes: start-at-tip and replay-retained semantics remain explicit; prior overflow is observable.
7. Quality and API snapshots: trusted/degraded/blocked semantics remain unambiguous.
8. Futures regression: no unintended change to futures cursor or feature semantics.
9. Full focused offline regression suite; record exact command, counts, warning, `git diff --check`, clean status, and HEAD.

## 5. Recommendation and approval boundary

Recommend **Decision A option 2** (explicit recovery/reseed barrier) and **Decision B option 3** (separate latest observation from continuity-safe derived state) as the clearest long-term contract. If an API split is too broad for the current milestone, retain current behavior temporarily but label it as an unresolved limitation; do not represent degraded snapshots as continuity-safe.

This is a recommendation, not authorization. Until the policy owner approves the decisions, keep the current implementation and tests unchanged except for documentation/test characterization.

## 6. Safety and scope

- No GitHub Actions.
- No changes to `main`, no merge, no PR state changes.
- No live Adapter/Consumer process control or restart.
- No Kiwoom login, market subscription/capture, or order execution.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- No change to frozen v0.1 contract, data-quality weights, or execution policy.
