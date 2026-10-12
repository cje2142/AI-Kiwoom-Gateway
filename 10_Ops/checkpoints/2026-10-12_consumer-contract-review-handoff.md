# Consumer Contract Review / Cross-Project Handoff — 2026-10-12

## Scope

Independent source/test review of the stacked Consumer consistency work in Gateway PR #6 and PR #7, with a handoff to Futures Trading Master PR #23. This checkpoint records verified evidence and unresolved contract choices; it does not authorize runtime redesign or merge.

## Evidence reviewed

- PR #6 branch: `fix/stale-bundle-subscriber-notifications-2026-10-12`.
- PR #7 branch: `test/consumer-generation-asof-contract-2026-10-12`.
- `08_Tests/integration/test_stale_bundle_subscriber_contract.py`: synthetic market `PROGRAM_FLOW` and sector `SECTOR_INDEX` cases across stale ACCEPT/BLOCK and both timestamp/sequence ordering cases. Assertions distinguish latest-observed quality from the retained accepted snapshot, require a subscriber notification, and keep `snapshot_generation` unchanged.
- `08_Tests/integration/test_consumer_bundle_interleaving.py`: deterministic interleaving injects an accepted order-book event while the outer bundle is being assembled. The returned cached snapshot remains at sequence-2 values while feature/quality state and counters reflect sequence 3. This is direct synthetic evidence that `bundle()` is not a single immutable as-of view under interleaving.
- `04_Core/src/ai_kiwoom_gateway/consumer/runtime.py`: `bundle()` reads the current payload, then quality/features and counters; these reads are not protected by a shared immutable version/watermark. Derived sector refreshes can also advance sector generations when the market reference changes.

## Review conclusions

1. Keep `generation` as the observable bundle/diagnostic change counter and `snapshot_generation` as the committed snapshot revision counter. Do not infer acceptance from a notification alone.
2. Latest-observed quality provenance can legitimately describe a rejected/stale observation while the accepted snapshot remains older. Consumers must not treat those as one event without comparing source-time/store-sequence provenance.
3. The current v0.1 bundle is best-effort/non-atomic. Before claiming a bundle-wide as-of guarantee, choose and review one of two explicit designs:
   - construct the complete response from a single immutable version/snapshot; or
   - expose component-level version/source-time/store-sequence provenance and document best-effort consistency.
4. Derived sector refreshes require explicit counter semantics because a market-reference update can rebuild a sector snapshot without a new direct sector event.
5. This review does not change runtime semantics. A consistency redesign should be a separately scoped PR with acceptance criteria and deterministic race tests.
6. Cross-project decision draft is now recorded at `10_Ops/design/2026-10-12-cross-project-consumer-contract-decision-draft.md`. Futures backup has the corresponding draft and its existing accepted-event-only generation plan now explicitly labels that interpretation as proposal-only.

## Validation evidence

- PR #6 hosted workflows at `a05e3c651cb37c7f9b85d37c76da7fa3066c3778`: Consumer Integration Regression and Consumer Bundle Interleaving Regression completed successfully (historical exact-head evidence).
- PR #7 latest head observed during this review: `90cec8c05fffe190f0f388c82530c7d316677980`. The available commit-workflow lookup returned no PR-triggered runs, and combined status returned no statuses. Therefore exact-head CI is **UNVERIFIED**, not failed and not passed. Historical runs for earlier SHAs do not validate this head.
- Futures PR #23 exact backup/test-plan head `cbf651722d35550f94dfcd61f6821890595690cf`: [Python CI Run #1352](https://github.com/cje2142/AI-Futures-Trading-Master/actions/runs/38205739001) completed successfully; logs show **619 passed in 0.81s** and the Windows-host-preflight job completed successfully. This is hosted CI/preflight, not live Gateway or local Windows filesystem/ACL validation.
- PR #6 exact-head Windows isolated validation previously recorded: Adapter build succeeded with 0 warnings / 0 errors; `08_Tests`: 367 passed, 1 existing Starlette/httpx deprecation warning, 0 failures; clean detached worktree. No Adapter executable launch, OCX login, live Gateway/API, live data, or order path.

## Safety invariants

- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Futures Shadow remains `DATA_BLOCKED`.
- Synthetic tests and hosted CI only. No main writes, merge, deployment, live Gateway/Adapter calls, live market data, signing, order placement, restart/relogin, or host/scheduler/ACL changes.

## Next bounded work unit

1. Obtain a verifiable CI run tied to exact PR #7 head `90cec8c05fffe190f0f388c82530c7d316677980`; inspect run SHA and test logs, not just the workflow title.
2. Review the contract draft with downstream owners: coherent immutable/versioned bundle versus explicitly best-effort component provenance; also confirm the intended AI-Market-Master DEGRADED research policy.
3. Only after the decision is recorded, implement the selected synthetic acceptance matrix on a separate test-only branch. Do not change runtime code or consumer adapters as part of this unresolved review.
4. Keep PR #6, PR #7, and Futures PR #23 Draft/Open/Unmerged pending review.
