# Consumer Generation / As-of Characterization — 2026-10-12

## Purpose

Record the next test-only slice after the stale-bundle subscriber contract. This checkpoint separates (1) latest-observed diagnostics, (2) accepted snapshot state, and (3) cross-component freshness/as-of claims. It does not claim cross-endpoint atomicity and does not authorize a runtime change beyond the parent Draft PR's narrowly scoped stale-notification fix.

## Current source behavior verified on the stacked branch

- For supported event types, ConsumerRuntime.ingest_event() increments the per-asset/symbol generation and replaces the event-type quality row before the BLOCK gate and before market/sector stale-order checks.
- The quality row currently describes the latest observed event, including a BLOCK or stale event; it is not necessarily the event represented by the accepted snapshot.
- snapshot_generation advances only when a new snapshot is built and committed.
- A stale market/sector event rejected by source-time / store-sequence ordering must not replace the accepted snapshot. Under the parent PR #6 notification contract, the changed diagnostics are published to bundle subscribers while snapshot_generation remains unchanged.
- HTTP endpoints for context, features, quality, and bundle are separately requested. The source does not establish one atomic as-of watermark shared by all components.

## Added synthetic assertion

The 8-case stale market/sector subscriber matrix now explicitly checks that the quality row's source_time and store_sequence match the stale observation while the accepted snapshot remains unchanged and snapshot_generation remains at 1. This makes the observed-vs-accepted provenance split explicit instead of asserting only the gate action.

Coverage dimensions remain:
- Market PROGRAM_FLOW and sector SECTOR_INDEX
- stale gate ACCEPT and BLOCK
- older source time with higher sequence, and equal timestamp with decreasing sequence
- subscriber receives the current diagnostic bundle
- stale event does not replace accepted snapshot or advance snapshot_generation
- read_only=true, execution_enabled=false

## Contract implications / unresolved decisions

1. The parent PR #6 contract uses generation as an observable bundle/diagnostic-change counter and snapshot_generation for accepted snapshot commits. Do not silently reinterpret generation as accepted-event-only.
2. If downstream consumers need accepted-event accounting separately, add a separately named counter only after review; do not overload existing generation.
3. Component-level as-of/source-time/store-sequence metadata should be surfaced or documented where available. Do not claim a bundle-wide atomic watermark unless the implementation enforces it.
4. Derived sector refreshes from market-reference changes need their own explicit counter/semantics if they can mutate snapshots independently of a direct sector event.
5. Readiness remains data-readiness only and must not authorize strategy, signing, publishing, deployment, or execution.

## Validation and limits

This branch is synthetic test and checkpoint work only. The exact-head GitHub Actions run must be checked after the stacked Draft PR is opened. No Windows-local full suite or live OCX/Gateway runtime validation is implied by hosted CI.

## Safety

- read_only=true
- execution_enabled=false
- orders_authorized=false
- No live Gateway/Adapter calls, live market data, orders, main writes, merge, deployment, restart/relogin, signing, host/scheduler/ACL changes.
- Keep this stacked PR Draft/Open/Unmerged pending contract review.


## Additional deterministic interleaving evidence

The existing synthetic bundle-interleaving test has been strengthened to assert the exact mismatch, not only its numerical features:

- The outer bundle captures its cached futures snapshot before an interleaved order-book event with store sequence 3 is ingested.
- The returned snapshot still reflects sequence 2 values (best bid 99.0, microprice 100.5).
- The returned features and quality row reflect sequence 3 (microprice 110.8, order-book source time 2026-09-24T10:00:03+09:00, store_sequence 3).
- The returned generation and snapshot_generation both read as 3, even though the returned cached snapshot was obtained before the final ingestion.

This demonstrates a real in-process mixed-state possibility in the current synchronous bundle assembly under deterministic interleaving. It does not prove a live production incident or imply cross-endpoint atomicity. The public consistency contract must either (a) construct the bundle from a single immutable snapshot/version, or (b) explicitly expose component-level versions and document that the bundle is best-effort/non-atomic. Choosing an implementation requires review because it can change API semantics.

Exact-head CI for the updated PR #7 branch is pending at this checkpoint update. Safety flags and the no-live/no-order boundary remain unchanged.


## Derived sector-reference refresh characterization

A new synthetic case now covers the other source of snapshot changes: after a sector snapshot is created from SECTOR_INDEX sequence 5, an accepted market PROGRAM_FLOW event triggers _refresh_sector_market_reference(). The sector snapshot is rebuilt and published even though no new sector event was ingested.

The test asserts that sector generation and snapshot_generation both advance from 1 to 2, the subscriber receives the refreshed bundle, and the sector quality row remains tied to SECTOR_INDEX sequence 5. Therefore:

- snapshot_generation counts committed snapshot revisions, including a derived revision caused by a market-reference change; it is not simply a count of direct accepted events for that asset.
- generation also advances for this derived sector revision, as well as for observations/diagnostic changes.
- Sector snapshot provenance should distinguish the sector event inputs from the market-reference version used to derive the current sector snapshot. The current contract does not expose a proven shared as-of watermark for those inputs.

This is a synthetic test assertion on current source semantics. Exact-head CI is pending for the expanded matrix; no runtime change is included in this branch.


## CI coverage follow-up — 2026-10-12

The parent PR #6 branch now updates `.github/workflows/stale-bundle-subscriber-contract.yml` at commit `a05e3c651cb37c7f9b85d37c76da7fa3066c3778` to:
- include `test/consumer-generation-asof-contract-2026-10-12` in push triggers;
- include `08_Tests/integration/test_consumer_bundle_interleaving.py` in the pull-request path filter; and
- retain the full `08_Tests/integration` suite as the job command.

This fixes an identified coverage omission for the interleaving test and explicitly enables branch-push runs for this characterization branch. It does not itself prove a workflow ran or that the latest test head passed. The current PR #7 head before this checkpoint update was `ee147db7c6d5c8840872b2e98439dd20b89e9b2f`; its expanded assertions remain unvalidated until a real run reports against the new exact head. Record the actual run ID, SHA, and conclusion in the next checkpoint update; do not infer success from the workflow-file commit alone.

No runtime code changed. Safety remains `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; no live Gateway calls, orders, merge, or deployment.


## Follow-up CI evidence and proposed contract gate — 2026-10-12

### Verified hosted CI (parent PR #6 branch only)

- Consumer Integration Regression [Run #20](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38196373847): **25 passed, 1 existing Starlette/httpx deprecation warning**.
- Consumer Bundle Interleaving Regression [Run #8](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38196373860): **1 passed**.
- Both runs are tied to parent PR #6 workflow commit `a05e3c651cb37c7f9b85d37c76da7fa3066c3778`. They do not validate this PR's added derived-sector refresh assertion or the complete updated branch head.

### Exact-head limitation

Current PR #7 head reported by the PR API is `942ca82b5295db01d9d968ceba215b07d170caf9`. The available commit workflow lookup only returns PR-triggered runs; it returns no run and no combined status for this SHA. Because the workflow includes a push trigger, this connector result cannot prove that no push run exists. Treat PR #7 exact-head validation as **unconfirmed** until an actual run and log can be tied to that SHA.

### Contract design options for review (no runtime decision made)

**Option A — immutable/versioned bundle snapshot.** Capture accepted snapshot, feature output, quality rows, and counters from one coherent version before returning/publishing the bundle. Pros: strongest consumer semantics and avoids the observed cached-snapshot/newer-feature mix. Costs: requires a coordinated state/version design across runtime and derived sector refresh; likely a larger API/runtime change.

**Option B — explicit component provenance with documented best-effort bundle semantics.** Keep current assembly model but expose per-component source time, store sequence/version, and derivation inputs; explicitly state that bundle components are not an atomic as-of view. Pros: smaller and more backward-compatible first step. Costs: consumers must detect/handle mismatches; metadata must be trustworthy and complete.

**Proposed review sequence:** do not implement either option yet. First get exact-head tests for the mixed-state and derived-sector cases. Then specify acceptance tests for (1) bundle snapshot/features/quality all refer to one version or visibly declare distinct versions, (2) market-driven sector refresh identifies both sector-event and market-reference versions, (3) diagnostic-only stale events change observed generation but not accepted snapshot generation, (4) readiness never infers accepted freshness from latest-observed quality, and (5) HTTP/websocket consumers share the same documented semantics. Choose A if the product requirement is coherent single-as-of bundles; choose B only if best-effort mixed-state output is explicitly acceptable to all consumers.

No runtime code changed. Safety remains `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; all PRs stay Draft/Open/Unmerged.


## Consumer bundle as-of contract proposal — 2026-10-12

Review-only proposal added at commit `09281ae3f6435bc4dcc312efaba9cba64aa2e0a3`:
[Consumer Bundle As-of Contract Proposal](../design/2026-10-12-consumer-bundle-asof-contract-proposal.md).

The proposal:
- records the current non-atomic bundle assembly and the distinction between latest-observed quality and accepted snapshot provenance;
- defines `generation`, `snapshot_generation`, observed/accepted/derived provenance, proposed `bundle_version`, and `as_of` without overloading current counters;
- compares Option A (immutable/versioned coherent bundle) with Option B (component provenance + explicit best-effort semantics);
- recommends Option A as the target for decision-grade consumers while keeping v0.1 explicitly best-effort, subject to downstream review and compatibility approval;
- defines seven synthetic acceptance gates, including interleaving, stale/BLOCK observations, derived sector market-reference provenance, readiness/freshness separation, HTTP/WebSocket parity, immutability, and monotonicity/failure paths.

No runtime code changed. The proposal is not an implementation approval. The current branch head has advanced and exact-head CI must be rechecked against the resulting SHA before any claim that CI covers this proposal commit. Safety remains `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; Futures Shadow remains `DATA_BLOCKED`.


## Derived-sector refresh assertion hardening — 2026-10-12

The existing derived-sector refresh case previously proved that a market event caused a sector bundle notification and advanced sector counters, but it did not prove that market-reference-dependent snapshot content actually changed. The test now uses a synthetic `MARKET_INDEX_BREADTH` event with `change_pct=1.5` after a sector event with `change_pct=2.0`, and asserts:
- before the market-index reference exists, relative strength and market change percentage are null;
- after the reference event, derived sector relative strength is exactly 0.5 percentage points and market change percentage is 1.5;
- market-reference component status becomes AVAILABLE;
- sector `generation` and `snapshot_generation` both advance to 2;
- sector quality provenance remains tied to the original `SECTOR_INDEX` event at store sequence 5;
- exactly one updated sector bundle notification is queued.

This makes the test fail if the refresh only increments counters/re-publishes an unchanged sector snapshot. The change is synthetic test-only; production runtime code is unchanged.

The new test commit is `142b78a71322a80fbebce207aabeb66d0c6d79d3`. The available GitHub connector workflow/status lookup returned no run/status records for this exact SHA at the time of this checkpoint. Therefore exact-head CI remains unverified; do not infer success from prior runs. Recheck the PR-triggered run and inspect its test result before treating this slice as validated.


## Post-proposal exact-head CI — 2026-10-12

The proposal and checkpoint-link commit `356f750e5345932b5dc09493026db416a903f4a6` has now been validated on its exact SHA:
- [Consumer Integration Regression Run #28](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38197504318): **26 passed, 1 existing Starlette/httpx deprecation warning in 0.52s**.
- [Consumer Bundle Interleaving Regression Run #12](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38197504435): **1 passed in 0.04s**.
- Both push-triggered runs identify the same exact head SHA `356f750e5345932b5dc09493026db416a903f4a6`.

This validates the test suite and workflow coverage on that exact proposal/checkpoint head. It does not prove the proposed Option A implementation, atomicity in runtime, Windows-local behavior, or live OCX/Gateway correctness. This checkpoint-only follow-up records evidence; it does not change runtime code or select an implementation.


## Cross-project counter contract conflict — 2026-10-12

Reviewing the existing Futures-Trading-Master backup plan exposed a semantic conflict:
- The Futures plan proposes `generation` as accepted-only.
- Current Gateway branch source and PR #7 characterization use `generation` as an observable-change counter that can advance on BLOCK/stale diagnostics.
- `snapshot_generation` counts committed snapshot revisions, including derived sector refreshes.

This is not safe to reconcile by silently changing the existing field. The proposal now recommends preserving the v0.1 `generation` meaning and introducing a separate accepted-event counter only if downstream requirements justify it. The Futures test plan must be treated as a proposal, not implementation instruction, until a cross-project decision is recorded.

The previous proposal/checkpoint head `35a5be8745a1b7dfa2c1b05b15bb0341937509f5` passed exact-head CI:
- [Run #28](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38197504318): 26 passed, one existing deprecation warning.
- [Run #12](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38197504435): 1 passed.
The proposal was subsequently amended to record this cross-project conflict. Exact-head CI for the new branch head must be checked separately.

No runtime change or counter semantic change has been made. Safety remains `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; Shadow remains `DATA_BLOCKED`.


## Downstream consumer readiness differences — 2026-10-12

The review-only proposal was extended to record the observed adapter contract differences:
- Futures-Trading-Master's Shadow adapter keeps all v0.1 bundles `DATA_BLOCKED`, including Gateway READY, until independent realtime freshness/provenance is verified.
- AI-Market-Master 3.2's adapter returns `ENGINE_INPUT_READY` for Gateway `READY` or `DEGRADED`, while still declaring that the Dashboard and strategy did not execute.
- The inspected adapters do not validate Gateway generation counters or bundle/component as-of provenance.

These behaviors have different stated scopes, so they are not labelled a defect here. They do mean transport readiness, bundle consistency, authenticated freshness, and consumer input eligibility must remain distinct contract dimensions. No downstream adapter or Gateway runtime code was changed.

Proposal update commit: `95c007c40ea72393c16cda82f11a5980868477af`. Exact-head CI for this new proposal/checkpoint head must be verified independently.
