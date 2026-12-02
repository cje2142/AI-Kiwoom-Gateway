# Intraday Read-Only Consumer Bundle Verification — 2026-10-12

## Evidence source
Operator-provided PowerShell output from local GET-only requests on the user's Windows host. The assistant did not directly query the host. No write, restart, relogin, account, balance, position, order-history, order placement, amend, or cancel endpoint was called.

## Adapter event buffer
Request: GET /futures/realtime/events?after=0&limit=5

- event_count: 5
- oldest_sequence: 89427
- latest_sequence: 95075
- overflow_detected: false
- Returned event types include FUTURES_TRADE_RAW and FUTURES_ORDERBOOK_RAW for A016C000.
- Sample event source verification: VERIFIED_DIRECT_FID_REGISTRY
- ExecutionEnabled reported false on the returned events.

This confirms a non-empty recent buffer sample and observed trade/orderbook raw events. It does not prove every sequence in the full range was consumed without loss, nor independently verify the whole session.

## Consumer capabilities
Request: GET /v1/capabilities

- read_only: true
- execution_enabled: false
- localhost_only_runner: true
- broker_native_fields_exposed: false
- raw_market_stream_exposed: false
- consumer_bundle: AVAILABLE
- futures_context: AVAILABLE
- quality_state: AVAILABLE
- feature default usage class: RESEARCH
- automatic promotion: false

## Futures Consumer bundle
Request: GET /v1/bundle/futures/A016C000

- readiness.state: READY
- readiness meaning: DATA_READINESS_ONLY_NOT_TRADING_ACTION
- generation: 69645
- snapshot_generation: 69645
- continuity_status: CONTIGUOUS
- latest event gates: FUTURES_TRADE_PRINT=ACCEPT; FUTURES_ORDERBOOK_SNAPSHOT=ACCEPT
- trade and orderbook quality: VERIFIED
- snapshot time: 2026-10-12T01:22:11.142134+00:00
- quality source times: 2026-10-12T10:22:10+09:00 and 2026-10-12T10:22:11+09:00
- participant flow fields: null; verification_status=HOLD
- feature usage class: RESEARCH
- read_only=true; execution_enabled=false

Research features (including OFI and top-book imbalance) are not execution authorization and must not independently determine trade direction. Null/HOLD participant-flow data must not be treated as valid evidence.

## Decision
- Observed: Adapter event buffer non-empty; Consumer capabilities and bundle endpoint returned; bundle reports READY with matching generation fields and accepted trade/orderbook gates.
- Not established: full-session losslessness, independent data provenance beyond the returned fields, downstream consumer adoption, or trading readiness.
- No restart/relogin is justified by this evidence. Preserve the existing session and safety controls.
- Safety invariants remain read_only=true, execution_enabled=false, orders_authorized=false.
- No production runtime change is proposed by this checkpoint.
