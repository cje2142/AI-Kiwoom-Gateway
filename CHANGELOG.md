# CHANGELOG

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
