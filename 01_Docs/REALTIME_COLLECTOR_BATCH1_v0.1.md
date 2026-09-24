# Realtime 0B/0D Collector Batch 1 v0.1

Status: IMPLEMENTED / OFFLINE TEST PENDING  
Date: 2026-09-24

## Official contract

```text
Production WebSocket = wss://api.kiwoom.com:10000
Demo WebSocket       = wss://mockapi.kiwoom.com:10000
API path             = /api/dostk/websocket
Registration         = REG / grp_no / refresh / data[item,type]
0B source time FID   = 20
0D source time FID   = 21
```

## Implemented in Batch 1

- deny-by-default realtime endpoint registry for 0B / 0D
- exact REG / REMOVE packet builders
- realtime subscription / frame / endpoint models
- connection and continuity state tracker
- Raw-first REAL-entry builder
- BaseRealtimeCollector that splits one REAL frame into native entries
- fake realtime transport for deterministic offline tests

## Raw fidelity

The current collector persists each REAL `data[]` entry as
`STRUCTURED_NATIVE`. If the transport supplies full raw frame bytes, their
SHA-256 is retained in metadata. Full wire-frame NDJSON segment persistence is
reserved for Batch 2.

## Gap policy

0B/0D do not expose a verified exchange/source sequence. Therefore silence alone
must never create DATA_GAP. Reconnect/transport evidence may force
`RESET_REQUIRED` for sequential features such as OFI/CVD.

## Safety

- execution/orders remain disabled
- endpoint registry remains disabled by default
- no strategy/feature calculation occurs in collector
- no foreign/institution identity inference from signed trade flow
