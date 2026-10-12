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
- Each case now expects a bundle notification with updated diagnostics while preserving the accepted snapshot and its generation.

## Validation evidence on exact PR head
- PR #6 head commit: `cacc88252c8d6898fed4cba0a3a6563311e0ae87`.
- [Consumer Integration Regression run #38194829881](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38194829881): **25 passed, 1 warning in 0.42s**.
- [Consumer Bundle Interleaving Regression run #38194829866](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38194829866): **1 passed in 0.03s**.
- The single integration warning is the existing Starlette/httpx TestClient deprecation; it did not fail the job. GitHub Actions also reports upstream Node.js 20 deprecation warnings.
- These are Ubuntu/Python 3.12 CI results. Windows full suite and live OCX/Gateway runtime validation have not been performed for this branch.

## Safety and review boundary
- Source-level contract decision, not evidence of a live incident.
- No live Gateway/Adapter, live market feed, order path, main write, deployment, host/scheduler/ACL changes, restart/relogin, or signing.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- The implementation remains in a draft PR and unmerged pending review.
