# Consumer API Batch 1 v0.1

Date: 2026-09-24  
Status: IMPLEMENTED / REGRESSION PENDING

## Purpose

Expose compact, broker-independent Gateway data to AI Market Master and
AI Trading Master.

```text
Final Common Event
-> ConsumerRuntime
-> Latest State / Feature Engine
-> Compact Snapshot
-> REST / WebSocket
-> Market Master / Trading Master
```

## REST

- `GET /health`
- `GET /v1/stocks/{symbol}/snapshot`
- `GET /v1/futures/{symbol}/context`
- `GET /v1/features/{asset}/{symbol}`
- `GET /v1/quality/{asset}/{symbol}`

## WebSocket

- `/v1/ws/stock/{symbol}`
- `/v1/ws/futures/{symbol}`

WebSocket carries compact snapshots only. Raw ticks, Raw orderbook streams,
Kiwoom TR names and FIDs are not exposed.

Each subscriber has a one-item queue. A slow consumer drops an older queued
snapshot in favor of the latest compact state instead of accumulating memory.

## DQ boundary

A BLOCK event updates the consumer-visible quality state but does not replace
the last usable canonical snapshot.

ACCEPT and DEGRADED events may advance state according to the DQ policy.

## Safety

- API v0.1 is localhost-only by runner policy
- read-only HTTP routes only
- no order endpoint
- execution_enabled=false
- no broker credentials/account identifiers
- Feature Engine remains RESEARCH
