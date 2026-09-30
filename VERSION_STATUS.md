# VERSION STATUS

Version: v0.1
Date: 2026-09-30
Current Phase: v0.1 CONTRACT FROZEN / CORE STABLE OPERATIONS READY / RETENTION POLICY PASS / RETENTION APPROVAL + VALIDATION ARCHIVE POLICY READY / REAL PC-REBOOT CONTINUITY PASS / LIVE CALLBACK GATE READY / OPENAPI CONTINUITY OBSERVER READY / REMOTE-SAFE SNAPSHOT + RUNBOOK READY / REMOTE TRANSPORT SECURITY POLICY READY / EXTERNAL EVENT EVIDENCE PENDING

Architecture: FROZEN v0.1
Data Contract: FROZEN v0.1
Collector Contract: DESIGNED v0.1
Collection Schedule/Event Policy: DESIGNED v0.1
Native Field Mapping: DOCUMENTED v0.1 / ka90005 + ka10063 + ka20001 MARKET+REPRESENTATIVE SECTOR + ka10051 MARKET+REPRESENTATIVE SECTOR + 0B/0D + OpenAPI+ FUTURES DIRECT_RUNTIME
Normalizer Contract: DESIGNED v0.1 / ka90005 v0.2.2 + ka10063 v0.1.1 + ka20001 v0.2.1 + ka10051 v0.1.0 + realtime 0B/0D v0.1.1 + OpenAPI+ futures trade/orderbook v0.1.1 DIRECT_RUNTIME REPLAY PASS
Data Quality Policy: FROZEN v0.1 / ka90005 VERIFIED 161 + ACCEPT 161 / ka10063 VERIFIED 800 + ACCEPT 800 / realtime 0B/0D VERIFIED 33 + ACCEPT 33 / OpenAPI+ futures VERIFIED 68 + ACCEPT 68 / Market Snapshot source events VERIFIED 6 + ACCEPT 6 / Sector Snapshot source events VERIFIED 12 + ACCEPT 12 / Market 2 READY + Sector 6 READY
Schema Harmonization: FROZEN v0.1
Normalized Candidate Schema: FROZEN v0.1 / store_sequence lineage
Quality Report Schema: FROZEN v0.1
Common Event Envelope: FROZEN v0.1 / store_sequence lineage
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
ka90005: DIRECT_RUNTIME PROMOTED 2026-09-28 / Normalizer v0.2.2 / original 6-capture freshness series + new KOSPI/KOSDAQ Market Snapshot captures / field-specific double-sign extension validated / DEFAULT ENDPOINT REGISTRY STILL DISABLED
ka10063: DIRECT_RUNTIME PROMOTED 2026-09-28 / Normalizer v0.1.1 / Production Raw 800 ROWS / DQ VERIFIED 800 + ACCEPT 800 / DEFAULT ENDPOINT REGISTRY STILL DISABLED
ka90005 Gateway Validation: DEMO + PRODUCTION COMPLETE / NORMALIZER v0.2.2 / historical v0.2.1 frozen evidence preserved / PREOPEN BASIS OPTIONAL RULE VERIFIED
REST Collector Runtime: ka90005 PRODUCTION SERIES FRESHNESS+PROGRESSION OBSERVED / ka10063 DIRECT_RUNTIME 800-ROW PRODUCTION REPLAY PASS
Realtime 0B/0D: DIRECT_RUNTIME PROMOTED 2026-09-28 / Normalizer v0.1.1 / Production 23+10 EVENTS / DQ VERIFIED 33 + ACCEPT 33 / CONTINUITY TRANSPORT-SCOPED
OpenAPI+ Futures: DIRECT_RUNTIME PROMOTED 2026-09-28 / PRODUCTION READY + A016C000 F 202612 / 68 EVENTS (ORDERBOOK 42, TRADE 26) / Normalizer v0.1.1 / DQ VERIFIED 68 + ACCEPT 68 / ADAPTER SEQUENCE CONTIGUOUS NO OVERFLOW
Snapshot / Feature Engine: BATCH 1 PASS / FINAL EVENT + LATEST STATE + RESEARCH MICROSTRUCTURE + STOCK/FUTURES SNAPSHOT / FULL REGRESSION 118 PASS
Consumer API: BATCH 1-2 PASS / BUNDLE + READY-DEGRADED-HOLD + MASTER CONTRACT / FULL REGRESSION 133 PASS / LOCALHOST SMOKE PASS
Market Snapshot: DIRECT_RUNTIME PROMOTED 2026-09-28 / KOSPI+KOSDAQ x ka90005+ka20001+ka10051 Production capture PASS / all components VERIFIED+ACCEPT / COMPLETE / READY / semantic hash 50f8dbd58d07e3d4b4d1d713a1855a59fa1a890cbafd3c79c41dbe57c28c07b3
Sector Snapshot: DIRECT_RUNTIME PROMOTED 2026-09-28 / 6 representative KOSPI+KOSDAQ sector paths / 12 sector source events VERIFIED+ACCEPT / 6 snapshots COMPLETE+READY / relative strength RESEARCH / semantic hash 06132646272779f0a1854a5abbd7abc7388162939825025452955fe1e0088293
Paper/Shadow Runtime: BATCH 1-2 PASS / ACTUAL MARKET+TRADING MASTER PROCESS ADAPTER VERIFIED / FULL REGRESSION 165 PASS / SHADOW AUDIT PASS / EXECUTION DISABLED
Execution/Orders: DISABLED / NOT AUTHORIZED
Freshness Audit: ka90005 PRODUCTION SERIES PASS EVIDENCE / 0B+0D PRODUCTION AUDIT PROMOTED AFTER EXPLICIT REVIEW
Production Capture Series Runner: IMPLEMENTED v0.1 / VALID ka90005 MARKET-TIME SERIES CAPTURED
Production Capture Series Runner Tests: 9 PASS / Full Regression: 50 PASS
Phase 7 DIRECT_RUNTIME Preflight: IMPLEMENTED / 3 PASS / OPENAPI SELF-TEST INTEGRATED / FULL REGRESSION 185 PASS
Phase 7 Runtime Evidence: ka90005 + ka10063 + 0B/0D + OpenAPI+ FUTURES + MARKET SNAPSHOT + SECTOR SNAPSHOT DIRECT_RUNTIME PROMOTED / NO AUTO-PROMOTION
Ops Foundation: CORE STABLE OPERATIONS READY / OPS INTEGRITY PASS / DAILY OPEN REPORT PASS / OPERATION START-STOP CHECKLIST PASS / DAILY CLOSE REPORT PASS / BATCH 1-3 COMPLETE / FAILURE-RECOVERY CORE LIVE PASS / HARDENING BATCH C PASS / RETENTION POLICY PASS / RETENTION APPROVAL + VALIDATION ARCHIVE POLICY READY / LIVE CALLBACK GATE READY / OPENAPI CONTINUITY OBSERVER READY / REMOTE-SAFE SNAPSHOT + RUNBOOK READY / REMOTE TRANSPORT SECURITY POLICY READY / AUTO RECOVERY OFF / FULL REGRESSION 294 PASS

## Batch 3 Implemented

- Official Kiwoom OAuth token issuer
- ka90005 request adapter
- ka10063 request adapter
- mirror-verified /api/dostk/mrkcond binding
- endpoint-specific request validation
- endpoint registry safety state preserved as disabled
- full offline regression: 27 passed

## Current Safety Boundary

ka90005 and ka10063 both passed local `kiwoomcli spec show` comparison. ka90005 has a valid production market-time series with freshness and progression observed, and v0.2.2 adds only two newly Production-validated field-specific double-sign forms. ka10063 completed an explicit DIRECT_RUNTIME promotion review from a read-only 800-row Production Raw capture. Realtime 0B/0D completed explicit DIRECT_RUNTIME promotion review with transport/reconnect-scoped continuity. OpenAPI+ futures completed Production login, front-contract discovery, bounded trade/orderbook capture, price-sign/freshness validation and DIRECT_RUNTIME replay with VERIFIED 68 / ACCEPT 68. Market Snapshot aggregate paths ka20001/ka10051 completed KOSPI/KOSDAQ Production capture and replay with all six source events VERIFIED/ACCEPT and both bundles READY. Six representative Sector Snapshot paths also completed Production DIRECT_RUNTIME replay with 12 source events VERIFIED/ACCEPT and all six bundles READY; promotion remains explicitly limited to the recorded representative sector paths. The default endpoint registry remains disabled and DIRECT_RUNTIME is never auto-promoted.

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
- ka10063 Production DIRECT_RUNTIME: COMPLETE / 800-row replay / Normalizer v0.1.1 / DQ VERIFIED 800 + ACCEPT 800
- realtime 0B/0D Production DIRECT_RUNTIME: COMPLETE / 23+10 events / Normalizer v0.1.1 / DQ VERIFIED 33 + ACCEPT 33
- ka90005 Production DIRECT_RUNTIME: COMPLETE / Normalizer v0.2.2 current; original 6-capture/161-row freshness evidence retained and Market Snapshot KOSPI/KOSDAQ compatibility replay PASS
- OpenAPI+ futures Production DIRECT_RUNTIME: COMPLETE / 68-event replay / trade+orderbook Normalizer v0.1.1 / DQ VERIFIED 68 + ACCEPT 68
- Market Snapshot Production DIRECT_RUNTIME: COMPLETE / KOSPI+KOSDAQ READY / 6 source captures / semantic hash 50f8dbd58d07e3d4b4d1d713a1855a59fa1a890cbafd3c79c41dbe57c28c07b3
- Sector Snapshot Production DIRECT_RUNTIME: COMPLETE / 6 representative sector paths READY / semantic hash 06132646272779f0a1854a5abbd7abc7388162939825025452955fe1e0088293
- remaining Phase 7 runtime gates: NONE
- completed: 30-minute Combined Production Shadow PASS (run 20260929_100825_003b3ac1)
- completed: repeat 30-minute Combined Production Shadow PASS (run 20260929_105323_repeat30m_bcd2416d)
- completed: OpenAPI+ market-close Long Shadow PASS, 4 h 21 m / 945 READY samples / 107,802 realtime events
- REST Long series: REVIEW_REQUIRED, 27/28 probes PASS; failed probe root-caused to local runtime_metrics Windows replace collision, not broker return-code failure
- metrics persistence hardening: implemented and Production reconfirmed
- Failure / Recovery Batch A: PASS / 5 of 5 offline process+port scenarios / focused 15 PASS
- Failure / Recovery live-market core: PASS / clean restart + Adapter loss/manual recovery + Consumer loss/manual recovery / status JSON DEGRADED exit=1 verified
- Ops Hardening Batch B: PASS / Start-Stop idempotence + status precedence + reason codes + monitor DEGRADED observation + retention dry-run protection
- Ops Hardening Batch C: PASS / security audit + credential/environment/log checks + offline replay recovery determinism
- Retention policy: PASS / allowlist raw+ops+shadow / validation+pids+state protected / unknown roots default protect / isolated Apply validation PASS / full 240 PASS
- night-session diagnostic: excluded from validation evidence; no adapter code change made
- completed: 2-hour daytime Combined Production PASS (run 20260930_090059_daytime_confirm) / REST 13/13 PASS / metrics persistence failure 0 / retry 0
- real PC-reboot continuity: PASS / manual Gateway restart + manual Production login restored READY/PRODUCTION/A016C000/RealtimeRegistered; live trade/orderbook callback evidence pending next active market observation; retention Apply remains disabled

## Validation Boundary

27 PASS is an offline regression result, not Kiwoom runtime validation.

## Contract Freeze

Status: COMPLETE / FROZEN 2026-09-28

All required Phase 7 Production runtime gates passed explicit review. Contract consistency tests passed 4/4, actual Production Market/Sector snapshots passed schema validation 8/8, all 14 JSON schemas parsed successfully, final full regression passed 185 tests, and the execution boundary remains DISABLED / NOT AUTHORIZED. Post-freeze compatibility rules are defined in `01_Docs/DATA_CONTRACT_v0.1.md`.
