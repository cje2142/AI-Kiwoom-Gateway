# Shadow Runtime Batch 2 — Master Process Adapter v0.1

Date: 2026-09-24  
Status: IMPLEMENTED / REGRESSION PENDING

## Goal

Connect the Gateway Shadow recorder to actual local AI Market Master / AI Trading
Master adapter processes without copying strategy logic into Gateway.

```text
Consumer Bundle
-> BUNDLE_LOCK
-> Gateway Master Process Request
-> local Master adapter subprocess
-> strict Master Process Response
-> MASTER_DECISION Shadow record
-> hash-chain audit
```

## Request operation

Batch 2 supports only:

`SHADOW_CONTEXT_GATE`

This checks whether Gateway context is acceptable for a Master. It is not a full
Dashboard/trading-engine trigger.

## Master adapters

AI Market Master and AI Trading Master each expose a minimal JSON stdin/stdout
adapter in their own repository.

For READY/DEGRADED Gateway data they may return `ENGINE_INPUT_READY`.
For HOLD data they return `DATA_BLOCKED`.

Current adapters deliberately return:
- master_execution_performed=false
- strategy/trade action = null

Therefore a successful Batch 2 call proves process integration and input gating,
not a completed strategy judgment.

## Process safety

- subprocess uses shell=false
- command argv is explicit
- local process only
- 1..120 second timeout
- bounded stdout/stderr
- child environment is allowlisted
- Kiwoom/API secrets are not inherited
- response must be strict JSON
- response cannot set execution_enabled=true
- nonzero exit / timeout / invalid JSON is isolated as an adapter failure
- only successful validated responses become MASTER_DECISION records

## Execution boundary

No broker order endpoint is introduced. Shadow Recorder remains read-only and
execution_attempt_count must remain zero.
