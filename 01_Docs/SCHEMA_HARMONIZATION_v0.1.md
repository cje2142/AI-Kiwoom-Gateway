# AI-Kiwoom-Gateway
## Schema Harmonization v0.1

Status: FROZEN
Date: 2026-09-28

## 1. Official Pipeline

```text
Kiwoom
-> Raw Collector Event
-> Raw Store
-> Normalizer
-> Normalized Candidate
-> Data Quality Engine
-> Final Common Event
-> Event Publisher
-> Snapshot Builder / Feature Engine
-> Consumer Bundle
-> AI Market Master / AI Trading Master
```

Each stage has a separate responsibility and version boundary.

## 2. Source Naming

The following meanings are fixed:

```text
source          = provider
source_channel  = provider access channel
source_endpoint = actual TR / realtime type
transport       = communication mechanism
```

Examples:

```json
{"source":"KIWOOM","source_channel":"KIWOOM_REST","source_endpoint":"ka90005","transport":"REST"}
{"source":"KIWOOM","source_channel":"KIWOOM_REST","source_endpoint":"0B","transport":"WEBSOCKET"}
{"source":"KIWOOM","source_channel":"KIWOOM_OPENAPI_PLUS","source_endpoint":"openapi_plus.futures.trades","transport":"OCX_REALTIME"}
```

Do not use a TR/realtime ID as source_channel.

## 3. v0.1 Schemas

Core:
- `normalized_candidate_v0.1.json`
- `quality_report_v0.1.json`
- `common_event_envelope_v0.1.json`

Consumer payloads:
- `stock_snapshot_v0.1.json`
- `futures_context_v0.1.json`
- `market_snapshot_v0.1.json`
- `sector_snapshot_v0.1.json`
- `consumer_bundle_v0.1.json`

Raw/replay/runtime supporting contracts remain separately versioned.

## 4. Common Event Envelope

Final Common Event includes:

- candidate_id
- source_endpoint
- transport
- nullable symbol
- nullable source_time
- source_time_quality
- data_quality
- quality_report
- lineage

`sequence` is the Final Event Publisher sequence.
`lineage.collector_sequence` preserves Raw receive order.
`lineage.store_sequence` preserves Gateway-global Raw ingest order.

## 5. Nullable Identity/Time

Market-wide events may use `symbol = null`.

When source time is unavailable:

```json
{"source_time": null, "source_time_quality": "MISSING"}
```

Do not create fake symbols or silent time fallbacks.

## 6. Data Quality Separation

```text
Normalized Candidate
  has normalization status
  has no final data_quality

Final Common Event
  has data_quality
  has quality_report
```

Quality Report freshness/age semantics are part of the frozen contract and must
match endpoint-specific DQ outputs.

## 7. Snapshot Relationship

Snapshot schemas are payload contracts. Envelope metadata is not duplicated into
payload schemas.

Market and Sector snapshots may contain component_status/data_quality summaries
because they are composite consumer payloads built from multiple Final Events.

Consumer Bundle adds readiness and read-only constraints around those snapshots.

## 8. Production Validation State

Production runtime now exists and has been explicitly reviewed for the required
v0.1 read-only paths:

- ka90005 PROGRAM_FLOW
- ka10063 STOCK_INVESTOR_FLOW
- realtime 0B/0D
- OpenAPI+ futures trade/orderbook
- ka20001/ka10051 Market Snapshot aggregate paths
- representative ka20001/ka10051 Sector Snapshot paths

Market Snapshot KOSPI/KOSDAQ bundles reached READY.
Six representative Sector Snapshot bundles reached READY.

Execution/order capability remains disabled and outside this schema freeze.

## 9. Freeze Rule

The final contract-consistency tests, Production snapshot-schema validation and full regression passed on 2026-09-28. This document is frozen for v0.1.

After the v0.1 Contract Freeze commit:

- breaking contract changes require a major version
- additive optional contract changes require a minor version
- unsupported major versions must be rejected, not guessed
- RESEARCH feature semantics do not become trading signals through schema freeze
