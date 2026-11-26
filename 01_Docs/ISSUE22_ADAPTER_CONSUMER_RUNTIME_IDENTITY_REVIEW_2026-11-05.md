# Issue #22 — Adapter / Consumer runtime identity and bridge contract review
- Date: 2026-11-05 (KST)
- Repository: cje2142/AI-Kiwoom-Gateway
- Base: `8f06d39a14a193ab9265caaa127bddc88b7a1715`
- Branch: `docs/issue22-adapter-consumer-runtime-identity-20261105`
- Status: STATIC REVIEW COMPLETE / RUNTIME NOT AUTHORIZED / MAIN UNCHANGED

## 1. Purpose
Record the 2026-11-05 operator-supplied read-only process/HTTP.sys diagnostics and compare them with the exact current-main Adapter and Consumer source. This review narrows the missing KOSPI/KOSDAQ snapshot path without changing v0.1 contracts or operating the shared runtime.

## 2. Operator-supplied local evidence

Transcript `AIKG_Adapter_State_20261105_114302\adapter_state.log`:

- Adapter PID 12296: `D:\chatgpr\AI-Kiwoom-Gateway\05_Adapters\kiwoom_openapi_windows\bin\Release\net6.0-windows\win-x86\AI.Kiwoom.OpenApi.WindowsAdapter.exe`.
- File version 1.0.0.0; SHA-256 `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`.
- Consumer PID 5924: Python 3.12, `run_consumer_api.py --bind 127.0.0.1 --port 18766`.
- Both process records report parent PID 22164, but PID 22164 was absent from the current process table. This does not prove a live common supervisor or launcher identity.
- A preceding read-only `netsh http show servicestate view=requestq verbose=yes` transcript showed TCP 18765 owned by HTTP.sys/System PID 4 and an active URL group/request queue attached to Adapter PID 12296, with one registered URL `HTTP://127.0.0.1:18765:127.0.0.1/` and zero denied requests. PID 4 ownership is normal HTTP.sys hosting; Adapter request queue attachment was confirmed.
- Port 18766 was listening under Consumer PID 5924.
- This diagnostic run did not issue HTTP requests, control processes, restart either service, or change configuration/database.
- Existing logs contained historical states and 2026-09-28 manifests with Connected=true and RealtimeRegistered=true; those are not current callback evidence. The current process transcript did not report `RawRealtimeCallbackCount`, `LastRawRealtimeAt`, or `LastRealtimeAt`.

## 3. Exact Adapter source contract (main)
The following exact main file pins were inspected:

| File | Blob SHA |
|---|---|
| `05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs` | `957a0eee9910f67fd3c403f987939eb02a07603b` |
| `05_Adapters/kiwoom_openapi_windows/AdapterStatus.cs` | `5ab02df5714ae88b0034f9ccd16c33618485c3bd` |
| `05_Adapters/kiwoom_openapi_windows/AdapterStateStore.cs` | `bee744254c9e9b83496b0caa08e90f7c6c5fb57f` |
| `05_Adapters/kiwoom_openapi_windows/OpenApiHostForm.cs` | `2f5b7e631dafdbf7006dd899d08b01c5da933481` |

- `OpenApiHostForm.OnShown` records `State=READY` after successful `CommConnectAsync`; `Connected` derives from `GetConnectState()==1`; `RealtimeRegistered` derives from `SetRealReg()` return code 0.
- `Api_OnReceiveRealData` alone increments `RawRealtimeCallbackCount` and records `LastRawRealtimeAt`; successful extraction/publish updates `LastRealtimeAt`.
- Consequently, Connected and RealtimeRegistered are session/registration indicators, not proof that any realtime callback arrived.
- Adapter's read-only routes include `/health`, `/status`, `/futures/front`, `/futures/realtime/latest`, `/futures/realtime/events`, and stock equivalents. They are distinct from Consumer routes.

## 4. Exact Consumer source contract (main)
| File | Blob SHA |
|---|---|
| `04_Core/src/ai_kiwoom_gateway/consumer/app.py` | `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1` |
| `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py` | `4114662d8a9710a722aff8b6dbc66c7225c17495` |
| `04_Core/src/ai_kiwoom_gateway/consumer/openapi_futures_bridge.py` | `ca17b18b0fe61c77decb219335b4bfb32ba57316` |
| `04_Core/src/ai_kiwoom_gateway/consumer/openapi_stock_bridge.py` | `4aff7bc88451084282e07fbe167600f9d144aba7` |
| `09_Validation/tools/run_consumer_api.py` | `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd` |

- `run_consumer_api.py` starts independent OpenAPI futures and stock bridges. A separate market REST capture poller is only created when `--market-capture-db` is supplied with explicit positive max-age and non-negative start cursor.
- Without `--market-capture-db`, `app.py`'s `/v1/diagnostics/market-ingest` route returns HTTP 200 with `status=DISABLED` and reason `market_capture_db_not_configured`.
- `/v1/markets/{market}/snapshot` returns 404 when that ConsumerRuntime has no retained snapshot for the market.
- The futures bridge polls Adapter `/futures/realtime/events`, normalizes only futures trades/orderbooks. It does not produce KOSPI/KOSDAQ market aggregate event types.
- The stock bridge polls `/stocks/realtime/events`, normalizes stock trade/orderbook events. It does not create KOSPI/KOSDAQ market snapshots.
- KOSPI/KOSDAQ market aggregate events are produced by the separate `market_rest_bridge` from stored Raw SQLite rows:
  - `ka90005` → `PROGRAM_FLOW`
  - `ka20001` → `MARKET_INDEX_BREADTH`
  - `ka10051` → `MARKET_INVESTOR_FLOW`
- ConsumerRuntime retains market events only when market is explicit, gate_action is not BLOCK, and event is newer than its prior component. A market snapshot is then built from retained event components.
- Therefore, with the existing process arguments previously recorded as having no market-capture DB/cursor, and capture config remaining disabled, market snapshots should not be expected from the futures/stock Adapter bridges alone.

## 5. Reconciliation with prior Consumer observation
The earlier bounded Consumer observation (recorded in PR #71) reported:
- `/health`, `/v1/capabilities`: HTTP 200; health `READY_NO_DATA`.
- `/v1/diagnostics/market-ingest`: HTTP 404.
- KOSPI and KOSDAQ snapshot routes: HTTP 404.

The current main source includes the diagnostic route and returns 200/DISABLED when the poller is absent. The earlier running Consumer imported source revision is not identified; local checkout HEAD is known to diverge from GitHub main, and the running process command does not prove its imported code's SHA. Thus the historical diagnostic 404 cannot be attributed to the current main source. Snapshot 404 is consistent with no market snapshot retained in that process, but it does not locate the loss to an upstream layer.

## 6. Freshness and source-time boundary
- The market poller's freshness basis is `RECEIVED_AT_AGE_ONLY`; its freshness gate calculates age from Gateway `received_at`.
- The ingestor diagnostics report source verification `PENDING_DIRECT_RUNTIME`.
- The `ka20001` and `ka10051` candidate evaluators being called with `SPEC_VERIFIED` signifies schema/spec verification only; it does not establish timestamp semantics or provider source-time freshness.
- Preserve Issue #22 / PR #71 status: `ka20001` and `ka10051` source-time semantics UNVERIFIED; `ALL_MARKETS_FRESH_INPUT_GATE` NOT_PROVEN; 300-second ceiling unchanged. Do not substitute received_at for source_time.

## 7. Updated diagnosis

| Item | Status |
|---|---|
| HTTP.sys 18765 request queue attached to Adapter | CONFIRMED |
| Adapter process path/version/file hash | CONFIRMED for file on disk; loaded source revision not proven |
| Current Adapter login/registration/callback counters | NOT OBSERVED |
| Consumer process/listener 18766 | CONFIRMED |
| Running Consumer imported source SHA | NOT PROVEN |
| Consumer diagnostic route 404 root cause | NOT LOCATED; differs from current-main route behavior |
| KOSPI/KOSDAQ event ingestion through market REST poller | NOT ACTIVE/NOT PROVEN for observed Consumer; DB args absent in prior process evidence |
| Current market snapshot presence/freshness/completeness | NOT PROVEN |
| BWU-19 | PARTIAL / INCOMPLETE |
| BWU-20 / Production Recovery | NOT READY / NOT PROVEN |

The strongest current code-path explanation is that the Adapter futures/stock realtime feeds are not the market-aggregate source; KOSPI/KOSDAQ snapshots require the separately configured persisted REST capture poller. This is a source-level explanation consistent with the prior process arguments and default-off configuration, not a proven live root cause.

## 8. Next work order
1. Keep main, shared runtime, Adapter/Consumer process lifecycle, capture configuration, DB, ports, and session unchanged.
2. Continue static review only where needed to reconcile process identity / existing diagnostics and the official Kiwoom OpenAPI+ night callback response.
3. Do not repeat the old five-GET probe or four-call REST↔HTS capture. No new HTTP probe is authorized by this record.
4. Do not modify FIDs, registration, relogin, restart Adapter/Consumer, or activate market capture.
5. Any future BWU-19 run must use existing Gate A–E checklist (PR #65 exact original) and separately authorized fresh capture, exact Consumer SHA, isolated DB/cursor, endpoint allowlist, bounded timeout/watchdog and teardown.
6. Keep source-time gate and all execution/order controls fail-closed.

## 9. Safety and execution record
- GitHub Actions: NOT USED.
- Provider/OAuth/REST calls: NOT USED.
- Local HTTP: NOT USED in this diagnostic review.
- DB/config/process lifecycle mutation: NOT USED.
- Tests: NOT RUN (documentation-only GitHub static review).
- Main updated: NO.
- PR merge/retarget: NO.
- `READ_ONLY=true`, `execution_enabled=false`, `orders_authorized=false`; official market capture remains default-off.

This document records diagnosis and source trace only. It does not grant runtime approval and does not claim BWU-19/BWU-20 completion.
