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
Field Registry: COLLECTOR MAPPING DOCUMENTED / VALIDATION FIRST
REST Collector Implementation: NEXT
Realtime 0B/0D Collector: NOT IMPLEMENTED
OpenAPI+ Windows Adapter: NOT IMPLEMENTED
Paper/Shadow Runtime: NOT STARTED
Execution/Orders: DISABLED / NOT AUTHORIZED

## Storage Direction

- SQLite: metadata, sessions, low-frequency REST/system Raw, replay state, segment catalog.
- NDJSON segments: high-frequency realtime Raw such as 0B/0D.
- Parquet: optional later compaction/archive after runtime validation.
- store_sequence: global Raw ingest ordering; gaps allowed; no reuse.

## Validation Boundary

Native mappings remain capped below VERIFIED until local spec comparison and actual runtime sample validation promote each endpoint separately to DIRECT_RUNTIME.

## Contract Freeze

v0.1 is still pre-freeze. First validated runtime sample is required before v0.1 Contract Freeze.
