# CHANGELOG

## 2026-09-24 — v0.1 local storage / replay checkpoint
- Added `LOCAL_RAW_STORE_REPLAY_CONTRACT_v0.1.md`.
- Added `REPLAY_VALIDATION_PROTOCOL_v0.1.md`.
- Added `storage_policy_v0.1.json`.
- Added `raw_capture_v0.1.json`.
- Added `replay_manifest_v0.1.json`.
- Added `04_Core/storage/schema_v0.1.sql`.
- Added gateway-global `store_sequence` to Normalized Candidate and Final Event lineage.
- Defined reserved-range sequence allocation; gaps are allowed and numbers are never reused.
- Defined hybrid storage: SQLite for metadata/REST/system Raw and NDJSON segments for high-frequency realtime Raw.
- Defined virtual-clock replay and strict replay isolation from live network/execution.
- Defined endpoint-by-endpoint DIRECT_RUNTIME validation protocol.
- Retention remains disabled until runtime load measurements exist.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 normalizer / quality / schema checkpoint
- Added `NORMALIZER_CONTRACT_v0.1.md`.
- Added `DATA_QUALITY_POLICY_v0.1.md`.
- Added `SCHEMA_HARMONIZATION_v0.1.md`.
- Added `normalized_candidate_v0.1.json`.
- Added `quality_report_v0.1.json`.
- Harmonized `common_event_envelope_v0.1.json` for nullable market-wide symbols/source times, source endpoint, transport, lineage and quality report.
- Expanded `data_quality_v0.1.json` with gate actions, freshness profiles, continuity states and source-verification caps.
- Standardized `source_channel` as provider access channel and introduced `source_endpoint` for TR/realtime identity.
- Defined Final Event `sequence` separately from `lineage.collector_sequence`.
- Preserved conservative PENDING_DIRECT_RUNTIME quality cap.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 collector design checkpoint
- Added `COLLECTOR_CONTRACT_v0.1.md`.
- Added `COLLECTION_SCHEDULE_v0.1.md`.
- Added `NATIVE_FIELD_MAPPING_v0.1.md`.
- Defined strict Collector / Normalizer / Data Quality responsibility boundaries.
- Defined read-only allowlist for `ka90005`, `ka10063`, `0D`, and `0B`.
- Added central REST rate-limiter and overlap-skip design.
- Defined selective realtime subscription scope for active positions/candidates.
- Documented native/FID mapping status as pending direct runtime validation.
- Updated field registry status without promoting unverified mappings to runtime-verified.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 standalone bootstrap
- Created standalone AI-Kiwoom-Gateway repository.
- Migrated architecture, data-contract and field-registry bootstrap from AI-Trading-Master research area.
- Preserved cross-platform Core + Windows-only OpenAPI+ Adapter boundary.
- Execution/order capability remains disabled.
