# Consumer Snapshot/Feature Alignment — Source Audit
Date: 2026-10-12 (KST)
Status: READ-ONLY SOURCE REVIEW; NO IMPLEMENTATION CHANGE

## Scope
Reviewed Gateway main source files:
- `04_Core/src/ai_kiwoom_gateway/consumer/runtime.py`
- `04_Core/src/ai_kiwoom_gateway/snapshot/builders.py`
- `04_Core/src/ai_kiwoom_gateway/features/engine.py`
- `01_Docs/CONSUMER_API_BATCH2_v0.1.md`
- `02_Schemas/consumer_bundle_v0.1.json`

## Source observations
1. `ConsumerRuntime.bundle()` reads the cached snapshot through `current_payload()`, then obtains quality and feature values through `quality_state()` / `feature_snapshot()`.
2. `build_futures_context()` creates and caches a context snapshot during accepted-event ingestion. Its quote/position/microstructure fields reflect the feature values used at that build time.
3. `FeatureEngine.feature_snapshot()` reads the current mutable per-symbol feature state and the latest accepted orderbook event. It returns research features, including OFI, top-book imbalance, microprice, trade imbalance, OI delta, and continuity.
4. Bundle schema v0.1 includes `generation` and `snapshot_generation`, but the reviewed schema does not define per-component event-generation IDs or an explicit atomic snapshot token.
5. Consumer API Batch 2 documents the bundle as a unified quality-aware response and documents generation/snapshot_generation, but the reviewed text does not explicitly promise that cached snapshot fields and dynamically read feature fields are generation-aligned atomically.

## Interpretation
- The 2026-10-12 user-supplied live sample showed different OFI/top-book imbalance/microprice between the cached bundle snapshot and later quality/context/features reads.
- Sequential endpoint calls during a live stream can naturally observe different event times.
- Independently, the source structure means a bundle response combines a cached snapshot with feature/quality values read at request time. Concurrent event ingestion may therefore be a plausible cause of within-bundle skew; this is a code-level risk to test, not yet a proven production defect.
- No claim is made that atomic consistency is part of the current v0.1 contract; no explicit promise was found in the reviewed docs/schema.

## Recommended next validation
1. Add deterministic synthetic tests that interleave event ingestion and bundle reads, asserting the intended contract.
2. Decide explicitly whether v0.1 promises (a) a single generation-aligned snapshot, or (b) independently as-of fields with timestamps/lineage.
3. If atomic alignment is required, design a single immutable snapshot envelope with component generation/sequence metadata and validate mismatches; do not invent a freshness threshold.
4. If independent as-of semantics are intended, document the semantics and include component-level timestamps/lineage where available.
5. Keep changes on a review branch; do not touch main or change runtime configuration.

## Safety boundary
Read-only source audit only. No local runtime requests, Gateway/Adapter restart, configuration/ACL/scheduler changes, trading, signing, publishing, deployment, or strategy changes were performed. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, and all production/signing/publishing/execution authorization flags as false. Issues #2 and #3 and draft PRs remain open.
