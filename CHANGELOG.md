# CHANGELOG

## 2026-09-24 — v0.1 REST collector code batch 1
- Implemented typed config loader/models and environment secret provider.
- Implemented Gateway error hierarchy.
- Implemented transport protocol/models and deterministic Fake REST Transport.
- Implemented raw-byte SHA-256 helper and allowlist request-context sanitizer.
- Implemented reserved-range store_sequence allocator.
- Implemented deny-by-default REST endpoint registry.
- Added foundational unit tests; isolated offline harness result: 13 passed.
- Kept ka90005/ka10063 disabled with null HTTP paths and PENDING_DIRECT_SPEC.
- No live Kiwoom request was executed and no endpoint was promoted to DIRECT_RUNTIME.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 Python implementation skeleton checkpoint
- Added root `pyproject.toml` with `04_Core/src` package discovery.
- Added `PYTHON_IMPLEMENTATION_SKELETON_v0.1.md`.
- Expanded `gateway_config.example.json`.
- Added Python package/test skeleton.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 local storage / replay checkpoint
- Added local storage/replay contracts, schemas and SQLite storage schema.
- Added store_sequence lineage and virtual-clock replay.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 normalizer / quality / schema checkpoint
- Added Normalizer, Data Quality and Schema Harmonization contracts.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 collector design checkpoint
- Added Collector, Schedule and Native Field Mapping contracts.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 standalone bootstrap
- Created standalone AI-Kiwoom-Gateway repository.
- Execution/order capability remains disabled.
