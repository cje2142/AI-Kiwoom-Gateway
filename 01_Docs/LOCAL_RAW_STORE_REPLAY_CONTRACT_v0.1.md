# AI-Kiwoom-Gateway
## Local Raw Store & Replay Contract v0.1

Status: DESIGNED  
Date: 2026-09-24

## 1. Goal

The local storage layer preserves Source Truth and supports crash recovery, replay, Normalizer regression, Data Quality re-validation and future feature recalculation.

## 2. Hybrid Store

```text
SQLite
- sessions
- metadata
- low-frequency REST/system Raw
- segment catalog
- replay state
- validation/audit

NDJSON rolling segments
- high-frequency 0B/0D Raw
- future realtime streams
```

High-frequency realtime Raw must not be stored long-term as one SQLite row per event by default.

## 3. Immutable Raw

Raw data is append-only. Source errors are never corrected in-place. Corrections occur through newer Field Map / Normalizer / Quality Policy versions.

## 4. Sequence Model

```text
collector_sequence = per-collector receive order
store_sequence     = gateway-global raw ingest order
sequence           = final event publisher order
```

store_sequence is monotonic and unique, but gaps are allowed and sequence numbers are never reused.

The Storage Writer reserves ranges atomically from SQLite and consumes them in memory to avoid per-event allocator writes.

## 5. Storage Writer

```text
Collectors
-> Central Storage Queue
-> Single Storage Writer
   -> SQLite for REST/system
   -> NDJSON segments for realtime
   -> SQLite segment catalog
```

SQLite default: WAL, foreign keys on, single writer.

## 6. Raw Integrity

Each stored payload carries SHA-256 over the actual stored payload bytes. Hash equality is not duplicate proof.

Closed segments record event count, first/last store_sequence, size and SHA-256. Corrupt segments must not be replayed as healthy data.

## 7. Request Context and Secrets

REST request context required for replay is stored by allowlist. Authorization headers, access/refresh tokens, API secrets, passwords and sensitive account credentials are never persisted.

## 8. Replay

Replay never re-queries Kiwoom.

```text
Stored Raw
-> Normalizer
-> Data Quality
-> Snapshot / Feature
```

Default replay safety:

```text
network = disabled
execution = disabled
live publish = disabled
clock = virtual
```

Ordering is `store_sequence ASC`.

## 9. Virtual Clock

Replay Data Quality must use historical virtual time, not wall clock. FAST mode removes sleeps but keeps historical event time semantics.

## 10. Replay Modes

```text
FAST
RECEIVED_TIME_PACED
SOURCE_TIME_PACED
STEP
SINGLE_CAPTURE
```

## 11. Replay Isolation

Replay output is written to its own replay directory. Original Raw is never modified.

## 12. Version Pinning

Every replay records store schema, Raw schema, Field Map, Normalizer, Quality Policy, optional Feature version and preferably exact Gateway Git commit.

## 13. DIRECT_RUNTIME Promotion

Each source endpoint is promoted separately only after live capture, native-field/unit/sign/time validation, deterministic normalization replay and expected-output regression pass.

## 14. Retention

Retention remains disabled until actual 0B/0D disk usage and throughput are measured. Deletion granularity is closed segment, not individual event.

## 15. Storage Failure

Collection success and persistence success are separate. A collected-but-not-persisted interval must be explicit and may force sequential features into RESET_REQUIRED.
