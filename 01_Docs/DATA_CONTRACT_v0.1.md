# Data Contract v0.1

Status: FROZEN / 2026-09-28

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

## 7. v0.1 Runtime Event Types

Market:
- PROGRAM_FLOW
- MARKET_INDEX_BREADTH
- MARKET_INVESTOR_FLOW

Sector:
- SECTOR_INDEX
- SECTOR_INVESTOR_FLOW

Equity realtime:
- TRADE_PRINT
- ORDERBOOK_SNAPSHOT

Equity investor context:
- STOCK_INVESTOR_FLOW

Futures realtime:
- FUTURES_TRADE_PRINT
- FUTURES_ORDERBOOK_SNAPSHOT

Snapshots/features are consumer payloads built from Final Common Events; they are not broker event types.

System/transport state remains an internal runtime concern unless separately versioned into the public event contract.

## 8. Payload Schemas

Consumer snapshot schemas remain payload-only contracts. Envelope metadata and quality metadata are not duplicated inside payload schemas.

## 9. Feature Publication

Raw fields may be retained locally, but consumers should prefer compact versioned normalized features. Feature definitions must be independently validated.

## 10. Compatibility

The required v0.1 read-only runtime paths have Production validation evidence and the contract is frozen at v0.1.

After the v0.1 Contract Freeze commit:

- breaking schema change -> major version
- additive optional change -> minor version
- clarifying documentation or non-semantic bug fix -> patch/revision only when contract shape is unchanged
- unsupported major versions must be rejected, not guessed

Execution/order capability is outside this read-only v0.1 contract and remains disabled/not authorized.
