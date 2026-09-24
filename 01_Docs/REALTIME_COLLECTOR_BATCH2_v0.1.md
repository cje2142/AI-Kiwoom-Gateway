# Realtime 0B/0D Collector Batch 2 v0.1

Status: IMPLEMENTED / OFFLINE REGRESSION PENDING  
Date: 2026-09-24

## Added

- production-capable WebSocket transport abstraction
- explicit LOGIN acknowledgement handling
- provider PING echo handling
- raw wire bytes retained on received frames
- append-only realtime NDJSON segment writer
- deterministic transport/segment tests

## WebSocket safety

The transport never performs orders or execution. It only provides the read-only
realtime transport required by 0B/0D collectors.

Production and mock domains remain explicit constructor inputs:

```text
wss://api.kiwoom.com:10000
wss://mockapi.kiwoom.com:10000
```

## Segment layout

```text
runtime_data/raw/realtime/
  0B/YYYYMMDD/SYMBOL.ndjson
  0D/YYYYMMDD/SYMBOL.ndjson
```

Every line preserves store_sequence, lineage, native payload text, payload hash,
timestamps, validation and metadata.

## Deferred to Batch 3

- raw_segment SQLite catalog lifecycle
- segment rotation policy
- crash recovery / closed-segment SHA verification
- reconnect/resubscribe orchestration around the transport
- bounded demo/runtime validation tools
