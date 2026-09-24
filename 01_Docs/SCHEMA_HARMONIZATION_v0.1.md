# AI-Kiwoom-Gateway
## Schema Harmonization v0.1

Status: DESIGNED  
Date: 2026-09-24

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
{"source":"KIWOOM","source_channel":"KIWOOM_OPENAPI_PLUS","source_endpoint":"선물시세","transport":"OCX_REALTIME"}
```

Do not use `source_channel = ka90005`.

## 3. New Schemas

Add:

```text
02_Schemas/normalized_candidate_v0.1.json
02_Schemas/quality_report_v0.1.json
```

`normalized_candidate` is the Normalizer output before final Data Quality. `quality_report` is the evidence attached to a Final Common Event.

## 4. Common Event Envelope

Final Common Event now includes:

- candidate_id
- source_endpoint
- transport
- nullable symbol
- nullable source_time
- source_time_quality
- data_quality
- quality_report
- lineage

`sequence` is explicitly the Final Event Publisher sequence.

`lineage.collector_sequence` preserves Raw receive order.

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

## 7. Snapshot Relationship

`market_snapshot_v0.1.json`, `stock_snapshot_v0.1.json`, and `futures_context_v0.1.json` remain payload schemas. Envelope metadata is not duplicated into payloads.

Composite quality belongs in `quality_report.component_quality`.

## 8. Compatibility

No production collector/runtime exists yet. This is a v0.1 draft harmonization before Contract Freeze, so a v0.2/v1.0 bump is not required at this checkpoint.

After first validated runtime sample and v0.1 Contract Freeze, breaking changes must follow versioning rules.
