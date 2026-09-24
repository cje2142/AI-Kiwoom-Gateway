# CHANGELOG

## 2026-09-24 — v0.1 Python implementation skeleton checkpoint
- Added root `pyproject.toml` with `04_Core/src` package discovery.
- Added `PYTHON_IMPLEMENTATION_SKELETON_v0.1.md`.
- Expanded `gateway_config.example.json` with MOCK/PRODUCTION REST base URLs, token path, timeout, storage-policy reference and execution disablement.
- Added `04_Core/src/ai_kiwoom_gateway/` package skeleton.
- Added config/auth/transport/scheduling/collectors/capture/storage/replay/runtime module boundaries.
- Added unit/integration/fake-fixture test skeleton.
- Kept ka90005 and ka10063 HTTP endpoint paths disabled until direct spec verification.
- Defined next implementation batch as offline-safe foundational code and unit tests.
- Execution/order capability remains disabled.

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
- Harmonized `common_event_envelope_v0.1.json`.
- Expanded `data_quality_v0.1.json`.
- Standardized source channel/endpoint semantics.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 collector design checkpoint
- Added Collector, Schedule and Native Field Mapping contracts.
- Defined read-only allowlist for ka90005, ka10063, 0D and 0B.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 standalone bootstrap
- Created standalone AI-Kiwoom-Gateway repository.
- Preserved cross-platform Core + Windows-only OpenAPI+ Adapter boundary.
- Execution/order capability remains disabled.

