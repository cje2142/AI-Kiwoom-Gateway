# Live Futures Session Checkpoint — 2026-10-12

## Purpose
Record the verified read-only live-session findings and next validation step for Gateway → Consumer → AI-Futures-Trading-Master. This is a checkpoint, not a trading signal.

## Safety invariants
- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Do not restart/relogin/deploy the shared Gateway during market session.
- Do not merge PRs or write to `main` as part of this checkpoint.

## User-observed runtime evidence (2026-10-12, KST)
First status observation:
- Adapter state `READY`, `Connected=true`, `ExecutionEnabled=false`
- `ServerType=PRODUCTION`
- `FrontFutureCode=A016C000`, `FrontFutureName=F 202612`
- `RealtimeRegistered=true`, `SetRealRegReturnCode=0`
- `RawRealtimeCallbackCount=19864`
- `LastRawRealtimeAt=2026-10-12T00:05:25.2764732+00:00`
- `LastRawRealtimeType=선물호가잔량`
- `LastRealtimeAt=2026-10-12T00:05:25.2768709+00:00`
- `AdapterSequence=19864`, `LastError=null`
- Consumer health: `READY`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, `feature_usage_class=RESEARCH`

Two-sample observation:
- At KST 09:07:09: callback count / sequence `22118`; event type `선물시세`; key `A016C000`; last event `09:07:09.967`
- At KST 09:07:15: callback count / sequence `22249`; event type `선물시세`; key `A016C000`; last event `09:07:14.966`
- Delta: +131 callbacks across ~6 seconds; recent event timestamp advanced near sample time.
- Execution remained disabled.

## Code review verified against GitHub
- Consumer routes in `04_Core/src/ai_kiwoom_gateway/consumer/app.py` expose read-only GET APIs for capabilities, futures context, feature, quality and bundle. Source shows these read in-memory ConsumerRuntime state; they do not directly invoke broker-native TR/FID or an execution endpoint.
- `consumer/runtime.py` accepts normalized event types `FUTURES_TRADE_PRINT` and `FUTURES_ORDERBOOK_SNAPSHOT` for futures state. Raw callback types displayed by Adapter (`선물시세`, `선물호가잔량`) are not themselves proof that these validated Consumer event types were ingested.
- `consumer/readiness.py` requires both futures event types for READY. Missing snapshot yields HOLD; missing required event types yields DEGRADED (subject to other blocking conditions).
- `/health` reports READY if any supported snapshot exists; this must not be treated as proof the futures bundle is READY.
- Consumer defaults features to `RESEARCH`, does not expose raw stream, and keeps execution disabled.
- Gateway ops script `10_Ops/scripts/validate_live_callback.ps1` checks post-start sequence advance plus both trade and orderbook callback classes, with no overflow/truncation. It is observational only; it does not infer market activity from no callbacks and does not persist raw payloads.

## GitHub Futures Master state observed
- PR #18 remains Draft and unmerged: https://github.com/cje2142/AI-Futures-Trading-Master/pull/18
- PR head at check: `cea98523fd9c2f7c910bce704ac9d4ccbaea26c9`
- CI run #1237 documented on PR: compile passed, 575 tests passed, Windows host-preflight checks passed.
- PR #18 change maps only exact `READY` to `ENGINE_INPUT_READY`; `DEGRADED` and `HOLD` block. It does not wire the realtime gate into the adapter.
- Issue #2 (capture-digest-bound evidence) remains open: https://github.com/cje2142/AI-Futures-Trading-Master/issues/2
- Issue #3 (fresh real-time futures data gate) remains open: https://github.com/cje2142/AI-Futures-Trading-Master/issues/3
- Freshness threshold, exchange event-time semantics, and independently approved policy provenance remain unresolved. Do not invent a production threshold.

## Next read-only validation
Run from an already healthy Gateway repo, during active futures session:
```powershell
Set-Location "D:\\chatgpr\\AI-Kiwoom-Gateway"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\10_Ops\\scripts\\validate_live_callback.ps1 -ObservationSeconds 60 -PollSeconds 2 -Json
```
Expected possible outcomes include PASS (both callback classes observed, sequence advanced, no overflow/truncation) or REVIEW_REQUIRED. A PASS proves only callback delivery for the observation window—not Consumer normalization, quality, freshness policy approval, strategy readiness, or authorization.

Then call (GET-only) endpoints only after confirming the Consumer is already serving on localhost:
- `http://127.0.0.1:18766/v1/futures/A016C000/context`
- `http://127.0.0.1:18766/v1/quality/futures/A016C000`
- `http://127.0.0.1:18766/v1/bundle/futures/A016C000`
Also inspect `/v1/capabilities`. These should be evaluated by payload semantics; HTTP 200 alone is not readiness.
