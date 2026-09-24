# VERSION STATUS

Version: v0.1
Date: 2026-09-24

Architecture: INITIAL
Data Contract: HARMONIZED v0.1
Collector Contract: DESIGNED v0.1
Collection Schedule/Event Policy: DESIGNED v0.1
Native Field Mapping: DOCUMENTED v0.1 / PENDING DIRECT RUNTIME
Normalizer Contract: DESIGNED v0.1
Data Quality Policy: DESIGNED v0.1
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
ka10063 Spec: SPEC_VERIFIED (LOCAL KIWOO MCLI) / DISABLED
Gateway MOCK Raw Capture Tool: READY / WINDOWS TZDATA FIX APPLIED / LOCAL RERUN NEXT
REST Collector Runtime: NOT YET VALIDATED
Realtime 0B/0D Collector: NOT IMPLEMENTED
OpenAPI+ Windows Adapter: NOT IMPLEMENTED
Paper/Shadow Runtime: NOT STARTED
Execution/Orders: DISABLED / NOT AUTHORIZED

## Batch 3 Implemented

- Official Kiwoom OAuth token issuer
- ka90005 request adapter
- ka10063 request adapter
- mirror-verified /api/dostk/mrkcond binding
- endpoint-specific request validation
- endpoint registry safety state preserved as disabled
- full offline regression: 27 passed

## Current Safety Boundary

ka90005 and ka10063 both passed local `kiwoomcli spec show` comparison and are SPEC_VERIFIED. ka90005 also passed a direct Kiwoom demo REST payload-shape check through `kiwoomcli`, including observed double-sign fields. This is not yet a Gateway Raw capture, so both default endpoints remain disabled and DIRECT_RUNTIME is not granted.

## Next Validation Gate

- ka90005 Gateway-only validation enablement
- Kiwoom MOCK Raw capture through BaseRestCollector
- Raw field comparison
- Replay validation
- DIRECT_RUNTIME promotion review

## Validation Boundary

27 PASS is an offline regression result, not Kiwoom runtime validation.

## Contract Freeze

v0.1 remains pre-freeze until first validated runtime sample.
