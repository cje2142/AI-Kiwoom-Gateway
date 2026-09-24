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
REST Collector Code Batch 3: NEXT — DIRECT SPEC + MOCK RUNTIME
REST Collector Runtime: NOT YET VALIDATED
Realtime 0B/0D Collector: NOT IMPLEMENTED
OpenAPI+ Windows Adapter: NOT IMPLEMENTED
Paper/Shadow Runtime: NOT STARTED
Execution/Orders: DISABLED / NOT AUTHORIZED

## Batch 2 Implemented

- Token Manager with single-flight refresh
- TokenIssuer abstraction
- Real httpx transport
- Raw Capture Builder
- SQLiteStore
- Central StorageWriter
- StorageAck failure visibility
- BaseRestCollector
- Raw-first integration tests
- Malformed-body persistence test

## Current Safety Boundary

ka90005 and ka10063 remain disabled with PENDING_DIRECT_SPEC and null HTTP paths. No live Kiwoom request is possible through the default endpoint registry.

Provider-specific OAuth request fields are not guessed; a concrete Kiwoom TokenIssuer is deferred until direct spec verification.

## Next Code Batch

- Direct token spec verification
- Direct ka90005 spec verification
- Direct ka10063 spec verification
- Kiwoom TokenIssuer
- ka90005 adapter
- ka10063 adapter
- Kiwoom MOCK Raw capture
- Replay / DIRECT_RUNTIME validation

## Validation Boundary

20 PASS is an offline isolated regression result, not Kiwoom runtime validation. Source verification caps remain in force.

## Contract Freeze

v0.1 remains pre-freeze until first validated runtime sample.
