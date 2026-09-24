# AI-Kiwoom-Gateway
## REST Collector Code Batch 1 v0.1

Status: IMPLEMENTED / OFFLINE TESTED  
Date: 2026-09-24

This batch implements the offline-safe foundation for the REST collector:

- typed gateway configuration
- environment secret provider
- gateway error hierarchy
- REST transport protocol and deterministic fake transport
- raw-byte SHA-256 helper
- allowlist-based request-context sanitizer
- reserved-range store_sequence allocator
- deny-by-default endpoint registry
- foundational unit tests

Safety boundary:

- ka90005 and ka10063 are registered but disabled
- their HTTP paths remain null
- verification remains PENDING_DIRECT_SPEC
- execution-enabled runtime is rejected
- no live Kiwoom request is performed by this batch
- no secrets are persisted

Offline validation result in isolated test harness:

```text
13 passed
```

This is not a Kiwoom runtime validation and does not promote any endpoint to DIRECT_RUNTIME.

Next batch:

1. Token Manager
2. real httpx transport
3. SQLite store
4. central Storage Writer
5. Raw Capture Builder
6. Base REST Collector
7. Fake Transport -> Raw Capture -> SQLite integration tests
