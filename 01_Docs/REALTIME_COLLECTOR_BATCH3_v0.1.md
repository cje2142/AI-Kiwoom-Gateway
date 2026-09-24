# Realtime 0B/0D Collector Batch 3 v0.1

Status: IMPLEMENTED / OFFLINE REGRESSION PENDING  
Date: 2026-09-24

## Added

- SQLite raw_segment catalog lifecycle
- NDJSON segment rotation by event count
- closed-segment SHA-256
- gateway-global store_sequence integration
- reconnect/resubscribe runner
- RESET_REQUIRED continuity semantics after reconnect
- fake transport error injection for deterministic recovery tests

## Continuity rule

0B/0D still have no verified provider sequence. Reconnect is therefore recorded
as a transport discontinuity and forces sequential features to RESET_REQUIRED.
The collector never fabricates an exchange-level DATA_GAP.

## Storage rule

Every realtime capture receives gateway-global store_sequence before append.
Segment catalog tracks first/last sequence, first/last receive time, event count,
size, hash and lifecycle state.

## Deferred

- time/size rotation thresholds
- crash startup recovery scan
- closed-segment verification/recovery command
- production/demo bounded WebSocket validation tools
