# Intraday Runtime Checkpoint — 2026-10-12 (KST)

## Purpose
Record the user-provided read-only PowerShell observations captured during the active futures session. This checkpoint describes sampled API results only; it is not a continuous uptime guarantee or trading authorization.

## Observation A — 09:06:30 KST
Source: user-provided PowerShell output in the conversation.
- Adapter state: READY; OCX created; Connected=true; ExecutionEnabled=false; RealtimeRegistered=true; LastError=null.
- Adapter raw callback count / sequence: 21,298.
- Last raw real-time type: `선물호가잔량`; symbol `A016C000` (`F 202612`).
- Recent event aggregation: `FUTURES_ORDERBOOK_RAW|선물호가잔량` = 516; `FUTURES_TRADE_RAW|선물시세` = 484 for the queried sequence window.
- Consumer health: READY, read_only=true, execution_enabled=false, raw_market_stream_exposed=false, feature_usage_class=RESEARCH.
- Bundle generation 16037; readiness READY; no reasons; trade and orderbook data_quality both VERIFIED; continuity CONTIGUOUS.
- Snapshot values observed: last 1034.75; best bid 1034.70; best ask 1034.85; cumulative volume 9022; cumulative turnover 2,338,510; open interest 138,488. These are snapshots at the recorded time and must not be treated as current after the timestamp.
- Participant flow foreign/institution net-buy values null; verification_status HOLD.
- Trade imbalance 0.0767013966; OFI 1.0 in snapshot, feature usage remains RESEARCH.

## Observation B — two-sample comparison 09:07:40 to 09:07:50 KST
Source: user-provided PowerShell output in the conversation.
- Sample 1: Adapter READY / Connected=true / ExecutionEnabled=false; callback count and latest event sequence 22,766; bundle generation 17,087; readiness READY; trade VERIFIED; orderbook VERIFIED; continuity CONTIGUOUS.
- Sample 2 ten seconds later: Adapter READY / Connected=true / ExecutionEnabled=false; callback count and latest event sequence 23,056; bundle generation 17,296; readiness READY; trade VERIFIED; orderbook VERIFIED; continuity CONTIGUOUS.
- Callback delta = +290 over ~10.05 seconds; event sequence delta = +290.
- Last raw real-time type changed from `선물호가잔량` to `선물시세`.
- This supports that callback/event counters were advancing and the current queried bundle stayed READY across two samples. It does not prove every callback was persisted correctly, a fixed freshness SLA is met, or data will remain available throughout the session.

## Assessment
1. The older 08:38 KST checkpoint showed trade-print missing and the bundle DEGRADED.
2. The 09:06 and 09:07 user-provided runtime queries show both raw trade and orderbook events and a bundle reporting READY; data quality for trade and orderbook is VERIFIED and continuity CONTIGUOUS.
3. This is a recovery/changed-observation, not proof of root cause or code fix. No code or runtime configuration was changed as part of these observations.
4. Participant-flow values remain null / HOLD; keep them unverified and do not replace missing values with zero.
5. Microstructure features are explicitly classified RESEARCH. Do not treat these values alone as trading signals or readiness authorization.

## Next checks
- Compare `/v1/quality/futures/A016C000`, `/v1/futures/A016C000/context`, and `/v1/features/futures/A016C000` to the bundle snapshot and confirm matching source timestamps, quality decisions, sequences and missing-field semantics.
- Examine Consumer ingestion/quality propagation only if the user supplies the pending read-only endpoint output.
- Preserve observed event-time semantics and define no new freshness threshold by inference.

## Safety invariants
- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- `production_eligible=false`
- `signing_authorized=false`
- `publishing_authorized=false`
- `execution_authorized=false`
- `trust_source_independently_verified=false`
- Gateway owns shared Adapter / Consumer / OpenAPI+ lifecycle. No restarts, re-login, deployment, registration changes, order flow, or policy changes are authorized by this checkpoint.
