# AI-Kiwoom-Gateway
## Kiwoom REST Read-only Collector Contract v0.1

Status: DESIGNED  
Date: 2026-09-24

## 1. Purpose

Collector preserves Kiwoom source truth and forwards it without strategy interpretation.

Collector must not perform Strategy Logic, feature calculation, participant inference, value interpolation, or execution.

## 2. Layer Boundary

```text
Kiwoom REST / Realtime
-> Read-only Collector
-> Raw Collector Event
-> Raw Store / Normalizer
-> Normalized Candidate
-> Data Quality Engine
-> Final Common Event
```

## 3. Source Naming

Use these meanings consistently:

```text
source          = KIWOOM
source_channel  = KIWOOM_REST | KIWOOM_OPENAPI_PLUS
source_endpoint = ka90005 | ka10063 | 0D | 0B | ...
transport       = REST | WEBSOCKET | OCX_REALTIME | OCX_TR
```

Examples:

```json
{"source":"KIWOOM","source_channel":"KIWOOM_REST","source_endpoint":"ka90005","transport":"REST"}
{"source":"KIWOOM","source_channel":"KIWOOM_REST","source_endpoint":"0D","transport":"WEBSOCKET"}
```

## 4. Initial Read-only Allowlist

```text
ka90005
ka10063
0D
0B
```

Order / cancel / modify / execution APIs remain blocked.

## 5. Raw Collector Event Minimum Fields

```text
collector_contract_version
collector_id
collector_sequence
capture_id
source
source_channel
source_endpoint
transport
capture_type
asset_class
market
symbol
request_id
subscription_id
source_time_raw
source_time
source_time_quality
received_at
capture_completed_at
transport_status
validation
payload_raw
metadata
```

## 6. Timestamp Policy

Keep separate:

- source_time: source event time if available
- received_at: Gateway receipt time
- normalized_at: later Normalizer completion time

```text
EXACT
DERIVED_DATE
RECEIVE_TIME_FALLBACK
MISSING
```

Fallback must never be mislabeled as exact.

## 7. Raw Preservation

Do not silently rename native fields, change units/signs, strip meaningful zeros, infer missing values, or convert source data into strategy meaning.

## 8. REST Rule

One REST response is one Raw Capture by default. Multi-row response remains intact until Normalizer expands rows.

## 9. Realtime Rule

0B/0D require connection state, subscription registry, reconnect, heartbeat, local sequence, gap diagnostics and resubscription.

Equal payload values alone are not proof of duplicate events.

## 10. Sequence

`collector_sequence` is monotonic receive order local to the Collector. It is not an exchange sequence and is not the Final Event Publisher `sequence`.

## 11. Gap Detection

Capability classes:

```text
SOURCE_SEQUENCE
HEARTBEAT
TRANSPORT
UNAVAILABLE
```

Do not invent DATA_GAP when source sequencing is unavailable.

## 12. Error Classes

```text
AUTH
RATE_LIMIT
TIMEOUT
TRANSPORT
API
PARSE
CONFIG
SUBSCRIPTION
INTERNAL
```

Errors and missing data must remain explicit.

## 13. Data Quality Boundary

Collector records facts such as parse status, payload presence, source-time presence and transport status. Final VERIFIED/PARTIAL/STALE/MISSING/INVALID judgment belongs to Data Quality Engine.

## 14. Security

Never persist API key, secret, access token, refresh token, password or full sensitive account credentials. Logs pass through secret sanitization.

## 15. Collector Output Types

```text
RAW_REST_RESPONSE
RAW_REALTIME_EVENT
CONNECTION_STATE
COLLECTOR_HEARTBEAT
COLLECTOR_ERROR
DATA_GAP
COLLECTION_SKIP
```

Canonical market events are created after normalization.

## 16. Completion Criteria

- raw capture for ka90005 / ka10063 / 0D / 0B
- timestamps and collector sequence
- reconnect / resubscribe
- sanitized errors
- read-only allowlist enforcement
- replayable raw capture
- deterministic Normalizer test input
