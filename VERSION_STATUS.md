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
REST Collector Code Batch 1: IMPLEMENTED / OFFLINE TESTED 13 PASS
REST Collector Code Batch 2: NEXT
REST Collector Runtime: NOT IMPLEMENTED
Realtime 0B/0D Collector: NOT IMPLEMENTED
OpenAPI+ Windows Adapter: NOT IMPLEMENTED
Paper/Shadow Runtime: NOT STARTED
Execution/Orders: DISABLED / NOT AUTHORIZED

## Batch 1 Implemented

- Config loader/models/secrets
- Error hierarchy
- Transport protocol/models/fake transport
- Raw-byte hashing
- Request-context sanitizer
- Reserved-range store_sequence allocator
- Endpoint registry / deny-by-default guard
- Foundational unit tests

ka90005 and ka10063 remain disabled with PENDING_DIRECT_SPEC and null HTTP paths.

## Next Code Batch

- Token Manager
- Real httpx transport
- SQLite store
- Central Storage Writer
- Raw Capture Builder
- Base REST Collector
- Raw-first integration tests

## Validation Boundary

The 13-pass result is an offline isolated test-harness result, not Kiwoom runtime validation. Native mappings remain capped below VERIFIED until direct runtime samples promote each endpoint separately to DIRECT_RUNTIME.

## Contract Freeze

v0.1 is still pre-freeze. First validated runtime sample is required before v0.1 Contract Freeze.
