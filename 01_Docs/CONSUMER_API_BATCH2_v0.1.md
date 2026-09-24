# Consumer API Batch 2 v0.1

Date: 2026-09-24  
Status: IMPLEMENTED / REGRESSION PENDING

## Added

- machine-readable `GET /v1/capabilities`
- unified `GET /v1/bundle/{asset}/{symbol}`
- quality-aware `WS /v1/ws/bundle/{asset}/{symbol}`
- READY / DEGRADED / HOLD data-readiness evaluation
- per-symbol generation and snapshot_generation
- immediate bundle broadcast for BLOCK quality changes

## Important behavior

A BLOCK event does not overwrite the last good compact snapshot.

However, the bundle immediately changes to HOLD and generation increments, so a
connected Master cannot mistake an old usable snapshot for current healthy data.

Snapshot-only WebSockets remain available for backward compatibility. The new
bundle WebSocket is the preferred Master integration channel.
