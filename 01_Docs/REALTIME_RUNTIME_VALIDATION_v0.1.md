# Realtime 0B/0D Runtime Validation v0.1

Status: PRODUCTION DIRECT_RUNTIME VALIDATED
Date: 2026-09-28

## Goal

Bounded read-only WebSocket validation for 0B stock trades and 0D orderbook data.

The validation checks:

- actual REAL frame reception
- NDJSON + raw_segment persistence
- source-time freshness against received_at
- source-time regression
- payload/source-time progression
- presence of every requested realtime endpoint
- reconnect / transport continuity metadata

## Production result — 2026-09-28

Symbol `005930` bounded Production capture:

- 0B: 23 events
- 0D: 10 events
- invalid/future/stale violations: 0
- both endpoints showed source-time and payload progression
- source-time regressions: 0
- 0B max source-to-receive age: 1.425 sec
- 0D max source-to-receive age: 1.288 sec
- runtime audit: `REALTIME_RUNTIME_AUDIT_PASS_CANDIDATE`

After price-sign cross-validation and deterministic Normalizer/DQ replay:

- source verification: `DIRECT_RUNTIME`
- DQ: VERIFIED 33 / ACCEPT 33
- unverified fields: none
- semantic hash: `597c9fae0d6c4f889047b995574b666b45c3a53ea6e4bdfaf47c4217aa7b6f3d`
- explicit promotion review: PASS
- automatic promotion: false

Evidence: `09_Validation/REALTIME_0B0D_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`.

## Continuity boundary

0B/0D expose no provider source sequence in this contract.

`CONTIGUOUS` is restricted to Gateway transport/reconnect continuity:

- connection remained healthy
- messages were received
- no reconnect/disconnect fact required a reset

The Gateway must not claim provider-record completeness from this state. Silence alone never becomes a DATA_GAP.

## Safety

Production requires an explicit `--ack-read-only-production` flag.
Execution/orders remain disabled. App Key, Secret and access token are never
written to manifests or GitHub.

## Recommended bounded run

```powershell
python .\09_Validation\tools\capture_realtime_0b0d_production_readonly.py --symbol 005930 --types 0B,0D --real-frames 20 --timeout-sec 10 --max-runtime-sec 60 --ack-read-only-production
```

## Audit defaults

- future source-time tolerance: 5 seconds
- maximum source age: 15 seconds for the bounded audit
- no provider sequence is assumed
- silence alone never becomes a DATA_GAP
