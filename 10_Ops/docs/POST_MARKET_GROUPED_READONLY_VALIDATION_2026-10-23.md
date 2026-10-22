# Post-market grouped read-only validation — 2026-10-23 KST

## REST quote evidence
- Operator-run Kiwoom REST `ka10001` for Samsung Electronics `005930`: token HTTP 200, quote HTTP 200, `return_code=0`, raw `cur_prc=-214500`, `pred_pre=-9000`, `flu_rt=-4.03`, `trde_qty=11469322`, received 2026-10-23 00:46:58 KST.
- Raw signed current price was interpreted as 214,500 KRW. Official closing-price equivalence remains unverified; REST is not a live stream.
- Recorded in Issue #22 comment 6345077278 and PR #34 comment 6345078434.

## Operator-run Consumer/Adapter status and route probe
Sample window: 2026-10-23 00:57:43–00:57:47 KST. No process control or broker REST/WebSocket request was performed by this probe.

### Adapter, localhost:18765
- `/health`: HTTP 200; `State=READY`, `OcxCreated=true`, `Connected=true`, `ExecutionEnabled=false`.
- `/status`: HTTP 200; `ServerType=PRODUCTION`, `RealtimeRegistered=true`, `SetRealRegReturnCode=0`, `AdapterSequence=305225`, `RawRealtimeCallbackCount=305226`, `LastError=null`.
- `LastRawRealtimeAt=2026-10-22T11:05:40.1067044Z` (2026-10-22 20:05:40 KST), type `장시작시간`, key `09`.
- `LastRealtimeAt=2026-10-22T06:45:00.2641802Z` (2026-10-22 15:45:00 KST).
- Timestamps are historical at the post-market sample time; no live-session freshness conclusion should be inferred after close.

### Consumer, localhost:18766
- `/health`: HTTP 200; `READY`, read-only true, execution disabled.
- `/v1/capabilities`: HTTP 200; reports stock and market snapshots/bundles as AVAILABLE.
- `/status`: unavailable (route not established).
- `/v1/diagnostics/market-ingest`: HTTP 404.
- `/v1/stocks/005930/snapshot`, `/v1/bundle/stock/005930`: HTTP 404.
- `/v1/markets/KOSPI/snapshot`, `/v1/bundle/market/KOSPI`, `/v1/markets/KOSDAQ/snapshot`, `/v1/bundle/market/KOSDAQ`: HTTP 404.
- `/v1/quality/stock/005930`: HTTP 200, `events=[]`, feature fields null/default.
- `/v1/features/stock/005930`: HTTP 200, `continuity_status=UNKNOWN`, fields null/zero.

### Assessment
- Adapter's response state is healthy by reported status fields, but does not prove fresh stock 0B/0D data after close.
- Consumer `READY` and its static capabilities do not prove stock/market snapshots exist.
- Current repository `04_Core/src/ai_kiwoom_gateway/consumer/app.py` defines `/v1/diagnostics/market-ingest`; running service returning 404 is a provenance/version clue. Possible reasons: process loaded from an older checkout/build or a different entrypoint. Confirm the listening PIDs, process executable/command line, startup entrypoint, and actual source checkout/version before any restart proposal.
- Issue #22 remains unresolved: stock/KOSPI/KOSDAQ Consumer snapshots are still HTTP 404 at this sample.
- Recorded in Issue #22 comment 6345230784 and PR #34 comment 6345232667.

## Grouped next local validation
1. Read-only identify listening PIDs for 18765/18766, process executable, sanitized command line, parent process and creation time; identify the running Consumer source checkout and compare its route definitions/version. Do not print secrets/tokens.
2. Do not restart/relogin the shared Adapter or Consumer during provenance diagnosis.
3. After path/version is understood, run one token request and one `ka10001` request for `005930`; compare against official `ka10081` daily candle for the previous completed trading session. Preserve signed raw values and explicitly record sign interpretation.
4. Re-run read-only Consumer route checks after provenance is documented; a 404 is a finding, not permission to restart.
5. Optional, separately approved market Production capture uses `09_Validation/tools/capture_market_snapshot_production_readonly.py --ack-read-only-production`; it issues six real Production REST requests (ka90005/ka20001/ka10051 for KOSPI and KOSDAQ) and persists under `runtime_data/validation`. Do not run without explicit approval for those six requests.
6. Separate approved real-time shadow test: only 005930 / 0D / max 60 seconds total / one registration / no reconnect retries / require registration ACK and REMOVE ACK. Never silently combine with post-market REST diagnostics.
7. Summarize PASS/FAIL/BLOCKED with evidence.

## Safety invariants
- `execution_enabled=false`; `orders_authorized=false`; strictly read-only.
- Do not restart/relogin shared Gateway processes as a diagnostic shortcut.
- No GitHub Actions, no merge, no main/config edits, no deletion, no orders/execution.
- Never print, store, or send App Key/App Secret/token to GitHub/chat.
