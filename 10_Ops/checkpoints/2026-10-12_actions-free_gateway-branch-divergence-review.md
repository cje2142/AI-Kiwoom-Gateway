# Actions-Free Gateway Branch Divergence Review — 2026-10-12

## Scope and safety
Read-only GitHub metadata/source review. No GitHub Actions started or rerun; no tests executed; no merge/rebase or active-branch writes.
Safety invariants: `read_only=true`, `execution_enabled=false`, `orders_authorized=false`. Gateway remains shared lifecycle owner; downstream projects consume Gateway-owned state.

## Live PR/branch snapshot
- PR #7: open, Draft, unmerged.
- Head: `test/consumer-generation-asof-contract-2026-10-12` at `19c6530177f1e51c1b392134c5a250a8115d7d14`.
- Base: `fix/stale-bundle-subscriber-notifications-2026-10-12` at `cca4268235867a15570cd3941f63ba098bad6058` (PR metadata base SHA).
- GitHub compare: `diverged`, 27 commits ahead, 2 behind; merge base `cca4268235867a15570cd3941f63ba098bad6058`; compare response's base commit `a05e3c651cb37c7f9b85d37c76da7fa3066c3778`.
- Changed paths include both consumer contract workflows, `test_consumer_bundle_interleaving.py`, `test_stale_bundle_subscriber_contract.py`, and new design/checkpoint docs. No rebase or merge attempted.

## Static findings
1. The interleaving test deliberately injects a second accepted orderbook event after the outer bundle has captured its cached snapshot but before it reads newer feature/quality state. Assertions characterize snapshot sequence 2 alongside feature/quality and counters at sequence 3. This demonstrates a mixed-as-of bundle is possible in the tested code path; it is not a runtime test result from this session.
2. The stale-observation matrix covers market and sector events, ACCEPT/BLOCK stale observations, and older timestamp or equal-time/decreasing-sequence cases. It expects the latest observed quality diagnostic and `generation` to advance while accepted snapshot and `snapshot_generation` remain unchanged.
3. The derived-sector-refresh case expects a market-index update to rebuild an existing sector snapshot and increment both counters while sector event lineage remains at the original sector sequence.
4. Workflow files changed on the PR head. Do not push further commits to the active test branch while Actions quota is exhausted.
5. The two commits by which the head is behind remain a reconciliation gate. Compare metadata establishes divergence but does not establish mergeability. Review the two base-only commits and overlapping file changes before proposing a manual resolution. No automatic rebase/merge.

## Contract decision needed
Choose and document one public bundle contract before downstream consumers use it for decision-grade input:
- immutable/versioned coherent bundle with one shared as-of watermark; or
- explicit best-effort per-component versions/provenance and a consumer rule that rejects incoherent mixtures.
Do not reinterpret v0.1 `generation` as accepted-event-only: it is an observable diagnostic/state-change counter. `snapshot_generation` counts committed snapshot revisions, including derived refreshes. If accepted-event counting is required, propose a separate versioned field.

## Validation state
- Static review only; no test execution in this work.
- No current exact-head CI pass/fail established. Prior status arrays being empty are inconclusive.
- PR #7 remains open/Draft/unmerged.


## Read-only exact-head status recheck
- Combined commit status for head `19c6530177f1e51c1b392134c5a250a8115d7d14`: no status entries returned.
- PR-triggered workflow-run lookup for this head: no runs returned by the queried endpoint. This is inconclusive; it does not prove no other workflow type ever ran or that tests passed.
- No Actions were started or rerun.
