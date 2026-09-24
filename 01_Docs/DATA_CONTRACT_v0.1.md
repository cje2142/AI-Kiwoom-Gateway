# Data Contract v0.1

## Objective

Provide a stable contract between AI-Kiwoom-Gateway and AI Market Master / AI Trading Master regardless of whether the source is Kiwoom REST or OpenAPI+.

## 1. Common event envelope

Required fields:

- schema_version
- event_id
- sequence
- source
- source_channel
- event_type
- asset_class
- symbol
- market
- source_time
- received_at
- normalized_at
- data_quality
- payload

## 2. Timestamp policy

Store separately:
- source_time: timestamp supplied/derived from broker event
- received_at: local gateway receipt time
- normalized_at: normalization completion time

Default business timezone: Asia/Seoul.
Persist ISO-8601 timestamps with timezone whenever possible.

## 3. Data quality

Allowed states:
- VERIFIED
- PARTIAL
- STALE
- MISSING
- INVALID

Each normalized object may also carry:
- age_ms
- missing_fields
- stale_fields
- validation_notes

No silent stale reuse.

## 4. Source channels

Initial values:
- KIWOOM_REST
- KIWOOM_OPENAPI_PLUS

Consumers may filter by event type but should not branch strategy logic on broker-native fields.

## 5. Initial event types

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

## 6. Feature publication rule

Raw fields can be retained locally, but upstream consumers should prefer compact normalized features, for example:
- OFI
- Trade Imbalance
- Microprice
- spread
- execution pressure
- relative strength
- futures pressure components

Feature definitions must be versioned and independently validated.

## 7. Compatibility

Breaking schema changes:
- increment major schema version

Additive optional fields:
- minor version update

Consumers must reject unsupported major versions rather than guessing.
