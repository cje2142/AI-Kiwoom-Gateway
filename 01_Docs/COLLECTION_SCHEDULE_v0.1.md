# AI-Kiwoom-Gateway
## Collection Schedule & Event Policy v0.1

Status: DESIGNED  
Date: 2026-09-24

## 1. Purpose

Defines collection mode, cadence, market-state behavior, request scheduling, rate limiting and realtime subscription scope for:

```text
ka90005
ka10063
0D
0B
```

## 2. Core Architecture

```text
Scheduler
   |
   v
Central Request Queue
   |
   v
Global REST Rate Limiter
   |
   v
REST Collector
```

Desired interval is not a guaranteed call interval.

## 3. Market States

```text
OFFLINE
PRE_OPEN
REGULAR
CLOSING
POST_CLOSE
HOLIDAY
UNKNOWN
```

UNKNOWN must use conservative behavior: no aggressive polling and no new realtime subscription expansion.

## 4. Initial REST Cadence

These are initial operating defaults, not claims about Kiwoom official per-TR limits.

### ka90005

```yaml
PRE_OPEN: 30s
REGULAR: 5s
CLOSING: 3s
POST_CLOSE: one_final_capture
OFFLINE: disabled
```

### ka10063

```yaml
PRE_OPEN: 60s
REGULAR: 10s
CLOSING: 5s
POST_CLOSE: one_final_capture
OFFLINE: disabled
```

Final production cadence must be validated against actual API behavior, freshness and provider limits.

## 5. Central Rate Limiter

All REST calls share one rate-control authority.

Priorities:

```text
P0 SYSTEM
P1 CRITICAL_MARKET
P2 ACTIVE_TRADING
P3 CONTEXT
P4 RESEARCH
```

Research traffic must not consume capacity ahead of operational market collection.

## 6. Overlap Policy

Same TR must not accumulate stale overlapping requests.

Default:

```text
previous request pending
-> SKIP_OVERLAP
```

Principle:

```text
Freshness > Poll Count
```

Skipped scheduled collections are explicitly recorded.

Skip reasons:

```text
RATE_LIMIT
PREVIOUS_REQUEST_PENDING
MARKET_CLOSED
COLLECTOR_NOT_READY
AUTH_NOT_READY
BACKOFF_ACTIVE
MANUAL_PAUSE
```

## 7. Realtime 0B / 0D

0B and 0D are event-driven subscriptions, not polling emulation.

```text
connect
-> REG
-> realtime event
-> raw capture
-> local storage / normalizer
```

## 8. Raw Storage Policy

### 0B

Goal: lossless raw capture of received trade events.

Do not sample or deduplicate solely by same price/quantity/time.

### 0D

Goal: preserve received raw orderbook snapshots locally.

High-volume raw data is local storage. Upper engines receive normalized Snapshot/Feature outputs rather than the whole raw stream.

## 9. Subscription Scope

Realtime is not enabled for the full universe by default.

```text
Tier A: Active Position
Tier B: Active Candidate
Tier C: Watchlist
Tier D: Universe
```

Default v0.1 subscription:

```text
Tier A + Tier B
```

Tier C optional. Tier D full-market tick/orderbook collection is not a default v0.1 behavior.

## 10. Dynamic Subscription

Consumer may request subscription intent, but Gateway performs the actual REG/REMOVE operation.

Minimum request context:

```text
request_type
consumer
symbols
channels
reason
requested_at
```

## 11. Reconnect

```text
CONNECTED
-> DEGRADED
-> DISCONNECTED
-> RECONNECTING
-> CONNECTED
-> RESUBSCRIBING
-> READY
```

Subscription Registry is restored after reconnect. Lost intervals are marked, not silently reconstructed.

## 12. Heartbeat

Distinguish:

```text
transport heartbeat
connection state
market event activity
```

No market event does not automatically mean connection failure.

## 13. Stale Boundary

Scheduler records last successful collection time but does not assign final STALE state. That is a Data Quality Engine responsibility.

## 14. Backoff

Initial policy:

```text
attempt 1: short retry
attempt 2: 1s class backoff
attempt 3: 2s class backoff
attempt 4+: scheduler-controlled DEGRADED handling
```

Rate-limit errors must not cause tight retry loops.

## 15. Authentication

Token lifecycle belongs to Authentication Manager, not individual collectors.

Token values must not be logged or placed in events.

## 16. Session Capture

On entering REGULAR:

```text
Immediate Initial Capture
-> normal periodic schedule
```

On market close:

```text
Final Capture
capture_reason = MARKET_CLOSE_FINAL
```

Gateway startup during market hours immediately performs Initial Capture rather than waiting for the next periodic boundary.

## 17. Capture Reasons

```text
INITIAL
SCHEDULED
MARKET_CLOSE_FINAL
MANUAL_VALIDATION
RECOVERY
REPLAY
```

## 18. Current v0.1 Config Intent

```yaml
ka90005:
  regular_interval_sec: 5
  overlap_policy: SKIP

ka10063:
  regular_interval_sec: 10
  overlap_policy: SKIP

0B:
  storage: RAW_ALL_RECEIVED
  scope: [ACTIVE_POSITION, ACTIVE_CANDIDATE]

0D:
  storage: RAW_ALL_RECEIVED
  scope: [ACTIVE_POSITION, ACTIVE_CANDIDATE]

rate_limiter:
  mode: CENTRAL

execution:
  enabled: false
```

## 19. Values Not Yet Fixed

Must be validated later:

- max REST requests/sec
- burst limit
- maximum realtime subscriptions
- maximum event throughput
- disk write throughput
- raw retention period
