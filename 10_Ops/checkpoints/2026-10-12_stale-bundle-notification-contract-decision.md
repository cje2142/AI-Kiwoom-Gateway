# Stale Bundle Notification Contract Decision — 2026-10-12

## Decision for this PR
For the Consumer bundle topic, publish the current bundle whenever an ingest changes observable diagnostic state or `generation`, including rejected/stale non-BLOCK events. This notification is a view of the latest bundle diagnostics, not proof that a new market snapshot was accepted.

## Required invariants
1. A stale/rejected event must not replace the last accepted market or sector snapshot.
2. `snapshot_generation` must not advance for a stale/rejected event.
3. `generation` and the observed quality row may change because the runtime records the observation.
4. Subscribers receive the current bundle after that observable diagnostic change, regardless of stale `ACCEPT` or `BLOCK`.
5. Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.

## Rationale
The bundle payload exposes both `generation` (observable bundle/diagnostic changes) and `snapshot_generation` (accepted snapshot changes). Notifying subscribers on a diagnostic-only change lets consumers distinguish a new observation from a new accepted snapshot without requiring polling. Existing `SnapshotHub` queues have maxsize 1 and replace the queued value with the latest bundle, so publishing coalesces to current state rather than building an unbounded backlog.

If consumers later require bundle notifications to mean accepted snapshot changes only, diagnostics should be exposed through a distinct topic or generation instead of silently leaving bundle subscribers unaware of changes visible through `bundle()`.

## Implementation
- In both market and sector stale-order guards, call `_publish_bundle(asset=asset, symbol=symbol)` before returning `False`.
- The stale guards do not replace accepted snapshot state or increment `snapshot_generation`.
- The eight synthetic cases cover market `PROGRAM_FLOW` / sector `SECTOR_INDEX`, stale `ACCEPT` / `BLOCK`, and older timestamp / equal timestamp with decreasing sequence.
- Each case expects a bundle notification with updated diagnostics while preserving the accepted snapshot and its generation.
- The dedicated workflow runs the full `08_Tests/integration` suite plus the separate interleaving regression workflow.

## Validation evidence
- Runtime, updated contract tests, and expanded workflow were validated on PR #6 commit `bb562bbf75f0dec1686f0127d4edbcbf3236e6d4`.
- [Consumer Integration Regression run #38194889155](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38194889155): **25 passed, 1 warning in 0.74s** (Ubuntu / Python 3.12.15).
- [Consumer Bundle Interleaving Regression run #38194889154](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38194889154): **1 passed in 0.02s**.
- The single integration warning is the existing Starlette/httpx TestClient deprecation; it did not fail the job. GitHub Actions also reports upstream Node.js 20 deprecation warnings.
- These are Ubuntu/Python 3.12 CI results. Windows full suite and live OCX/Gateway runtime validation have not been performed for this branch.
- This checkpoint update itself is documentation-only; runtime/test/workflow code is unchanged from the tested commit above.

## Safety and review boundary
- Source-level contract decision, not evidence of a live incident.
- No live Gateway/Adapter, live market feed, order path, main write, deployment, host/scheduler/ACL changes, restart/relogin, or signing.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- The implementation remains in a draft PR and unmerged pending review.
