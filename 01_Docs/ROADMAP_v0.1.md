# Roadmap v0.1

Current checkpoint: 2026-09-28 / Phase 7 required Production runtime validation COMPLETE / v0.1 CONTRACT FROZEN / full regression baseline 185 PASS.

## Phase 0 — Architecture lock
Status: COMPLETE / FROZEN FOR v0.1

- repository boundary defined
- common event envelope harmonized
- data-quality states defined
- Windows adapter boundary defined
- consumer/master integration contract defined

## Phase 1 — Field registry
Status: IMPLEMENTED / REQUIRED v0.1 RUNTIME PATHS VALIDATED

- verified Kiwoom REST fields recorded
- verified OpenAPI+ fields recorded
- unit/sign/timestamp/sampling metadata required
- CORE / CONTEXT / RESEARCH classification supported
- representative sector-path validation scope recorded explicitly
- no strategy weights in Gateway

## Phase 2 — Core collector prototype
Status: COMPLETE FOR v0.1 READ-ONLY PATH

- Kiwoom REST read-only collector implemented
- normalized schema output implemented
- SQLite metadata/state implemented
- replayable Raw capture and frozen regression implemented
- default endpoint registry remains disabled

## Phase 3 — Windows OpenAPI+ bridge
Status: COMPLETE FOR v0.1 READ-ONLY FUTURES PATH

- login/adapter boundary implemented
- synchronous STA entrypoint verified
- futures trade/orderbook bridge implemented
- reconnect / duplicate / gap handling implemented
- shared local persistence and normalization implemented
- Production OCX market-time validation COMPLETE
- execution remains disabled

## Phase 4 — Data Quality Gate
Status: COMPLETE FOR REQUIRED v0.1 RUNTIME PATHS

- missing/stale/invalid handling implemented
- timestamp/freshness checks implemented
- source consistency checks implemented
- validation logs and replay checks implemented
- invalid future-source-time samples are rejected from promotion
- explicit DIRECT_RUNTIME promotion review completed for required paths
- automatic promotion remains disabled

## Phase 5 — Feature layer
Status: IMPLEMENTED / RESEARCH-ONLY WHERE NOT INDEPENDENTLY PROMOTED

- OFI
- Trade Imbalance
- Microprice
- flow features
- futures context
- sector relative strength
- feature-versioned research outputs
- no strategy/signal promotion from Gateway

Prospective feature-performance validation is post-freeze hardening and is not a blocker for the read-only data contract.

## Phase 6 — Consumer integration
Status: COMPLETE FOR v0.1 READ-ONLY CONTRACT

- AI Market Master process adapter verified
- AI Trading Master process adapter verified
- Consumer Bundle lock / strict JSON process contract verified
- Market Snapshot Production replay READY
- representative Sector Snapshot Production replay READY
- READY/DEGRADED input can return ENGINE_INPUT_READY
- HOLD input returns DATA_BLOCKED
- Master strategy/trade decisions remain under each Master's own authority

## Phase 7 — Validation
Status: COMPLETE FOR REQUIRED v0.1 PRODUCTION RUNTIME GATES

Completed:
- offline regression and replay
- localhost Consumer API smoke
- Paper / Shadow Runtime Batch 1-2
- actual Market + Trading Master process integration
- shadow hash-chain audit
- execution boundary verification
- Phase 7 DIRECT_RUNTIME local preflight and safety checks
- ka90005 Production freshness/progression
- ka10063 Production 800-row replay
- realtime 0B/0D Production validation
- OpenAPI+ futures Production validation
- Market Snapshot Production validation
- representative Sector Snapshot Production validation

Post-freeze operational hardening:
- longer shadow operation
- latency/error statistics
- prospective feature validation
- expansion to newly introduced provider fields/codes as needed

## v0.1 Contract Freeze
Status: COMPLETE / FROZEN 2026-09-28

Freeze evidence:
- schema/runtime consistency tests: PASS
- Production Market/Sector snapshot schema validation: 8/8 PASS
- stale active pre-runtime documentation corrected
- Quality Report contract aligned with current DQ outputs
- full regression: 185 PASS
- execution boundary unchanged: DISABLED / NOT AUTHORIZED

Post-freeze changes follow the compatibility/versioning rules in `DATA_CONTRACT_v0.1.md`.

## Phase 8 — Execution review
Status: LOCKED / NOT AUTHORIZED

Execution/order capability is outside the read-only v0.1 contract.
Any future order capability requires explicit authorization plus independent risk,
execution, account-safety and broker-order validation.

## 2026-09-30 Architecture/Maturity Clarification

The v0.1 Gateway contract and Master process adapters are complete, but this must not be read as completion of the downstream Master applications. `Consumer integration COMPLETE` refers to Gateway-side schema/process/readiness interoperability only.

Current next-order architecture is fixed as:

1. Gateway local read-only operations remain stable/frozen.
2. Market Master completes required data coverage and external/alternative-data context/fallback work outside the Gateway boundary.
3. Trading Master continues application/strategy development against the frozen consumer contract.
4. Local three-system integration validation follows.
5. Remaining real-world operational evidence gates are completed.
6. Supabase/mobile read-only provisioning is performed last.

See `MASTER_DATA_BOUNDARY_v0.1.md`.
