# Data Contract v0.1

## Objective

Provide a stable contract between AI-Kiwoom-Gateway and AI Market Master / AI Trading Master regardless of source adapter.

## 1. Official Data Stages

```text
Raw Collector Event
-> Normalized Candidate
-> Final Common Event
-> Snapshot / Feature
```

These are distinct contracts.

## 2. Source Identity

```text
source          = provider, currently KIWOOM
source_channel  = KIWOOM_REST | KIWOOM_OPENAPI_PLUS
source_endpoint = actual TR/realtime type
transport       = REST | WEBSOCKET | OCX_REALTIME | OCX_TR
```

## 3. Normalized Candidate

Normalizer output uses `normalized_candidate_v0.1.json`. It does not contain final Data Quality.

## 4. Final Common Event Envelope

Required semantic fields:

- schema_version
- event_id
- candidate_id
- sequence
- source
- source_channel
- source_endpoint
- transport
- event_type
- asset_class
- symbol (nullable for market-wide events)
- market
- source_time (nullable)
- source_time_quality
- received_at
- normalized_at
- data_quality
- quality_report
- lineage
- payload

`sequence` is the Final Event Publisher sequence. Raw receive order remains in `lineage.collector_sequence`.

## 5. Timestamp Policy

Store separately:

- source_time
- received_at
- normalized_at

Business timezone: Asia/Seoul.

```text
source_time_quality:
EXACT
DERIVED_DATE
RECEIVE_TIME_FALLBACK
MISSING
```

No silent stale/time reuse.

## 6. Data Quality

Object states:

```text
VERIFIED
PARTIAL
STALE
MISSING
INVALID
```

Final events also include a structured `quality_report` with gate action, freshness, source verification, continuity and field/component diagnostics.

## 7. Initial Event Types

Market:
- MARKET_INDEX
- MARKET_BREADTH
- INVESTOR_FLOW
- PROGRAM_FLOW

Sector/stock:
- SECTOR_SNAPSHOT
- STOCK_QUOTE
- STOCK_OHLCV
- STOCK_INVESTOR_FLOW

Microstructure:
- ORDERBOOK_SNAPSHOT
- TRADE_PRINT
- MICROSTRUCTURE_FEATURE

Derivatives:
- FUTURES_QUOTE
- FUTURES_TRADE
- FUTURES_CONTEXT

System:
- HEARTBEAT
- CONNECTION_STATE
- DATA_GAP

## 8. Payload Schemas

Consumer snapshot schemas remain payload-only contracts. Envelope metadata and quality metadata are not duplicated inside payload schemas.

## 9. Feature Publication

Raw fields may be retained locally, but consumers should prefer compact versioned normalized features. Feature definitions must be independently validated.

## 10. Compatibility

Until first validated runtime sample, v0.1 remains pre-freeze draft. After v0.1 Contract Freeze:

- breaking schema change -> major version
- additive optional change -> minor version
- unsupported major versions must be rejected, not guessed
