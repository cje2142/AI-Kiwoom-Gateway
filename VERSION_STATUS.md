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
Python Package Path: 04_Core/src/ai_kiwoom_gateway
Field Registry: COLLECTOR MAPPING DOCUMENTED / VALIDATION FIRST
REST Collector Code Batch 1: NEXT
REST Collector Runtime: NOT IMPLEMENTED
Realtime 0B/0D Collector: NOT IMPLEMENTED
OpenAPI+ Windows Adapter: NOT IMPLEMENTED
Paper/Shadow Runtime: NOT STARTED
Execution/Orders: DISABLED / NOT AUTHORIZED

## Next Code Batch

- Config loader/models/secrets
- Error hierarchy
- Transport protocol/models/fake transport
- Hashing and sanitizer
- Store sequence allocator
- Endpoint registry / deny-by-default guard
- Foundational unit tests

No live Kiwoom connection is required for this batch.

## Validation Boundary

ka90005 and ka10063 HTTP path/body definitions remain disabled until direct Kiwoom spec verification. Native mappings remain capped below VERIFIED until runtime sample validation promotes each endpoint separately to DIRECT_RUNTIME.

## Contract Freeze

v0.1 is still pre-freeze. First validated runtime sample is required before v0.1 Contract Freeze.
