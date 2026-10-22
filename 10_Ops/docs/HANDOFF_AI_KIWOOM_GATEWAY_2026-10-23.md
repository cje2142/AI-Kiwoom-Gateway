# AI-Kiwoom-Gateway handoff — 2026-10-23 KST

## Purpose and working method
Continue in a new chat using the GitHub connector for repo cje2142/AI-Kiwoom-Gateway. Make incremental, verifiable changes only on isolated branches; keep main untouched. Do not merge PRs. Do not run GitHub Actions (usage limit/explicit preference). Group necessary local PowerShell work into one final batch whenever possible. Be candid about evidence vs hypotheses; do not claim live tests that were not run. Credentials must never be pasted into chat, logged, committed, or printed.

## Canonical safety invariants
- Shared Gateway lifecycle belongs to AI-Kiwoom-Gateway; it is shared by AI-Futures-Trading-Master and AI-Trading-Market-Master.
- No duplicate OCX, hidden auto-login, ad hoc kill/restart, or replacement of a shared Adapter while it is healthy.
- execution_enabled=false; orders_authorized=false; read-only; localhost-only; manual interactive OpenAPI+ login remains the policy.
- No main/config change, no merge, no Actions.
- Never launch an additional OCX/Adapter to try stock realtime.
- First diagnose the lowest failed layer; if Adapter remains healthy and Consumer is the failed layer, resolve Consumer/downstream rather than restarting Adapter.
- Operator previously explicitly approved a one-time shadow test limited to Samsung Electronics 005930 / 0D order book / maximum 60 seconds total, but that authorization is not permission to bypass the official lifecycle guard. Test must be one registration attempt, zero reconnect retries, and must confirm both REG acknowledgment and REMOVE acknowledgment; reserve cleanup within 60 seconds.
- Six-request market REST production capture is separate and requires explicit separate operator approval.

## GitHub records
- Issue #22 remains open: Consumer stock/KOSPI/KOSDAQ snapshots return 404; no resolution proven.
  - Latest evidence comment: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6345661964
  - Earlier route/provenance evidence: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6345463629
  - HTTP.sys queue-to-Adapter mapping: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6345537548
- PR #34 remains draft/open/unmerged, branch feat/issue22-realtime-orderbook-shadow-design-20261022. Offline tests passed earlier, but no production live 0D run has been performed.
  - Latest stock-registration evidence: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/34#issuecomment-6345663280
  - Ops guard gap: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/34#issuecomment-6345714089
- Grouped diagnostic plan and evidence:
  https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-grouped-postmarket-validation-20261023/10_Ops/docs/POST_MARKET_GROUPED_READONLY_VALIDATION_2026-10-23.md
  Current doc branch: docs/issue22-grouped-postmarket-validation-20261023
  Latest known doc commit: 251cef553f537398a5861978262a3674f0ef86cb
  The document records REST result, localhost route probes, consumer provenance, HTTP.sys adapter mapping, and stock subscription OFF state.
- All recent investigations were read-only operator commands and GitHub comments/doc updates; no process control, stock registration, broker request (except user-run REST quote query), live WS test, market capture, merge, or Actions execution was performed.

## Confirmed user-run runtime findings (2026-10-23)
1) Kiwoom REST quote for 005930:
- Masked interactive credential entry; credentials not shared.
- TOKEN_HTTP_STATUS=200
- QUOTE_HTTP_STATUS=200
- API_RETURN_CODE=0
- NAME=삼성전자, CURRENT_PRICE_RAW=-214500, PREVIOUS_CHANGE_RAW=-9000, CHANGE_RATE_RAW=-4.03, VOLUME_RAW=11469322
- Received 2026-10-23 00:46:58 KST.
- Signed raw price interpreted as 214,500 KRW; exact official final close not yet confirmed. This was REST ka10001, not live stream.
2) Adapter 18765 / Consumer 18766 probes:
- Adapter /health and /status HTTP 200; READY, Connected=true, PRODUCTION, RealtimeRegistered=true, ExecutionEnabled=false, LastError=null. Top-level RealtimeRegistered reflects futures registration, not stock registration.
- Adapter /status timestamps at post-market sample were historical. LastRawRealtimeAt 2026-10-22T11:05:40Z (20:05:40 KST, type 장시작시간 key 09); LastRealtimeAt 2026-10-22T06:45:00Z (15:45:00 KST). No live-session conclusions from post-close event freshness.
- Consumer /health HTTP 200 READY, read_only true, execution disabled.
- Consumer /v1/capabilities HTTP 200 advertises snapshot/bundles as available.
- Consumer /v1/stocks/005930/snapshot and /v1/bundle/stock/005930: HTTP 404.
- Consumer /v1/markets/KOSPI/snapshot and /v1/bundle/market/KOSPI: HTTP 404.
- Consumer /v1/markets/KOSDAQ/snapshot and /v1/bundle/market/KOSDAQ: HTTP 404.
- Consumer /v1/quality/stock/005930 and /v1/features/stock/005930: HTTP 200 but events empty / continuity_status UNKNOWN / default null or zero fields.
- Consumer diagnostics /v1/diagnostics/market-ingest: HTTP 404; runtime OpenAPI route list omits it.
3) Consumer process/source provenance:
- Consumer PID 21216, Python 3.13, created 2026-10-22 09:21:52 local.
- Command line uses D:\chatgpr\AI-Kiwoom-Gateway\09_Validation\tools\run_consumer_api.py --bind 127.0.0.1 --port 18766.
- Working repo local HEAD 090c5c8ac04bc4c7ddb7325d1df31e26abc5338f, branch tooling/safe-offline-local-validation-20261014 (working tree previously known dirty overall; scoped status/diff for only run_consumer_api.py and consumer/app.py was empty).
- Working repo consumer/app.py SHA256 88555C52D01A691D79F43B48EA692D6EA9A5DDA2559EDFC212D96064AB51D56A, lacks /v1/diagnostics/market-ingest. Isolated copies HEAD de6a2fde... and PR34 head 57c21e... have that route. Actual OpenAPI on running Consumer confirms route missing. This explains diagnostics route 404; does NOT explain stock/market snapshots 404.
4) Adapter HTTP.sys mapping:
- PID 4/System observed listening at 18765, but verbose netsh http show servicestate view=requestq output mapped URL HTTP://127.0.0.1:18765:127.0.0.1/ to the active request queue with one connected process PID 17308:
  D:\chatgpr\AI-Kiwoom-Gateway\05_Adapters\kiwoom_openapi_windows\bin\Release\net6.0-windows\win-x86\AI.Kiwoom.OpenApi.WindowsAdapter.exe
- Adapter HTTP health/status independently returned 200. PID 4 is HTTP.sys kernel listener, not a reason by itself to claim adapter failure.
5) Stock realtime disabled conclusively:
- Adapter PID 17308 command line has no --stock-symbols.
- GET /stocks/realtime/status HTTP 200: enabled=false, registered=false, set_real_reg_return_code=null, symbols=[], event_count=0, latest_sequence=null, dropped_through_sequence=0.
- GET /stocks/realtime/events?after_sequence=0&limit=10 HTTP 200: event_count=0, no oldest/latest sequence, overflow false.
- Main source AdapterOptions.cs defaults StockSymbols empty and only populates from explicit --stock-symbols. OpenApiHostForm registers stock screen only if StockSymbols.Length>0. So top-level RealtimeRegistered=true is futures only and does not prove stock registration.
6) Market-capture configuration and Ops guard:
- Main ops_config_v0.1.json: READ_ONLY, auto_start false, manual interactive OpenAPI login, execution and orders false, adapter.stock_symbols=[], consumer.market_capture.enabled=false.
- start_gateway.ps1 builds --stock-symbols only from ops config array; no opt-in symbols in current config.
- shared_gateway_state.ps1/shared_gateway_guard.ps1 judge session reusable using top-level Adapter futures registration; they do not query /stocks/realtime/status. Guard can block ADAPTER_RESTART as HEALTHY_SHARED_SESSION_REUSE_REQUIRED even when requested stock sub is absent.
- controlled_gateway_action.ps1 has no stock-symbol override and only calls canonical stop/start.
- This is an Ops lifecycle/control model gap; do not bypass with ad hoc kill or second OCX.
7) PR #34 offline test evidence from earlier work:
- Isolated offline validation passed: 15 source pins matched, official config safety PASS, git diff check PASS, pytest 12 passed, clean worktree, no provider HTTP/WebSocket/token/live process/Actions.
- This validates synthetic/offline code only, not live production stream, adapter stock registration, current runtime readiness, or Issue #22 fix.
- PR #34 changes harden realtime runner: no reconnect retries, require REG ack, bounded REMOVE ack, reserve cleanup inside 60 sec; still requires a true live test when operationally safe.

## Next tasks in order
A) Continue GitHub-only design on an isolated Draft branch; do not touch main.
1. Read PR #34 and the current grouped diagnostic document.
2. Make an isolated proposal for a safe opt-in stock-symbol argument/config path (only 005930; off by default), and update shared Gateway preflight/guard so it checks stock-specific registration separately from futures RealtimeRegistered. Do not change active main configuration.
3. Keep controlled lifecycle as official Ops path: verify shared consumers, protected checkpoint, state, exact process identity, rollback, manual login requirements. Must not ad hoc kill PID 17308 or start a second OCX.
4. Add tests for guard behavior: default stock subscription off, stock status false despite futures status true, only one approved code 005930 accepted for the probe, no main config change, no login autostart, no orders/execution, blocked if protected checkpoint or unknown process identity.
5. For Consumer 404 root cause, use the running checkout (not just isolated source) to trace diagnostics in read-only mode; inspect sanitized stderr/stdout/logs, stock bridge cursor/ingested/rejected/errors/continuity diagnostics if there is a route or local-only inspection. Current /v1/diagnostics/market-ingest is absent on running checkout; do not assume it exists.
6. Market data remains separate: inspect consumer.market_capture.enabled=false and the existing six-request capture contract. Six real REST requests (ka90005/ka20001/ka10051 for KOSPI and KOSDAQ) require separate explicit approval, do not run just because we are testing 005930.
B) Local grouped step only after the design has been documented/offline-checked:
- One bounded read-only provenance/guard preflight
- A separately explicit controlled Adapter lifecycle action only when the operator confirms the shared runtime/checkpoint window and the Ops guard path has been verified
- Manual login, verify Adapter base readiness AND stock-specific registered/symbols return
- One 005930 0D REG attempt, no reconnect, at most 60 seconds total, bounded cleanup, require REMOVE ack; if required preconditions fail, block without network requests and report the reason.
- Verify Consumer bridge actually ingests (accepted event count, rejected count, errors, cursor/sequence, continuity, freshness) and whether snapshot/bundle changes to 200; do not equate adapter receiving events with consumer accepting events.
- Separate quote-vs-daily-candle comparison for ka10001 vs official ka10081 for previous completed trading session, using masked credentials and not logging tokens.
- Only separately approved six-call production market snapshot capture to investigate KOSPI/KOSDAQ 404 and its stored capture manifest.
C) Final checklist/report:
- Distinguish PASS/FAIL/BLOCKED per layer.
- Confirm execution_enabled=false/orders_authorized=false, main unchanged, no Actions, no merge.
- Keep Issue #22 open and PR #34 draft/open/unmerged until live evidence proves fix and all gates pass.

## New-chat opening instruction (paste as first message)
Continue AI-Kiwoom-Gateway work from this handoff. Use GitHub connector on cje2142/AI-Kiwoom-Gateway. First review Issue #22, PR #34, and docs/issue22-grouped-postmarket-validation-20261023 document. Preserve all safety invariants: no Actions, no merge, no main/config changes, never kill/restart shared Adapter ad hoc, never launch second OCX, credentials must not be logged/shared. Work GitHub-only first on an isolated Draft branch. Design and offline-test an explicit opt-in 005930 stock subscription path and a guard that distinguishes futures RealtimeRegistered from stock subscription status; keep default off. Also continue read-only source/log diagnosis for Consumer snapshots 404 and keep market REST capture (6 calls) as separate explicit approval. Do not run live tests or restart until verified Ops-controlled lifecycle/checkpoint preflight is documented. Then group all necessary local commands into one final block.