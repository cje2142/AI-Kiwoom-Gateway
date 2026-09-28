# VERSION STATUS

Version: v0.1
Date: 2026-09-28
Current Phase: PHASE 7 VALIDATION / ka90005 + 0B/0D PRODUCTION EVIDENCE CAPTURED / OPENAPI+ DEMO RUNTIME PASS / ka10063 ROW-LEVEL + OPENAPI+ PRODUCTION + PROMOTION REVIEW PENDING

Architecture: IMPLEMENTED v0.1 / PRE-FREEZE
Data Contract: HARMONIZED v0.1
Collector Contract: DESIGNED v0.1
Collection Schedule/Event Policy: DESIGNED v0.1
Native Field Mapping: DOCUMENTED v0.1 / PENDING DIRECT RUNTIME
Normalizer Contract: DESIGNED v0.1 / ka90005 v0.2.0 CANONICAL UNIT CONVERSION + REPLAY PASS
Data Quality Policy: DESIGNED v0.1 / ka90005 UNIT FIELDS VERIFIED + v0.2.0 REPLAY PASS
Schema Harmonization: DESIGNED v0.1
Normalized Candidate Schema: HARMONIZED v0.1 / store_sequence lineage
Quality Report Schema: ADDED v0.1
Common Event Envelope: HARMONIZED v0.1 / store_sequence lineage
Local Raw Store / Replay Contract: DESIGNED v0.1
Storage Policy: ADDED v0.1
Raw Capture Schema: ADDED v0.1
Replay Manifest Schema: ADDED v0.1
SQLite Storage Schema: ADDED v0.1
Python Implementation Skeleton: ADDED v0.1
REST Collector Code Batch 1: IMPLEMENTED / OFFLINE TESTED
REST Collector Code Batch 2: IMPLEMENTED / OFFLINE REGRESSION 20 PASS
OAuth Token Spec: OFFICIAL VERIFIED
REST Collector Code Batch 3 Spec Binding: IMPLEMENTED / OFFLINE REGRESSION 27 PASS
ka90005 Spec: SPEC_VERIFIED / CLI DEMO RUNTIME PAYLOAD PASS / DISABLED
ka10063 Spec: SPEC_VERIFIED / Normalizer v0.1.0 + DQ + Capture/Replay Tools IMPLEMENTED / PRODUCTION READ-ONLY RESPONSE CAPTURED / ROW_COUNT 0 / ROW-LEVEL RUNTIME SEMANTICS INCONCLUSIVE / DISABLED
ka90005 Gateway Validation: DEMO COMPLETE / NORMALIZER v0.2.0 + DQ + FROZEN REGRESSION PASS
REST Collector Runtime: ka90005 PRODUCTION SERIES FRESHNESS+PROGRESSION OBSERVED / ka10063 PRODUCTION RESPONSE SUCCESS WITH ZERO ROWS
Realtime 0B/0D: COLLECTOR+NORMALIZER+DQ PASS / PRODUCTION BOUNDED RUNTIME AUDIT PASS CANDIDATE / NO FUTURE, STALE, GAP OR PROGRESSION VIOLATION OBSERVED
OpenAPI+ Futures: ADAPTER BATCH 1-3 PASS / STA ENTRYPOINT FIX VERIFIED / DEMO MARKET-TIME RUNTIME CAPTURE PASS (76 EVENTS: ORDERBOOK 47, TRADE 29) / NORMALIZER+DQ REPLAY PASS / PRODUCTION OCX RUNTIME PENDING
Snapshot / Feature Engine: BATCH 1 PASS / FINAL EVENT + LATEST STATE + RESEARCH MICROSTRUCTURE + STOCK/FUTURES SNAPSHOT / FULL REGRESSION 118 PASS
Consumer API: BATCH 1-2 PASS / BUNDLE + READY-DEGRADED-HOLD + MASTER CONTRACT / FULL REGRESSION 133 PASS / LOCALHOST SMOKE PASS
Market Snapshot: BATCH 1-2 PASS / ka90005 PROGRAM + ka20001 PRIMARY INDEX+BREADTH + ka10051 AGGREGATE INVESTOR / FULL REGRESSION 147 PASS / DIRECT RUNTIME PENDING
Sector Snapshot: BATCH 1 PASS / ka20001 SECTOR INDEX+BREADTH + ka10051 SECTOR INVESTOR + MARKET RELATIVE STRENGTH / FULL REGRESSION 154 PASS / DIRECT RUNTIME PENDING
Paper/Shadow Runtime: BATCH 1-2 PASS / ACTUAL MARKET+TRADING MASTER PROCESS ADAPTER VERIFIED / FULL REGRESSION 165 PASS / SHADOW AUDIT PASS / EXECUTION DISABLED
Execution/Orders: DISABLED / NOT AUTHORIZED
Freshness Audit: ka90005 PRODUCTION SERIES PASS EVIDENCE / 0B+0D PRODUCTION AUDIT PASS CANDIDATE / EXPLICIT PROMOTION REVIEW REQUIRED
Production Capture Series Runner: IMPLEMENTED v0.1 / VALID ka90005 MARKET-TIME SERIES CAPTURED
Production Capture Series Runner Tests: 9 PASS / Full Regression: 50 PASS
Phase 7 DIRECT_RUNTIME Preflight: IMPLEMENTED / 3 PASS / OPENAPI SELF-TEST INTEGRATED / FULL REGRESSION 170 PASS
Phase 7 Runtime Evidence: ka90005 PRODUCTION SERIES PASS EVIDENCE / ka10063 ZERO-ROW RESPONSE CAPTURED / 0B+0D PRODUCTION PASS CANDIDATE / OPENAPI+ DEMO RUNTIME PASS / NO AUTO-PROMOTION

## Batch 3 Implemented

- Official Kiwoom OAuth token issuer
- ka90005 request adapter
- ka10063 request adapter
- mirror-verified /api/dostk/mrkcond binding
- endpoint-specific request validation
- endpoint registry safety state preserved as disabled
- full offline regression: 27 passed

## Current Safety Boundary

ka90005 and ka10063 both passed local `kiwoomcli spec show` comparison and are SPEC_VERIFIED. ka90005 now has a valid production market-time series with freshness and progression observed. ka10063 returned a successful production response but zero rows, so row-level runtime semantics remain inconclusive. Realtime 0B/0D has a bounded production audit pass candidate. OpenAPI+ futures completed DEMO market-time capture, ordered persistence and Normalizer/DQ replay after fixing the Windows Adapter entrypoint to preserve STA semantics; Production OpenAPI+ runtime still requires a production login. The default registry remains disabled and DIRECT_RUNTIME is never auto-promoted.

## Next Validation Gate

- amount/quantity selector demo crosscheck COMPLETE: all compared fields 100/100 identical; mock limitation confirmed
- real/runtime unit verification outside mock/demo COMPLETE for ka90005 production series
- KOSPI200 scale direct verification COMPLETE via ka20001 cross-API demo (+112612 -> +1126.12)
- v0.1.1 expected-output frozen regression COMPLETE
- non-demo read-only amount capture COMPLETE
- non-demo read-only quantity capture COMPLETE
- production selector-insensitive behavior CONFIRMED
- amount/quantity field units OFFICIAL SPEC VERIFIED
- Normalizer v0.2.0 canonical-unit replay COMPLETE
- DQ replay COMPLETE / unverified unit fields = none
- v0.2.0 frozen regression COMPLETE
- ka90005 freshness / continuity production series: PASS EVIDENCE CAPTURED
- realtime 0B/0D production bounded audit: PASS CANDIDATE
- ka10063: rerun during active flow until non-zero rows are captured, or document zero-row semantics if officially expected
- OpenAPI+ futures: Production OCX market-time runtime pending; DEMO runtime capture + replay COMPLETE
- DIRECT_RUNTIME promotion review after remaining required production evidence

## Validation Boundary

27 PASS is an offline regression result, not Kiwoom runtime validation.

## Contract Freeze

v0.1 remains pre-freeze until valid market-time runtime evidence passes promotion review for the required read-only paths.
