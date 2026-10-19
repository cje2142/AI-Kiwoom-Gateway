# Gateway Issue #22 — Minimal Market Bridge Patch Specification

Date: 2026-10-19
Status: DESIGN READY FOR PATCH REVIEW; IMPLEMENTATION AND RUNTIME VALIDATION NOT DONE
Scope: `cje2142/AI-Kiwoom-Gateway`, main; market-snapshot Consumer 404 only.

## Objective

Connect existing bounded read-only REST capture, existing canonical market normalizers, existing market DQ evaluators, and `ConsumerRuntime.ingest_event()` without creating a second source of truth or changing frozen contracts. The API must not claim readiness merely because capabilities advertise a product.

## Existing pieces confirmed in source

- Request builders: `collectors/rest/ka90005.py`, `ka20001.py`, `ka10051.py`.
- Base collector: `collectors/rest/base.py`; an accepted request posts to Kiwoom and stores a `RAW_REST_RESPONSE` capture via `RawCaptureBuilder` and `StorageWriter`.
- Default registry: `collectors/rest/endpoint_registry.py`; `ka90005`, `ka20001`, and `ka10051` are all `enabled=False`. Keep this fail-closed default until the endpoint-specific enablement gate is reviewed and explicitly granted.
- Normalizers: `normalizer/ka90005.py` produces `PROGRAM_FLOW`; `normalizer/ka20001.py` produces `MARKET_INDEX_BREADTH` for aggregate index code and `SECTOR_INDEX` for sector code; `normalizer/ka10051.py` produces `MARKET_INVESTOR_FLOW` for aggregate code and `SECTOR_INVESTOR_FLOW` for sector rows.
- DQ evaluators: `quality/ka90005.py` and `quality/market_rest.py`. Do not mark sources `DIRECT_RUNTIME` or change their gate action automatically.
- Consumer: `consumer/runtime.py` accepts canonical market event types when `market` is explicit and quality gate action is not `BLOCK`. At least one accepted component can create a `PARTIAL` snapshot; three components are required for `COMPLETE`.
- Entry point: `09_Validation/tools/run_consumer_api.py` currently starts stock/futures bridges only. No REST-to-market-event orchestration is wired there in inspected source.
- Existing tests cover request mapping, normalization/quality and runtime snapshot semantics, but current source review is not a test execution.

## Required single implementation patch

1. Add a dedicated, read-only market REST bridge/orchestrator adjacent to the existing Consumer bridges. It must use injected collector/normalizer/DQ dependencies so all patch tests use synthetic captures and no network/token/production secrets.
2. The bridge may call the existing collector only behind a separate explicit opt-in. Do not globally flip the default endpoint registry. Until direct official endpoint verification and production-capture evidence have been reviewed, the default path must not make a production request.
3. Convert a persisted capture row to the normalizer record shape, preserving `capture_id`, `source_endpoint`, `request_context_json`, raw response bytes, `received_at`, `collector_id`, `collector_sequence`, `request_id`, and `store_sequence`.
4. Parse and validate the endpoint's canonical candidates. Require provider `return_code == 0`, schema/required fields, explicit market mapping, and usable timestamps. Do not synthesize source timestamps. `ka20001` and `ka10051` lack source timestamps in the current normalizer and must retain `source_time=None`, `source_time_quality=MISSING`; freshness is based on actual `received_at` and stays subject to existing DQ policy.
5. For market aggregate candidates only, evaluate DQ using the existing endpoint evaluator; attach `data_quality` and `quality_report` exactly as returned. A `BLOCK` event must not update the last accepted snapshot. `SPEC_VERIFIED`/partial evidence must not be auto-promoted to `DIRECT_RUNTIME`.
6. Call `await runtime.ingest_event(final_event)` only for correctly normalized market aggregate events. `SECTOR_INDEX`/`SECTOR_INVESTOR_FLOW` rows require explicit scope mapping and should not be silently passed through the market-only route; sector integration should be added only if it can preserve the existing sector contract and test matrix in this patch.
7. Bound each poll: fixed endpoint/market allowlist, finite timeout, retry cap, no tight loop, no automatic retry of poison payload, duplicate/stale response rejection, sequence/capture lineage and sanitized counters. No credentials, tokens or raw private payloads in diagnostics.
8. Keep the Consumer bind restricted to localhost. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; no account/order/amend/cancel route; no shared Adapter/OCX lifecycle changes; no schema v0.1 changes; no research feature promotion.

## One-patch regression matrix

- KOSPI and KOSDAQ × `ka90005 → PROGRAM_FLOW`, `ka20001 → MARKET_INDEX_BREADTH`, `ka10051 → MARKET_INVESTOR_FLOW` mapping.
- Wrong endpoint, wrong/missing aggregate market code, unsupported response schema, provider error return code, missing required field, empty response, invalid numeric data.
- Missing or timezone-naive timestamp handling: preserve missing time; reject events when existing snapshot builder cannot build safely; never invent source time.
- DQ `BLOCK` does not replace accepted state; PARTIAL/degraded quality is not promoted.
- Duplicate, older, out-of-order captures; finite timeout/retry behavior; bridge diagnostics contain no secrets.
- One or two accepted event types yields a `PARTIAL` snapshot; all three yields `COMPLETE`; generation/readiness and market quality/bundle endpoints stay consistent.
- Existing stock/futures bridge and market Consumer API contract regression.
- Disabled endpoint registry remains disabled by default; default Consumer startup makes no REST calls without explicit opt-in.

## Implementation acceptance gate

- Unit/integration test code written and statically reviewed.
- No claim of tests passing unless a permitted actual test run reports it. GitHub Actions are prohibited by operator instruction.
- Runtime confirmation requires a sanitized read-only evidence package after the code is installed through the separately approved deployment process: current event types/markets, DQ gate actions, received/source times, quality rows, generation/snapshot_generation, readiness, and the KOSPI/KOSDAQ snapshot + bundle responses.
- A partial snapshot (HTTP 200) is not sufficient to report complete market data; component completeness and freshness must be assessed separately.
- Keep Issue #22 OPEN until implementation, authorized validation, and runtime evidence are reviewed.

## Stage record

This file is a source-based implementation specification only. It does not claim code changes, endpoint activation, tests, deployment, live API calls, or issue resolution. No GitHub Actions run, local execution, Gateway restart/relogin, or order operation was performed while preparing it.
