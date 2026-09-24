# AI-Kiwoom-Gateway
## Kiwoom REST Read-only Collector Contract v0.1

Status: DESIGNED  
Date: 2026-09-24

## 1. Purpose

Collector의 책임은 Kiwoom 원천 데이터를 안전하게 수집하고 원본성을 보존한 상태로 다음 계층에 전달하는 것이다.

Collector는 다음을 하지 않는다.

- Strategy Logic
- 매수/매도 판단
- 종목 선정
- Feature 계산
- 외국인/기관 행동 추론
- 누락값 보간
- 주문 실행

## 2. Layer Boundary

```text
Kiwoom REST / Realtime
        |
        v
Read-only Collector
- auth/connect
- request/subscribe
- raw capture
- minimal parse validation
- received timestamp
- local sequence
- status/error capture
        |
        v
Raw Collector Event
        |
        v
Normalizer
        |
        v
Data Quality Engine
        |
        v
Snapshot / Storage / Feature
```

Principle:

```text
Collector    = Source Truth preservation
Normalizer   = semantic/type/unit normalization
Data Quality = usability judgment
Feature      = derived analytical values
Engine       = decision logic
```

## 3. Initial Sources

| Source | Transport | Mode | Intended use |
|---|---|---|---|
| ka90005 | REST | POLL | program trading flow |
| ka10063 | REST | POLL | intraday investor flow |
| 0D | WebSocket | SUBSCRIBE | stock orderbook |
| 0B | WebSocket | SUBSCRIBE | stock trades |

## 4. Read-only Allowlist

Allowed source IDs:

```text
ka90005
ka10063
0D
0B
```

Execution/order/cancel/modify APIs are outside v0.1 and must be blocked.

## 5. Raw Collector Event

Minimum fields:

```text
collector_contract_version
collector_id
collector_sequence
capture_id
source
source_channel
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
- received_at: Gateway receive time
- normalized_at: created later by Normalizer

source_time_quality:

```text
EXACT
DERIVED_DATE
RECEIVE_TIME_FALLBACK
MISSING
```

Fallback time must never be mislabeled as exact source time.

## 7. Raw Preservation

Collector must not silently:

- rename native fields
- change units
- change signs
- strip meaningful zeros
- infer missing values
- convert values into strategy meaning

Raw payload is preserved first. Canonical conversion is a Normalizer responsibility.

## 8. REST Rule

One REST response is one raw capture by default. Multi-row response bodies remain intact at Collector level. Row-level canonical events may be created by Normalizer.

## 9. Realtime Rule

0B/0D require:

- connection state
- subscription registry
- reconnect
- heartbeat
- local sequence
- gap diagnostics
- resubscription

Repeated equal values are not sufficient proof of duplicate events.

For 0B, same price + quantity + time is not sufficient for deduplication.

## 10. Local Sequence

Each Collector maintains a monotonically increasing local sequence for:

- receive-order preservation
- replay
- crash analysis
- gap investigation
- deterministic testing

collector_sequence is not an exchange sequence.

## 11. Gap Detection

Capability classes:

```text
SOURCE_SEQUENCE
HEARTBEAT
TRANSPORT
UNAVAILABLE
```

Do not invent DATA_GAP when source sequencing is unavailable. Record only observable connection loss or verified sequence discontinuity.

## 12. Connection State

```text
INIT
AUTHENTICATING
READY
DEGRADED
DISCONNECTED
RECONNECTING
STOPPED
FAILED
```

State changes are recorded as events.

## 13. Error Classes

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

Errors and missing data must not be hidden as normal values.

## 14. Retry

Retryable examples:

- temporary timeout
- temporary network failure
- temporary provider failure
- rate-limit backoff when allowed

Non-retryable examples:

- invalid parameter
- unknown endpoint
- schema/configuration mismatch
- programming error

Same logical REST request keeps request_id while attempt count changes.

## 15. Data Quality Boundary

Collector supplies facts such as:

```text
parse_ok
payload_present
source_time_present
transport_status
last_success_at
```

Final VERIFIED / PARTIAL / STALE / MISSING / INVALID judgment belongs to Data Quality Engine.

## 16. Security

Never persist:

- API key
- secret
- access token
- refresh token
- passwords
- full sensitive account credentials

Logs pass through secret sanitization.

## 17. Collector Output Types

v0.1 Collector output is limited to:

```text
RAW_REST_RESPONSE
RAW_REALTIME_EVENT
CONNECTION_STATE
COLLECTOR_HEARTBEAT
COLLECTOR_ERROR
DATA_GAP
COLLECTION_SKIP
```

Canonical market events are produced after normalization.

## 18. Completion Criteria

- ka90005 raw capture
- ka10063 raw capture
- 0D realtime capture
- 0B realtime capture
- received_at/source_time/local sequence tracking
- reconnect and resubscribe
- sanitized error events
- read-only allowlist enforcement
- raw replay support
- deterministic normalization test input

## 19. Explicitly Deferred

Not fixed in this document:

- collection interval
- stale threshold
- detailed native field map
- SQLite schema
- Feature definitions
- Trading Logic
- Execution Logic
