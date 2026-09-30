# Master Data Boundary v0.1

Date: 2026-09-30
Status: ARCHITECTURE DECISION RECORDED

## Decision

AI-Kiwoom-Gateway remains a broker-data infrastructure layer. It normalizes, validates and serves Kiwoom-derived market data through versioned consumer contracts. It must not become the general-purpose macro/alternative-data aggregator and must not contain Market Master or Trading Master strategy logic.

## Data flow

```text
Kiwoom REST/OpenAPI+
        |
        v
AI-Kiwoom-Gateway
(normalize / DQ / snapshot / consumer bundle)
        |------------------------------|
        v                              v
AI Market Master                 AI Trading Master
Market Data Context              Trading Data Input
        ^                              ^
        |                              |
External / alternative data      Optional Market Master context
(FX, rates, VIX, global indices,
macro/liquidity sources, etc.)
```

## Responsibilities

### AI-Kiwoom-Gateway
- Kiwoom source collection and normalization
- source metadata, timestamp semantics and DQ state
- Market / Sector / Stock / Futures compact snapshots
- versioned Consumer Bundle/API
- replay, continuity and local operational safety
- no strategy decisions
- no general external-data aggregation

### AI Market Master
- owns market-wide context assembly
- combines Gateway data with approved external/alternative sources
- owns source fallback policy for non-Kiwoom indicators
- preserves provenance, freshness and missing/stale state for every external source
- produces market/regime/context outputs, not broker execution

### AI Trading Master
- consumes normalized Gateway stock/futures/sector data directly where appropriate
- may consume Market Master output only as optional higher-level context
- must not require Market Master availability for basic data-contract integrity
- owns strategy, entry/exit, position-management and future execution decisions
- execution remains outside Gateway read-only v0.1

## Important maturity distinction

`Master process integration complete` means the Gateway-side adapter/schema/process contract has been verified. It does NOT mean the Market Master data coverage, Market Master engine, or Trading Master strategy engine is functionally complete.

Current practical state:
- Gateway local operating environment: complete for read-only v0.1, with several real-world evidence gates still pending
- Market Master: Gateway integration contract exists; data coverage and external/alternative-data work continues
- Trading Master: Gateway integration contract exists; application/strategy development remains early-stage
- Supabase/mobile relay: design ready, actual provisioning intentionally deferred

## Recommended implementation order

1. Keep Gateway local read-only v0.1 stable.
2. Build/complete Market Master data coverage and external-source fallback/context layer.
3. Build Trading Master application/strategy layers against the frozen Gateway consumer contract.
4. Validate Gateway + Market Master + Trading Master locally.
5. Complete remaining live-session / disconnect-reconnect / market-control operational evidence.
6. Provision Supabase and enable mobile read-only monitoring last.

## Change-control rule

Do not add a new source to AI-Kiwoom-Gateway merely because Market Master needs it. Add it to Gateway only if it is genuinely part of the Kiwoom/broker data contract or a shared infrastructure requirement. Otherwise keep the source adapter in the Market Master data-context layer (or a future explicitly separated shared data-hub if multiple independent consumers later justify one).
