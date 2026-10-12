# Stale Market/Sector Bundle Notification Contract Review — 2026-10-12

## Scope and evidence
This is a source-level review of the synthetic Consumer runtime, not a live incident report. Reviewed:
- `04_Core/src/ai_kiwoom_gateway/consumer/runtime.py`
- `04_Core/src/ai_kiwoom_gateway/consumer/hub.py`
- `08_Tests/unit/consumer/test_market_runtime.py`

No live Gateway calls, host commands, runtime edits, restart/relogin, order paths, or production-data queries were performed.

## Observed implementation
For market events (`PROGRAM_FLOW` and related `_MARKET_EVENTS`) and sector events (`SECTOR_INDEX` and related `_SECTOR_EVENTS`), the runtime increments the asset generation and updates the observed quality row before the stale timestamp/lineage check.

- A stale non-BLOCK event returns `False` before `_publish_bundle(...)`.
- A BLOCK event publishes the bundle before returning `False`, even if its source-time/lineage is stale.
- Neither stale path replaces the accepted market/sector snapshot or advances `snapshot_generation`.
- Therefore the in-memory `bundle()` read can expose a newer generation/quality observation while an existing `SnapshotHub.subscribe()` subscriber receives no corresponding notification for stale non-BLOCK, but does receive a notification for BLOCK.

This is a code-path observation only. It is not evidence of a live incident.

## Proposed contract for review
Recommended contract: **if ingest changes externally observable bundle diagnostics (generation or quality row), publish the updated bundle notification regardless of whether the event is accepted into the snapshot.** A stale event must not replace the accepted snapshot or advance `snapshot_generation`. The gate action/readiness state remains fail-closed; notification itself is diagnostic, not acceptance or authorization.

This removes the current stale non-BLOCK versus BLOCK notification asymmetry. If the project instead intends notifications to represent accepted-snapshot changes only, then diagnostics need a separate topic or generation so consumers are not left with contradictory read-vs-notification semantics.

## Required synthetic validation before any runtime change
- Subscribe to bundle topics with `SnapshotHub.subscribe()` for both `market:KOSPI` and `sector:KOSPI-013`.
- Establish an accepted snapshot and drain the initial notification.
- Send stale `ACCEPT` and stale `BLOCK` events (including equal timestamp/decreasing store sequence).
- Assert stale events do not replace snapshots or advance `snapshot_generation`.
- Under the proposed contract, assert each changed diagnostic bundle is published to the subscriber and matches direct `bundle()` state.
- Run targeted tests and the relevant full CI suite on the exact resulting head.

## Safety boundary
Test/docs only at this stage. Do not implement runtime behavior until the contract is reviewed. Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`. No `main` writes, merge, deployment, Gateway restart/relogin, host/scheduler/ACL changes, signing, publishing, or order execution.
