# Runtime Provider / Consumer Validation Checkpoint — 2026-11-23

## Scope and safety

This checkpoint records an operator-provided local runtime observation for the isolated worktree:
`AI-Kiwoom-Gateway-Runtime-Provider-20261122`.

- Observation only; no source/configuration changes were performed as part of this checkpoint.
- Adapter and Consumer were queried through localhost read-only endpoints.
- Consumer reports `read_only=true` and `execution_enabled=false`.
- Adapter reports `ExecutionEnabled=False`.
- No orders, trades, REST market-data calls, TR/history probes, credentials, account identifiers, or raw tick payload archives are included.
- This checkpoint is separate from the frozen Gateway v0.1 contract and does not promote feature policy or modify main.

## Observed runtime evidence (operator output)

### Adapter realtime endpoints — localhost:18765

Endpoint: `GET /futures/realtime/latest`

- Latest trade event: `FUTURES_TRADE_RAW`, symbol `A016C000`, sequence `3115`.
- Latest orderbook event: `FUTURES_ORDERBOOK_RAW`, symbol `A016C000`, sequence `3118`.
- Both events report `SourceVerification=VERIFIED_DIRECT_FID_REGISTRY`.
- Both events report `ExecutionEnabled=False`.

Endpoint: `GET /futures/realtime/events?after_sequence=0`

- `oldest_sequence=1`
- `latest_sequence=3121`
- `event_count=500`
- `overflow` was blank/null in the displayed PowerShell output.
- First returned events included orderbook and trade types with populated FID dictionaries.
- The first three shown records had sequences 1, 3, and 4, timestamps, symbol `A016C000`, and direct FID registry verification.

Prior adapter status/health evidence supplied in this session:

- Adapter state `READY`, OpenAPI connected `true`.
- Server type `PRODUCTION`.
- Futures realtime registered `true`, registration return code `0`.
- Raw realtime callback count was greater than zero (prior observation: 1,049).
- Execution remained disabled.

### Consumer endpoints — localhost:18766

Endpoint: `GET /health`

- `status=READY`
- `api_version=0.1`
- `read_only=true`
- `execution_enabled=false`
- `raw_market_stream_exposed=false`
- `feature_usage_class=RESEARCH`

Endpoint: `GET /v1/capabilities`

- `consumer_contract_version=0.1`, `api_version=0.1`
- `read_only=true`, `execution_enabled=false`, `localhost_only_runner=true`
- `broker_native_fields_exposed=false`, `raw_market_stream_exposed=false`
- Reported data products as AVAILABLE: stock_snapshot, futures_context, quality_state, consumer_bundle, compact_websocket, market_snapshot, sector_snapshot.
- Market snapshot components: program_flow, primary_market_index, breadth, aggregate_investor_flow report AVAILABLE_DIRECT_RUNTIME; reference_index reports PARTIAL_KOSPI200_CONTEXT_ONLY.
- Sector snapshot components: sector_index_breadth, sector_investor_flow, market_reference report AVAILABLE_DIRECT_RUNTIME; relative_strength reports RESEARCH; validation_scope is REPRESENTATIVE_SECTOR_PATHS.
- feature_policy.default_usage_class is RESEARCH; core_feature_set is empty; automatic_promotion is false.
- AI_MARKET_MASTER available_now lists stock_snapshot, futures_context, quality_state, consumer_bundle, market_snapshot, sector_snapshot.
- AI_TRADING_MASTER available_now lists stock_snapshot, futures_context, quality_state, consumer_bundle.
- The displayed pending arrays are empty.

## Evidence-based assessment

| Gate | Assessment | Basis / limitation |
|---|---|---|
| Adapter/OpenAPI+ connected | PASS (observed) | Prior supplied /status and /health output |
| Futures realtime registration | PASS (observed) | RealtimeRegistered=true, return code 0 |
| Trade and orderbook callbacks | PASS (observed) | Both latest endpoint records and callback count |
| Raw FID payload presence | PASS (observed) | Sampled event Fields dictionaries populated |
| Event sequence/store visibility | PASS (observed) | Sequence range and 500 returned events |
| Consumer health/read-only guard | PASS (observed) | /health response |
| Consumer capability contract | PASS (reported) | /v1/capabilities response |
| Adapter-to-Consumer actual futures payload ingestion | NOT VERIFIED | Health/capability metadata does not prove a Consumer futures snapshot contains fresh values |
| Consumer data freshness/quality | NOT VERIFIED | No consumer futures-context payload or quality-state response sampled in this checkpoint |
| End-to-end correctness against broker source values | NOT VERIFIED | No independent value reconciliation performed |

## Next minimal validation

Read-only query only: inspect the actual Consumer futures-context product and its quality/freshness metadata for `A016C000`, using the documented Consumer API route already present in the running service. Do not assume a route; confirm the exact route from the repository's current Consumer API source before invoking it.

Do not run history/TR probes, REST OAuth requests, capture writers, scheduler/watchdog/recovery actions, or any order path. Keep execution disabled. Do not change Gateway environment, frozen contracts, feature weights/policies, or main.
