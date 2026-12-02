# Intraday Gateway Read-only Health Check — 2026-10-12

## Scope
Sanitized operator-provided PowerShell output. This records endpoint reachability only; it does not claim live market-data freshness or event delivery.

## Observed results
- Local TCP listener on port 18766: PID 2888, process `python`.
- Local TCP listener on port 18765: PID 4, process `System` (may be HTTP.sys; this alone is not a fault).
- `GET http://127.0.0.1:18765/health`: reachable, `ok=true`, `state=READY`, `connected=true`.
- `GET http://127.0.0.1:18765/status`: reachable, `state=READY`, `connected=true`.
- `GET http://127.0.0.1:18766/health`: reachable, `status=READY`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, `feature_usage_class=RESEARCH`.

## Not yet established
The queried endpoints did not return Adapter sequence, last realtime timestamp, realtime registration, Consumer `has_data`, generation/snapshot generation, or source/received timestamps. Therefore this output does not establish that live futures trade/orderbook events are arriving, fresh, or usable.

## Next read-only verification
Query the Adapter's bounded realtime event buffer with `GET /futures/realtime/events?after=0&limit=5`; inspect only event count, sequence and event types/timestamps. Then query Consumer `/v1/capabilities` and `/v1/bundle/futures/A016C000` (if these paths are exposed by the running version) to inspect readiness, constraints, generation and freshness. Use GET only; do not call account, balance, position, order, amend, cancel, or execution paths. Do not restart/relogin the shared runtime.

## Safety invariants
- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- No live trading or order paths.
- This checkpoint records operator-provided status output, not an independent remote query by the assistant.
