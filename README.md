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
- REST collector: IMPLEMENTED / READ-ONLY / ka90005 production market-time series verified; ka10063 production response captured with zero rows
- Realtime 0B/0D: COLLECTOR + NORMALIZER + DQ PASS / PRODUCTION BOUNDED RUNTIME AUDIT PASS CANDIDATE
- OpenAPI+ futures adapter: BATCH 1-3 PASS / STA ENTRYPOINT FIX VERIFIED / DEMO MARKET-TIME RUNTIME CAPTURE + NORMALIZER/DQ REPLAY PASS / PRODUCTION OCX RUNTIME PENDING
- Snapshot / Feature Engine: IMPLEMENTED / RESEARCH FEATURES UNPROMOTED
- Consumer API: BATCH 1-2 PASS / LOCALHOST SMOKE PASS
- Market Snapshot: BATCH 1-2 PASS / DIRECT RUNTIME PENDING
- Sector Snapshot: BATCH 1 PASS / DIRECT RUNTIME PENDING
- Paper / Shadow Runtime: BATCH 1-2 PASS / ACTUAL MARKET+TRADING MASTER PROCESS ADAPTER VERIFIED
- Phase 7 DIRECT_RUNTIME preflight: IMPLEMENTED / SAFE LOCAL CHECKS PASS
- Full Gateway regression at current checkpoint: 170 PASS
- Execution/order path: DISABLED / NOT AUTHORIZED

## Current validation gate

The read-only integration path is implemented through Consumer Bundle and the actual
AI Market Master / AI Trading Master shadow process adapters.

Phase 7 now has valid production market-time evidence for ka90005 and a bounded
0B/0D realtime audit pass candidate. ka10063 still needs non-zero row-level runtime
evidence (or an official zero-row semantic explanation), and OpenAPI+ futures still
needs a Production OCX login/runtime capture. The completed OpenAPI+ DEMO capture is
validation evidence only and is not eligible for Production DIRECT_RUNTIME promotion.

The v0.1 contract remains pre-freeze until the remaining required production evidence
passes explicit DIRECT_RUNTIME promotion review. Auto-promotion remains disabled.
