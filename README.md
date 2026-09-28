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

- Architecture / shared contract: IMPLEMENTED v0.1 / PRE-FREEZE
- Data contract: HARMONIZED v0.1
- Field registry: VERIFIED SUBSET / DIRECT RUNTIME VALIDATION CONTINUES
- REST collector: IMPLEMENTED / READ-ONLY / ka90005 DIRECT_RUNTIME promoted from 6-capture/161-row Production series; ka10063 DIRECT_RUNTIME promoted from 800-row Production replay
- Realtime 0B/0D: DIRECT_RUNTIME PROMOTED / Production bounded audit + price-sign cross-validation + DQ VERIFIED 33 / ACCEPT 33
- OpenAPI+ futures adapter: BATCH 1-3 PASS / STA ENTRYPOINT FIX VERIFIED / DEMO MARKET-TIME RUNTIME CAPTURE + NORMALIZER/DQ REPLAY PASS / PRODUCTION OCX RUNTIME PENDING
- Snapshot / Feature Engine: IMPLEMENTED / RESEARCH FEATURES UNPROMOTED
- Consumer API: BATCH 1-2 PASS / LOCALHOST SMOKE PASS
- Market Snapshot: BATCH 1-2 PASS / DIRECT RUNTIME PENDING
- Sector Snapshot: BATCH 1 PASS / DIRECT RUNTIME PENDING
- Paper / Shadow Runtime: BATCH 1-2 PASS / ACTUAL MARKET+TRADING MASTER PROCESS ADAPTER VERIFIED
- Phase 7 DIRECT_RUNTIME preflight: IMPLEMENTED / SAFE LOCAL CHECKS PASS
- Full Gateway regression at current checkpoint: 175 PASS
- Execution/order path: DISABLED / NOT AUTHORIZED

## Current validation gate

The read-only integration path is implemented through Consumer Bundle and the actual
AI Market Master / AI Trading Master shadow process adapters.

Phase 7 core source validation now has explicit Production DIRECT_RUNTIME promotion
for ka90005, ka10063 and realtime 0B/0D. ka90005 promotion is bound to a verified
Production freshness/progression series and cannot be obtained from a flag alone.
OpenAPI+ futures still needs a Production OCX login/runtime capture; its completed
DEMO capture is validation evidence only and is not eligible for Production promotion.

The v0.1 contract remains pre-freeze until the remaining required Production evidence
and component-level validation gates are completed. Auto-promotion remains disabled.
