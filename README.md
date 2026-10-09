# AI Kiwoom Gateway v0.1

Shared Kiwoom broker/data integration layer for:

- AI Market Master
- AI Trading Master

## Purpose

Isolate Kiwoom-specific collection, normalization, data-quality checks, storage and transport from both consumer engines.

```
Kiwoom REST ─┐
             ├─> Collector -> Normalizer -> Data Quality -> Versioned Data Contract
OpenAPI+  ───┘                                      |
                                                   +-> AI Market Master
                                                   +-> AI Trading Master
```

## Platform strategy

- Core contract / normalization / REST adapter: cross-platform.
- Kiwoom OpenAPI+ adapter: isolated Windows-only gateway.
- Windows dependency must not leak into Market Master or Trading Master.
- Raw high-frequency tick/order-book data stays local by default.
- GitHub stores code, schemas, field maps, tests, compact validation artifacts and sanitized journals only.

## v0.1 status

- Architecture / shared contract: FROZEN v0.1
- Data contract: FROZEN v0.1
- Field registry: VERIFIED SUBSET / REQUIRED PHASE 7 RUNTIME PATHS COMPLETE
- REST collector: IMPLEMENTED / READ-ONLY / ka90005, ka10063, ka20001 market+representative-sector and ka10051 market+representative-sector paths explicitly Production DIRECT_RUNTIME promoted
- Realtime 0B/0D: DIRECT_RUNTIME PROMOTED / Production bounded audit + price-sign cross-validation + DQ VERIFIED 33 / ACCEPT 33
- OpenAPI+ futures adapter: PRODUCTION DIRECT_RUNTIME PROMOTED / STA ENTRYPOINT FIX VERIFIED / 68-event Production capture / Normalizer+DQ VERIFIED 68 + ACCEPT 68
- Snapshot / Feature Engine: IMPLEMENTED / RESEARCH FEATURES UNPROMOTED
- Consumer API: BATCH 1-2 PASS / LOCALHOST SMOKE PASS
- Market Snapshot: PRODUCTION DIRECT_RUNTIME PROMOTED / KOSPI+KOSDAQ three-source replay COMPLETE / bundle READY
- Sector Snapshot: PRODUCTION DIRECT_RUNTIME PROMOTED / 6 representative sector paths COMPLETE / bundle READY
- Paper / Shadow Runtime: BATCH 1-2 PASS / ACTUAL MARKET+TRADING MASTER PROCESS ADAPTER VERIFIED
- Phase 7 DIRECT_RUNTIME preflight: IMPLEMENTED / SAFE LOCAL CHECKS PASS
- Full Gateway regression at current checkpoint: 185 PASS
- Execution/order path: DISABLED / NOT AUTHORIZED

## Current validation gate

The read-only integration path is implemented through Consumer Bundle and the actual
AI Market Master / AI Trading Master shadow process adapters.

Phase 7 core source validation now has explicit Production DIRECT_RUNTIME promotion
for ka90005, ka10063, realtime 0B/0D, OpenAPI+ futures trade/orderbook and the
aggregate KOSPI/KOSDAQ Market Snapshot sources ka20001/ka10051. Market Snapshot
Production replay is COMPLETE/READY for both markets. Sector Snapshot representative
paths are also Production DIRECT_RUNTIME promoted and READY; relative strength remains
RESEARCH-only and participant identity remains HOLD.

All required Phase 7 Production runtime gates and final contract-consistency checks are complete. The read-only v0.1 data contract is FROZEN as of 2026-09-28. Auto-promotion remains disabled; RESEARCH features remain RESEARCH-only and Execution/Orders remain outside the frozen contract.


## Shared Gateway runtime policy

The OpenAPI+/Gateway runtime is shared by AI-Kiwoom-Gateway, AI-Futures-Trading-Master and AI-Trading-Market-Master.

Canonical policy: `01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md`

If Adapter is already READY / PRODUCTION / realtime registered, downstream projects must reuse the current session. Planned restart/relogin work must avoid protected Trading Market checkpoints, and recovery must target the lowest failed layer first.


## Latest operational checkpoint

- [2026-10-09 — OpenAPI+ / Adapter, Consumer API and REST OAuth checkpoint](01_Docs/OPS_CHECKPOINT_2026-10-09_REST_AUTH_AND_GATEWAY.md)

OAuth token issuance is verified; REST market-data endpoint response validation remains pending. Orders remain disabled.


## New-chat handoff

- **[Kiwoom Gateway — Handoff Summary (2026-10-09)](01_Docs/KIWOOM_GATEWAY_HANDOFF_2026-10-09.md)**

Use this as the continuation baseline for the next trading-session Adapter/Consumer freshness check and the separately approved REST read-only market-data validation. OAuth token issuance is confirmed; actual REST market-data response validation remains pending. Orders remain disabled.
