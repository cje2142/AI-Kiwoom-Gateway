# Stale Bundle Notification Contract Decision — 2026-10-12

## Decision for review
For the Consumer bundle topic, publish the current bundle whenever an ingest changes observable diagnostic state or `generation`, including rejected/stale non-BLOCK events. This notification is a view of the latest bundle diagnostics, not proof that a new market snapshot was accepted.

## Required invariants
1. A stale/rejected event must not replace the last accepted market or sector snapshot.
2. `snapshot_generation` must not advance for a stale/rejected event.
3. `generation` and the observed quality row may change because the runtime records the observation.
4. Subscribers should receive the current bundle after that observable diagnostic change, regardless of stale `ACCEPT` or `BLOCK`.
5. Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.

## Rationale
The bundle payload already exposes both `generation` (observable bundle/diagnostic changes) and `snapshot_generation` (accepted snapshot changes). Notifying subscribers on a diagnostic-only change lets consumers distinguish a new observation from a new accepted snapshot without requiring polling. Existing `SnapshotHub` queues have maxsize 1 and replace the queued value with the latest bundle, so a publish coalesces to current state rather than building an unbounded backlog.

If consumers later require notifications to mean accepted snapshot changes only, diagnostics should be exposed through a distinct topic or generation instead of silently leaving bundle subscribers unaware of changes visible through `bundle()`.

## Implementation in this PR
- In both market and sector stale-order guards, call `_publish_bundle(asset=asset, symbol=symbol)` before returning `False`.
- No accepted snapshot state or `snapshot_generation` mutation is added to those guards.
- Convert the eight existing synthetic cases (market `PROGRAM_FLOW` / sector `SECTOR_INDEX`, stale `ACCEPT` / `BLOCK`, older timestamp / equal timestamp with decreasing sequence) into contract tests that expect one bundle notification with updated diagnostics and unchanged accepted snapshot generation.

## Validation boundary
- This is a source-level contract decision and isolated PR proposal, not evidence of a live incident.
- Targeted and broader CI must pass before the change can be considered validated.
- No live Gateway/Adapter, live market feed, order path, main write, deployment, host/scheduler/ACL changes, restart/relogin, or signing.
- The implementation remains unmerged until review.
