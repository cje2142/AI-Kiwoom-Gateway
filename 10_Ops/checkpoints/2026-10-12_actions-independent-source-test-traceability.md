# Actions-Independent Source-to-Test Traceability Audit — Gateway — 2026-10-12

**Status:** Static source/test review only. No pytest or GitHub Actions execution occurred.

## Exact source snapshot
- PR #7 head: `19c6530177f1e51c1b392134c5a250a8115d7d14`
- Stale/sector test blob: `b5fcb5c0f521bc5eb5a4bc7a5ce738112374ced6`
- Interleaving test blob: `969ca6ba8704dfc2029e9b0d64e20a63cee00926`
- Existing design proposal: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/test/consumer-generation-asof-contract-2026-10-12/10_Ops/design/2026-10-12-consumer-bundle-asof-contract-proposal.md

## Test-to-requirement traceability
| Test function | Requirement currently characterized | What it does not prove |
|---|---|---|
| `test_stale_observation_separates_observed_quality_from_accepted_snapshot` | Parametrized market/sector; stale ACCEPT/BLOCK; older source time with higher sequence; equal time with decreasing sequence; retained accepted snapshot; `generation` increments while `snapshot_generation` remains; subscribers notified | Atomic as-of bundle; accepted-snapshot provenance field; cross-transport parity |
| `test_market_reference_refresh_advances_sector_snapshot_without_sector_event` | Accepted market-index event rebuilds existing sector snapshot; sector generation/snapshot_generation advance; sector event quality sequence remains unchanged | Explicit version/digest of the exact market-reference input used in derived sector state |
| `test_bundle_can_mix_cached_snapshot_with_newer_feature_state` | Deterministic interleaving exposes sequence-2 snapshot together with sequence-3 feature/quality/counters | Does not enforce a coherent bundle; intentionally characterizes current non-atomic behavior |

The stale matrix uses 3 parametrization decorators across 2 test functions. Static source reading is not a test pass.

## Contract risks/gaps to preserve for review
1. `generation` is an observable-state/diagnostic counter; it can change when stale/BLOCK observations update quality state. Do not redefine it in v0.1 without a versioned decision.
2. `snapshot_generation` counts committed snapshot revisions, including derived sector refreshes; it is not simply a direct sector-event count.
3. Latest-observed quality and accepted-snapshot provenance can refer to different events. A consumer must not infer snapshot freshness from the latest quality row alone.
4. The interleaving test explicitly proves v0.1 may mix component states. The API must remain described as best-effort/non-atomic until a coherent immutable version is implemented and validated.
5. Add an acceptance test for explicit derived-input provenance (sector event version + market-reference version) before choosing an implementation.
6. Review HTTP/WebSocket parity and all three safety flags at schema-appropriate boundaries. Do not invent or add fields until actual schema and downstream compatibility are reviewed.

## Actions-independent work that remains possible
- Read/compare source, schema, tests, docs, PR metadata, branch ancestry.
- Build test matrices and propose synthetic acceptance tests.
- Record contract decisions and open questions on backup branches.
- Check workflow filters before writing documentation to avoid starting a workflow.
- Verify committed documentation by fetching it and comparing its blob SHA.

## Safety / CI state
PR #7 remains Draft/Open/Unmerged. CI is unverified for the latest head. No source/workflow modification, Actions dispatch/rerun, merge, live call, or deployment was performed. Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
