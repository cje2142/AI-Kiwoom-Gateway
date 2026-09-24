# AI-Kiwoom-Gateway
## REST Collector Code Batch 2 v0.1

Status: IMPLEMENTED / OFFLINE TESTED  
Date: 2026-09-24

Batch 2 connects the live-ready Raw-first pipeline without making any live Kiwoom request.

Implemented:

- concurrency-safe Token Manager
- TokenIssuer protocol so provider-specific token request details are not guessed
- real async httpx transport
- internal PendingRawCapture model
- Raw Capture Builder
- SQLiteStore
- central async StorageWriter
- StorageAck with explicit COLLECTED_NOT_PERSISTED state
- BaseRestCollector
- collector request model
- endpoint metadata extension
- Raw-first integration tests

Critical ordering:

```text
Transport Response
-> Raw Capture Builder
-> Storage Writer
-> SQLite
-> later Normalizer
```

Malformed JSON is persisted as Raw bytes before parsing.

Collector sequence is assigned after a response is received. store_sequence is assigned by the central Storage Writer.

Safety remains unchanged:

- ka90005 and ka10063 stay disabled
- HTTP paths stay null
- verification stays PENDING_DIRECT_SPEC
- provider-specific token issuance body is not guessed
- execution remains disabled

Offline isolated regression result:

```text
20 passed
```

This does not constitute Kiwoom runtime validation.

Next:

1. directly verify Kiwoom token request/response fields
2. directly verify ka90005 HTTP path/body
3. directly verify ka10063 HTTP path/body
4. implement Kiwoom TokenIssuer
5. implement endpoint adapters
6. MOCK runtime Raw capture
7. replay and DIRECT_RUNTIME promotion review
