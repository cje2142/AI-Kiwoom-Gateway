# Runtime

Service lifecycle, heartbeat, health, reconnect, export and scheduling.

Current runtime layers:

- read-only Consumer API
- Paper / Shadow Runtime v0.1
  - Consumer Bundle snapshot lock
  - external Master decision logging
  - append-only NDJSON hash chain
  - offline integrity audit

Execution/order capability is disabled in v0.1.
