# Consumer Contract Review / Cross-Project Handoff — 2026-10-12

## Scope
Independent source/test review of the stacked Consumer consistency work in Gateway PR #6 and PR #7, with a handoff to Futures Trading Master PR #23. This checkpoint records verified evidence and unresolved contract choices; it does not authorize runtime redesign or merge.

## Evidence reviewed
- PR #6 branch: `fix/stale-bundle-subscriber-notifications-2026-10-12`.
- PR #7 branch: `test/consumer-generation-asof-contract-2026-10-12`.
- `08_Tests/integration/test_stale_bundle_subscriber_contract.py`: synthetic market `PROGRAM_FLOW` and sector `SECTOR_INDEX` cases across stale ACCEPT/BLOCK and both timestamp/sequence ordering cases. The assertions distinguish latest-observed quality from the retained accepted snapshot, require a subscriber notification, and keep `snapshot_generation` unchanged.
- `08_Tests/integration/test_consumer_bundle_interleaving.py`: deterministic interleaving injects an accepted order-book event while the outer bundle is being assembled. The returned cached snapshot remains at sequence-2 values while feature/quality state and counters reflect sequence 3. This is direct synthetic evidence that `bundle()` is not a single immutable as-of view under interleaving.
- `04_Core/src/ai_kiwoom_gateway/consumer/runtime.py`: `bundle()` reads the current payload, then quality/features and counters; these reads are not protected by a shared immutable version/watermark. Derived sector refreshes can also advance sector generations when the market reference changes.

## Review conclusions
1. Keep `generation` as the observable bundle/diagnostic change counter and `snapshot_generation` as the committed snapshot revision counter. Do not infer acceptance from a notification alone.
2. Latest-observed quality provenance can legitimately describe a rejected/stale observation while the accepted snapshot remains older. Consumers must not treat those as one event without comparing source-time/store-sequence provenance.
3. The current bundle is best-effort/non-atomic. Before claiming a bundle-wide as-of guarantee, choose and review one of two explicit designs:
   - construct the complete response from a single immutable version/snapshot; or
   - expose component-level version/source-time/store-sequence provenance and document best-effort consistency.
4. Derived sector refreshes require explicit counter semantics because a market-reference update can rebuild a sector snapshot without a new direct sector event.
5. This review does not change runtime semantics. A consistency redesign should be a separately scoped PR with acceptance criteria and deterministic race tests.

## Validation evidence currently recorded
- PR #6 exact-head Windows isolated validation: Adapter build succeeded with 0 warnings / 0 errors; `08_Tests`: 367 passed, 1 existing Starlette/httpx deprecation warning, 0 failures; clean detached worktree. No Adapter executable launch, OCX login, live Gateway/API, live data, or order path.
- PR #6 exact-head hosted workflows at `a05e3c651cb37c7f9b85d37c76da7fa3066c3778`: Consumer Integration Regression and Consumer Bundle Interleaving Regression both completed successfully.
- PR #7 exact-head hosted CI must be verified against the new commit produced by this checkpoint. Earlier successful runs do not validate later test/workflow changes.
- Futures Trading Master PR #23 remains Draft/Open/Unmerged; its Shadow adapter remains `DATA_BLOCKED`. Latest recorded Python CI evidence is run #1322 for commit `85e4f9fd93f1e21c54e0b165359c8f9476e34dd2`; this does not authorize a live adapter or order path.

## Safety invariants
- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Shadow remains `DATA_BLOCKED`.
- Synthetic tests and hosted CI only. No main writes, merge, deployment, live Gateway/Adapter calls, live market data, signing, order placement, restart/relogin, or host/scheduler/ACL changes.

## Next bounded work unit
1. Verify hosted CI for the exact PR #7 head after this checkpoint commit.
2. Run a source-level review of derived-sector refresh ordering and add/confirm a deterministic regression test for generation and notification semantics.
3. Draft an API contract proposal for immutable as-of bundles versus component-level provenance; do not implement until the choice is reviewed.
4. Keep PR #6, PR #7, and Futures PR #23 Draft/Open/Unmerged pending review.
