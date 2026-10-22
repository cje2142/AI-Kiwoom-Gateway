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


## Process provenance findings — 2026-10-23 01:03 KST
Operator-run read-only inspection found:
- Port 18766 is owned by PID 21216, `python.exe`, created 2026-10-22 09:21:52 KST. Command line starts `D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\tools\\run_consumer_api.py --bind 127.0.0.1 --port 18766`.
- Port 18765 is listed as PID 4 / `System`; further read-only HTTP.sys request queue association is needed; do not infer root cause from PID 4 alone.
- The command path points to the working repo branch `tooling/safe-offline-local-validation-20261014`, observed HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`.
- Working repo app.py SHA-256: `88555C52D01A691D79F43B48EA692D6EA9A5DDA2559EDFC212D96064AB51D56A`; diagnostics route marker is absent.
- Isolated clone HEADs `de6a2fde10f8ac52101d9db2a46e693c6fcecfcd` and `57c21e049ebf5b1229db7c1ff4f09704a36b6935` do contain `/v1/diagnostics/market-ingest`; app.py SHA-256 `D65B740D5DEED140850D1B0BA3F204894D80540C5F28104E85F6248719DD29EE`.
- Likely explanation for diagnostics 404: Consumer process is launched from an older/different working tree. This is not yet definitive proof of imported module path; inherited `PYTHONPATH`, dirty/uncommitted changes, or module resolution must be checked read-only.
- Stock and KOSPI/KOSDAQ snapshot 404 remains separately unresolved because the data endpoints return no snapshot even with capabilities advertised.

Recorded in Issue #22 comment 6345327584 and PR #34 comment 6345328930. Next: read-only inspect scoped worktree status/diff for only Consumer app/runner, and map PID 4 to HTTP.sys URL registrations/request queue. Do not reset, checkout, clean, restart, relogin, or otherwise mutate the working repo/runtime.


## Consumer OpenAPI confirmation — 2026-10-23 01:09 KST
- Operator observed `GET /openapi.json` on 127.0.0.1:18766 return HTTP 200 and API title/version `AI Kiwoom Gateway Consumer API` / `0.1`.
- The actual OpenAPI path list includes `/v1/stocks/{symbol}/snapshot`, `/v1/markets/{market}/snapshot`, `/v1/bundle/{asset}/{symbol}`, capabilities, features, quality, futures context, and sectors, but omits `/v1/diagnostics/market-ingest`.
- Scoped git status and diff for `run_consumer_api.py` and `consumer/app.py` in working repo were empty. That checkout's `consumer/app.py` SHA256 is `88555C52D01A691D79F43B48EA692D6EA9A5DDA2559EDFC212D96064AB51D56A` and it does not define the missing diagnostics route. Thus the diagnostics 404 aligns with the running checkout's route table, not a transient connection failure.
- Stock and market snapshot/bundle handlers are present but answer HTTP 404 because data isn't available; this remains a separate issue.
- HTTP.sys returned an active URL registration for `HTTP://127.0.0.1:18765:127.0.0.1/`; request queue/process association remains unproven due localized console output/filtering.
- See Issue #22 comment 6345463629 and PR #34 comment 6345465199.


## Adapter stock-registration finding — 2026-10-23 01:19 KST
Operator-run read-only check against Adapter PID 17308:
- Process command line does not contain `--stock-symbols`.
- `GET /stocks/realtime/status`: HTTP 200; `enabled=false`, `registered=false`, registration return code null, `symbols=[]`, `event_count=0`, `latest_sequence=null`, `dropped_through_sequence=0`.
- `GET /stocks/realtime/events?after_sequence=0&limit=10`: HTTP 200; `event_count=0`, no oldest/latest sequence, no overflow.
- Sample was 2026-10-23 01:19:05–01:19:06 KST; no process control, registration attempt, credential/token, or broker network request occurred.
- Main-branch source `AdapterOptions.cs` defaults `StockSymbols` to empty and populates it only from explicit `--stock-symbols`; `OpenApiHostForm.cs` registers the stock screen only when the symbol list is non-empty. The top-level `RealtimeRegistered=true` pertains to futures registration and does not imply stock registration.
- Assessment: current Adapter stock realtime is disabled and no stock events are retained. This strongly explains absent stock snapshots. KOSPI/KOSDAQ market snapshot 404s remain separately unresolved because they depend on market REST capture/Consumer ingestion.
- Issue #22 comment: 6345661964; PR #34 comment: 6345663280.

## Gated next step
The prior approved live test scope is 005930 / 0D / maximum 60 seconds, but the running Adapter is not configured for stock real-time registration. A controlled Adapter start with `--stock-symbols 005930` appears necessary. Before that action, verify the exact Gateway Ops stop/start workflow, active downstream consumer/checkpoint coordination and manual login step. Do not ad-hoc kill PID 17308 or launch a second OCX. Once explicitly operationally cleared, use one REG attempt, zero reconnect retries, reserve cleanup time inside 60 seconds, and require both registration and REMOVE acknowledgements. Do not mix this live WebSocket probe with the six-request market REST capture.


## Ops lifecycle guard gap for stock-only opt-in — 2026-10-23 KST
- Main-branch Ops config declares `adapter.stock_symbols=[]`; `start_gateway.ps1` appends `--stock-symbols` only from this configured array. Current configuration therefore starts the Adapter without stock subscription.
- Shared Gateway state/guard uses top-level Adapter `RealtimeRegistered` (futures registration) to infer a reusable session and does not query `/stocks/realtime/status`.
- Existing `controlled_gateway_action.ps1` routes Adapter restart through Ops stop/start and exposes no stock-symbol override. The guard can block a restart as `HEALTHY_SHARED_SESSION_REUSE_REQUIRED` while the particular requested stock subscription is absent.
- This is an Ops modeling/control gap for the already-approved one-symbol stock probe. Do not bypass it by killing the Adapter, launching a second OCX, or editing main config.
- Recommended next development: isolated Draft branch changes for an explicit stock-symbol opt-in, preflight of stock registration versus futures registration, shared downstream/checkpoint guard, controlled stop/start, manual login, rollback and offline tests. Then deliver one grouped local run.
- Issue #22 comment 6345712465; PR #34 comment 6345714089.
