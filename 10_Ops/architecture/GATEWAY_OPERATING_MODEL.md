# Gateway Operating Model — Central Connectivity, Local Data Ownership

## Decision
Adopt a hub-and-spoke responsibility model:
- `AI-Kiwoom-Gateway` is the sole owner of shared Kiwoom authentication/session observation, Adapter lifecycle, localhost transport/API availability, health checks, connection-state reporting, raw event reception/buffering, and controlled recovery workflows.
- Each consumer project owns its own data selection, domain-specific persistence/feature derivation, freshness/quality gates for its use case, analysis readiness, and output/dashboard semantics.
- Gateway exposes stable, versioned, read-only contracts and infrastructure-quality metadata. It does not become the owner of Futures Master or Market Master analysis policies.

## Gateway responsibilities
1. Connection/session state observation and login-required detection; do not assume unattended login can always be completed without interactive user action.
2. One lifecycle owner for the shared Adapter; prevent duplicate processes and detect stale/mismatched PID/port state.
3. Health checks for Adapter and Consumer API reachability, process identity, localhost ports, last callback time/count, callback type/symbol, event-buffer sequence/overflow, and logs.
4. Safe recovery orchestration: classify failure first, capture diagnostics, only restart if policy/confirmation authorizes it, then verify post-start state. Never blindly loop restart.
5. Transport/data-plane reliability: receive and buffer events, preserve source/time/sequence, provide gap/overflow signals, use bounded/observable APIs.
6. Publish a status contract with explicit distinctions: connected, subscription registered, callback observed, parsed event observed, consumer ingested, data fresh, consumer-specific readiness.
7. Versioning, diagnostics, backups, runbooks, synthetic tests and operational checkpoint documentation.

## Consumer responsibilities
- Select only necessary symbols, event types, endpoints, sampling rates, retention, and data bundles for each project.
- Own local data storage/caches, feature computation, domain-specific field mappings where appropriate, null semantics, freshness thresholds, market-session gating, validation evidence and readiness decisions.
- Fail closed for missing/stale/malformed data; never turn null into zero unless the domain contract explicitly defines it.
- Keep data-use classes (e.g. RESEARCH) and confidence/promotion policies local to the project.
- Provide feedback to Gateway when a transport/API capability or common event contract is insufficient, without taking ownership of the shared Adapter lifecycle.

## Shared contract and safety
- Gateway remains localhost-only as configured and consumers use read-only APIs.
- `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- Consumers must not start/stop/replace/deploy the shared Adapter; they request diagnosis or recovery through the Gateway's controlled operations process.
- A healthy connection is not equivalent to observed raw callbacks; raw callbacks are not equivalent to parsed events; parsed events are not equivalent to fresh/complete consumer data; and none of these authorizes a trading decision.
- Never fabricate, infer, or silently substitute missing fields. Preserve timestamps, event type, symbol, source, sequence and continuity indicators.
- Interactive login or security prompts may require user input; automation must report the waiting state instead of trying to bypass security controls.
- Recovery must be idempotent and duplicate-safe, with bounded retries/backoff and a post-recovery health/data verification.

## Implementation order
1. Formalize state model and consumer-facing API contract.
2. Add a read-only diagnostic/status summary and structured failure classification.
3. Inspect the current trade-print gap and prove where the event disappears before any registration changes/restarts.
4. Add duplicate prevention, stale-PID/port conflict, login-required, and recovery verification tests.
5. Add a scheduled/manual watchdog only after its behavior is tested: detect -> capture evidence -> classify -> optional approved recovery -> verify -> report.
6. Add consumer conformance tests using synthetic snapshots/events; do not require live data for deterministic CI.
7. Document ownership/runbooks and link both child project handoff references to this canonical policy.

## Current evidence motivating the policy (2026-10-12)
- Gateway status reported READY and Connected=true; raw futures orderbook callbacks increased 38 -> 62 in about 10.8 seconds.
- Adapter event endpoint returned FUTURES_ORDERBOOK_RAW events for A016C000.
- Consumer context, quality, features and bundle endpoints responded.
- Orderbook quality was VERIFIED/ACCEPT/CONTIGUOUS, while the futures bundle remained DEGRADED because FUTURES_TRADE_PRINT_MISSING; multiple trade-related fields were null.
- Therefore the current problem should be investigated at event registration/callback/mapping/consumer-ingestion boundaries; the gateway's connection path alone is not the whole readiness condition.

## Explicit non-goals
- No strategy selection, predictive signals, trade authorization or order execution.
- No consumer project controls Adapter lifecycle.
- No blind automatic restarts, credentials bypass, or deployment of binaries by this policy.


## Child-project contract reference
- AI-Futures-Trading-Master current handoff: https://github.com/cje2142/AI-Futures-Trading-Master/blob/main/docs/integrations/KIWOOM_GATEWAY_STATUS_2026-10-12.md
- AI-Trading-Market-Master current handoff: https://github.com/cje2142/AI-Trading-Market-Master/blob/main/docs/integrations/KIWOOM_GATEWAY_STATUS_2026-10-12.md
