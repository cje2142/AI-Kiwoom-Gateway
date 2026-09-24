# Realtime 0B/0D Runtime Validation v0.1

Status: IMPLEMENTED / LOCAL REGRESSION PENDING  
Date: 2026-09-24

## Goal

Bounded read-only WebSocket validation for 0B stock trades and 0D orderbook data.

The validation checks:

- actual REAL frame reception
- NDJSON + raw_segment persistence
- source-time freshness against received_at
- source-time regression
- payload/source-time progression
- presence of every requested realtime endpoint
- reconnect continuity metadata

## Safety

Production requires an explicit `--ack-read-only-production` flag.
Execution/orders remain disabled. App Key, Secret and access token are never
written to manifests or GitHub.

A PASS result is only a DIRECT_RUNTIME candidate. The tool always emits
`direct_runtime_auto_promotion=false`.

## Recommended market-time run

```powershell
python .\09_Validation\tools\capture_realtime_0b0d_production_readonly.py --symbol 005930 --types 0B,0D --real-frames 20 --timeout-sec 10 --max-runtime-sec 60 --ack-read-only-production
```

Run during a normal KRX session. Demo uses the matching demo wrapper and mock
credential environment variables.

## Audit defaults

- future source-time tolerance: 5 seconds
- maximum source age: 15 seconds
- no provider sequence is assumed
- silence alone never becomes a DATA_GAP
