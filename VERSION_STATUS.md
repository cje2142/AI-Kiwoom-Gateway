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
ka90005 Spec: SPEC_VERIFIED (LOCAL KIWOO MCLI) / DISABLED
ka10063 Spec: SPEC_MIRROR_VERIFIED / DISABLED
MOCK Runtime Raw Capture: NEXT VALIDATION GATE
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

ka90005 local `kiwoomcli spec show ka90005` comparison passed and the endpoint is now SPEC_VERIFIED, but it remains disabled until MOCK Raw capture validation. ka10063 remains SPEC_MIRROR_VERIFIED and disabled. No live request can pass the default Endpoint Guard.

## Next Validation Gate

- Local/direct spec comparison for ka10063
- One endpoint enablement at a time
- Kiwoom MOCK Raw capture
- Raw field comparison
- Replay validation
- DIRECT_RUNTIME promotion review

## Validation Boundary

27 PASS is an offline regression result, not Kiwoom runtime validation.

## Contract Freeze

v0.1 remains pre-freeze until first validated runtime sample.
