# AI-Kiwoom-Gateway
## Python Implementation Skeleton v0.1

Status: IMPLEMENTATION READY  
Date: 2026-09-24

## Package Layout

`04_Core` remains a repository folder, not a Python import package.

Actual Python package:

```text
04_Core/src/ai_kiwoom_gateway/
```

Runtime imports use `ai_kiwoom_gateway`.

## Module Boundaries

- `config/`: configuration and secret-provider contracts
- `auth/`: token lifecycle
- `transport/`: real/fake REST transport abstraction
- `scheduling/`: rate limiting, queueing and overlap guard
- `collectors/`: read-only source collectors
- `capture/`: raw capture building, hashing, sanitization and IDs
- `storage/`: store-sequence allocation and persistence
- `replay/`: raw reader and virtual clock
- `runtime/`: dependency composition and health

## Dependency Direction

```text
Runtime -> Collector -> Transport -> Auth
Collector -> Raw Capture Builder -> Storage Queue -> Storage Writer
```

Storage must not call Collector. Source adapters must not write SQLite directly.

## Transport Abstraction

Collectors depend on a `RestTransport` protocol rather than directly on httpx. Real Kiwoom, Fake Transport and recorded responses must be swappable behind the same interface.

## Endpoint Safety

REST Endpoint Registry is deny-by-default.

Initial endpoints:

```text
ka90005
ka10063
```

Until direct Kiwoom path/body verification:

```text
verification = PENDING_DIRECT_SPEC
enabled = false
```

HTTP paths must not be guessed. Execution/order endpoints are not exposed.

## Raw-first Pipeline

```text
HTTP Response
-> Raw Capture Builder
-> Storage Writer
-> persistence acknowledgement
-> later parser / Normalizer
```

Malformed JSON must still be retainable as Raw.

## Secrets

Initial environment variables:

```text
KIWOOM_APP_KEY
KIWOOM_APP_SECRET
```

Secrets must never be committed to config, fixtures, Raw capture, SQLite or logs.

## Storage / Replay

Collector submits Raw to a central storage queue. Storage Writer allocates `store_sequence`, persists, and returns StorageAck.

Clock abstraction exists from the beginning:

```text
SystemClock  -> live runtime
VirtualClock -> replay
```

## Test Layout

```text
08_Tests/
├─ unit/
├─ integration/
└─ fixtures/fake/
```

Fake fixtures are synthetic. Real sanitized Kiwoom runtime samples belong under `09_Validation/samples`.

## Next Implementation Batch

Implement without live Kiwoom connection:

1. config loader/models/secrets
2. error hierarchy
3. transport protocol/models/fake transport
4. hashing and sanitizer
5. sequence allocator
6. endpoint registry / deny-by-default guard
7. foundational unit tests

Then implement Token Manager, real httpx transport, SQLite store, Storage Writer, Raw Capture Builder and Base REST Collector.

Finally connect ka90005/ka10063 only after direct spec verification.

## Rules

1. `04_Core` is not the Python package name.
2. Real/Fake transport share one interface.
3. Raw persistence precedes normalization.
4. Collectors do not write SQLite directly.
5. Endpoint access is deny-by-default.
6. Secrets are never persisted or committed.
7. HTTP paths are not guessed.
8. Fake fixtures and real validation samples remain separate.
9. Fake integration tests pass before live Kiwoom debugging.
10. Execution remains disabled.
