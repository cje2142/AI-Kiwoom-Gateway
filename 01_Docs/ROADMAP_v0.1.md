# Roadmap v0.1

## Phase 0 — Architecture lock
Status: IN PROGRESS

- define repository boundary
- define common event envelope
- define data-quality states
- define Windows adapter boundary
- define consumer contract

## Phase 1 — Field registry
- populate verified Kiwoom REST fields
- populate verified OpenAPI+ fields
- record unit/sign/timestamp/sampling rules
- mark CORE / CONTEXT / RESEARCH candidates
- no strategy weights yet

## Phase 2 — Core collector prototype
- Kiwoom REST read-only collector
- normalized schema output
- SQLite metadata/state
- replayable sample capture

## Phase 3 — Windows OpenAPI+ bridge
- login state
- heartbeat
- futures quote/trade bridge
- reconnect
- duplicate/gap checks
- local WebSocket/HTTP contract

## Phase 4 — Data Quality Gate
- missing/stale detection
- timestamp/latency checks
- source consistency checks
- validation logs

## Phase 5 — Feature layer
- OFI
- Trade Imbalance
- Microprice
- flow features
- futures context
- feature-version registry

## Phase 6 — Consumer integration
- AI Market Master snapshot adapter
- AI Trading Master snapshot/realtime adapter

## Phase 7 — Validation
- replay
- paper/shadow operation
- latency/error statistics
- field-level and feature-level prospective validation

## Phase 8 — Execution review
Only after read-only data path is stable.
Order capability remains disabled until separate risk and execution validation.
