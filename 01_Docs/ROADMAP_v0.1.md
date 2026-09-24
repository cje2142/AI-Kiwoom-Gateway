# Roadmap v0.1

Current checkpoint: 2026-09-24 / Shadow Runtime Batch 2 integration PASS / Phase 7 DIRECT_RUNTIME preflight implemented / full regression 170 PASS.

## Phase 0 — Architecture lock
Status: COMPLETE FOR v0.1 / PRE-FREEZE

- repository boundary defined
- common event envelope harmonized
- data-quality states defined
- Windows adapter boundary defined
- consumer/master integration contract defined

## Phase 1 — Field registry
Status: IMPLEMENTED / VERIFIED SUBSET / CONTINUOUS RUNTIME VALIDATION

- verified Kiwoom REST fields recorded
- verified OpenAPI+ fields recorded
- unit/sign/timestamp/sampling metadata required
- CORE / CONTEXT / RESEARCH classification supported
- no strategy weights in Gateway

## Phase 2 — Core collector prototype
Status: COMPLETE FOR v0.1 READ-ONLY PATH

- Kiwoom REST read-only collector implemented
- normalized schema output implemented
- SQLite metadata/state implemented
- replayable Raw capture and frozen regression implemented

## Phase 3 — Windows OpenAPI+ bridge
Status: IMPLEMENTED / MARKET-TIME RUNTIME PENDING

- login/adapter boundary implemented
- futures trade/orderbook bridge implemented
- reconnect / duplicate / gap handling implemented
- shared local persistence and normalization implemented
- actual market-time OCX validation still required

## Phase 4 — Data Quality Gate
Status: IMPLEMENTED / DIRECT_RUNTIME PROMOTION PENDING

- missing/stale/invalid handling implemented
- timestamp/freshness checks implemented
- source consistency checks implemented
- validation logs and replay checks implemented
- invalid future-source-time samples are rejected from promotion

## Phase 5 — Feature layer
Status: IMPLEMENTED / PROSPECTIVE VALIDATION PENDING

- OFI
- Trade Imbalance
- Microprice
- flow features
- futures context
- feature-versioned research outputs
- no strategy/signal promotion from Gateway

## Phase 6 — Consumer integration
Status: COMPLETE FOR SHADOW CONTEXT GATE

- AI Market Master process adapter verified
- AI Trading Master process adapter verified
- Consumer Bundle lock / strict JSON process contract verified
- READY/DEGRADED input can return ENGINE_INPUT_READY
- HOLD input returns DATA_BLOCKED
- Master strategy/trade decisions remain under each Master's own authority

## Phase 7 — Validation
Status: IN PROGRESS

Completed:
- offline regression and replay
- localhost Consumer API smoke
- Paper / Shadow Runtime Batch 1
- actual Market + Trading Master process integration Batch 2
- shadow hash-chain audit
- execution boundary verification
- Phase 7 DIRECT_RUNTIME local preflight runner and safety checks

Next:
- valid KRX market-time REST capture series
- realtime 0B/0D runtime validation
- OpenAPI+ futures market-time runtime validation
- Market/Sector Snapshot DIRECT_RUNTIME review
- longer shadow operation and latency/error statistics
- field-level and feature-level prospective validation
- v0.1 contract freeze review

## Phase 8 — Execution review
Status: LOCKED / NOT AUTHORIZED

Only after the read-only data path is stable and separately validated.
Order capability remains disabled until explicit authorization plus independent
risk and execution validation.
