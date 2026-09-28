# AI-Kiwoom-Gateway
## Data Quality Policy v0.1

Status: FROZEN
Date: 2026-09-28

## 1. Responsibility

Data Quality Engine evaluates whether a Normalized Candidate is usable by downstream consumers.

```text
Normalized Candidate
-> Data Quality Engine
-> Final Common Event
```

It does not perform market or trading judgment.

## 2. Object States

```text
VERIFIED
PARTIAL
STALE
MISSING
INVALID
```

Decision precedence:

```text
INVALID
> MISSING
> STALE
> PARTIAL
> VERIFIED
```

## 3. Field Criticality

```text
IDENTITY
CORE_REQUIRED
CORE_OPTIONAL
CONTEXT
RESEARCH
```

Research-field failure must not automatically invalidate a core object.

## 4. Field Status

```text
OK
MISSING
NULL
INVALID
STALE
UNVERIFIED
NOT_APPLICABLE
```

## 5. Gate Action

```text
ACCEPT
DEGRADED
BLOCK
```

Default mapping:

```text
VERIFIED -> ACCEPT
PARTIAL  -> DEGRADED
STALE    -> DEGRADED or BLOCK by age
MISSING  -> BLOCK
INVALID  -> BLOCK
```

## 6. Freshness

Use separate `stale_after` and `block_after` thresholds. Very old data remains STALE and may be BLOCKed; it is not relabeled as MISSING merely because it is old.

Age basis priority:

1. reliable source_time
2. received_at
3. UNKNOWN

Track separately:

- age_ms
- delivery_latency_ms

## 7. Initial Freshness Profiles

These are Gateway v0.1 policy defaults, not Kiwoom official limits.

```yaml
PROGRAM_FLOW:
  REGULAR: {stale_after_sec: 15, block_after_sec: 60}
  CLOSING: {stale_after_sec: 10, block_after_sec: 30}

INVESTOR_FLOW:
  REGULAR: {stale_after_sec: 30, block_after_sec: 120}
  CLOSING: {stale_after_sec: 15, block_after_sec: 60}

LIVE_ORDERBOOK:
  REGULAR: {stale_after_sec: 3, block_after_sec: 10}

LIVE_TRADE:
  REGULAR: {stale_after_sec: 15, block_after_sec: 60}
```

## 8. Event vs Cached Snapshot Quality

A historical event does not become stale retroactively. Freshness applies when a value is reused as current state.

```text
TRADE_PRINT event at 12:30:00 -> quality at event time
Latest Trade Snapshot reused at 12:31:10 -> may be STALE
```

## 9. Realtime Connection vs Event Silence

No trade/orderbook update does not itself prove feed failure.

Track independently:

- transport heartbeat
- subscription state
- last market event time

Connection quality:

```text
HEALTHY
DEGRADED
DISCONNECTED
RECONNECTING
UNKNOWN
```

## 10. Continuity

```text
CONTIGUOUS
GAP_DETECTED
RESET_REQUIRED
UNKNOWN
NOT_APPLICABLE
```

After a verified gap, current snapshot may be usable while sequential features such as OFI/CVD require reset.

```text
B
[gap]
C -> new baseline
D -> first valid post-reset delta
```

Never compute B->C sequential features across the gap.

## 11. Source Verification Cap

Verification states:

```text
DIRECT_RUNTIME
SPEC_VERIFIED
SPEC_MIRROR_VERIFIED
PENDING_DIRECT_RUNTIME
UNVERIFIED
HOLD
```

Conservative v0.1 caps:

```text
DIRECT_RUNTIME          -> VERIFIED allowed
SPEC_VERIFIED           -> max PARTIAL
SPEC_MIRROR_VERIFIED    -> max PARTIAL
PENDING_DIRECT_RUNTIME  -> max PARTIAL
UNVERIFIED              -> max PARTIAL
HOLD                    -> MISSING/HOLD semantics
```

ka90005, ka10063, realtime 0B/0D, OpenAPI+ futures, Market Snapshot aggregate paths and six representative Sector Snapshot paths completed Production DIRECT_RUNTIME validation on 2026-09-28 and may reach VERIFIED when their candidates are otherwise valid. ka90005 additionally requires linked valid Production-series freshness/progression evidence; a DIRECT_RUNTIME flag alone is insufficient. For 0B/0D, CONTIGUOUS is transport/reconnect continuity only because no provider sequence is available. OpenAPI+ futures continuity is AdapterSequence/no-overflow scoped. Sector DIRECT_RUNTIME promotion is limited to the representative paths explicitly recorded in the registry and validation evidence.

## 12. Structural / Semantic Validation

Evaluate in this order:

1. structural validity
2. identity validity
3. required-field presence
4. parsing / semantic validity
5. source verification
6. timestamp / freshness
7. transport / continuity
8. cross-field anomaly checks
9. object quality state
10. gate action

## 13. Anomalies

Severity:

```text
INFO
WARNING
CRITICAL
```

Do not auto-repair a suspicious value and then mark it VERIFIED.

## 14. No Silent Reuse

Old values may be retained only with their original source time and explicit STALE state. Missing source data must not be filled with zero.

## 15. Composite Snapshot Quality

Composite snapshots expose component quality separately, for example:

```json
{
  "index": "VERIFIED",
  "breadth": "VERIFIED",
  "program_flow": "STALE",
  "investor_flow": "PARTIAL"
}
```

Overall quality is criticality-based, not a simple average and not blindly equal to the worst research field.

## 16. Quality vs Confidence

Data Quality measures data usability. It is not analytical confidence. Gateway must not invent signal-confidence percentages.

## 17. Metrics

Track at minimum:

- verified / partial / stale / missing / invalid totals
- normalization failures
- source latency and event age
- gap / reconnect / subscription recovery counts
- REST skip / timeout counts
