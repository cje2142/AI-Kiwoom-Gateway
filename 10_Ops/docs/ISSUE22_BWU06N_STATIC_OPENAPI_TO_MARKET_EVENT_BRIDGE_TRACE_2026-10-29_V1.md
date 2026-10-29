# Issue #22 — BWU-06N Static OpenAPI-to-Market-Event Bridge Trace V1

Date: 2026-10-29 KST  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22: **OPEN**  
Status: **TRACKED-SOURCE TRACE COMPLETE; DEPLOYED WIRING UNVERIFIED**

## 1. Objective

Continue after BWU-06M by tracing the actual tracked-source wiring from the two default OpenAPI Consumer bridges to the market-aggregate event types required by `ConsumerRuntime`. The purpose is to distinguish generic OpenAPI callback activity from the source path that can build KOSPI/KOSDAQ market snapshots, without running services or issuing HTTP/DB/process operations.

## 2. Source files and immutable blob references reviewed

All references below were fetched from `docs/issue22-stepwise-plan-20261026` in the GitHub repository during this step.

| Source | Blob SHA | Relevant contract |
|---|---|---|
| `09_Validation/tools/run_consumer_api.py` | `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd` | Constructs stock/futures bridges by default; market capture poller is conditional on explicit DB/max-age/cursor args. |
| `consumer/openapi_stock_bridge.py` | `4aff7bc88451084282e07fbe167600f9d144aba7` | Converts Adapter `STOCK_TRADE_RAW` / `STOCK_ORDERBOOK_RAW` to the stock normalizer path and passes final events to `runtime.ingest_event`. |
| `consumer/openapi_futures_bridge.py` | `ca17b18b0fe61c77decb219335b4bfb32ba57316` | Normalizes only supported futures trade/orderbook endpoints and passes final events to `runtime.ingest_event`. |
| `consumer/runtime.py` | `fcd6b4dd2fbf9c11fd30b98f6bc1efdb8ef6cd2a` | Separates stock, futures, market aggregate, and sector event type sets; builds market snapshots from three market component events. |
| `consumer/market_rest_bridge.py` | `4114662d8a9710a722aff8b6dbc66c7225c17495` | Maps persisted capture endpoints `ka90005`, `ka20001`, and `ka10051` to the market aggregate event types and supplies the optional SQLite polling/ingestion path. |
| `consumer/app.py` | `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1` | Returns snapshot 404 when `ConsumerRuntime.market_snapshot(market)` returns no in-memory market snapshot. |

## 3. Static event-path findings

### 3.1 Default OpenAPI stock bridge

The tracked stock bridge accepts two raw Adapter event types:
- `STOCK_TRADE_RAW` -> source endpoint `0B`;
- `STOCK_ORDERBOOK_RAW` -> source endpoint `0D`.

Those routes produce stock trade/orderbook normalizer outputs, then call `ConsumerRuntime.ingest_event`. The bridge's static normalizer does not create the required market aggregate types `PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, or `MARKET_INVESTOR_FLOW`.

### 3.2 Default OpenAPI futures bridge

The tracked futures bridge accepts supported futures trade and futures orderbook source endpoints, normalizes them through the futures trade/orderbook normalizers, and forwards those events into `ConsumerRuntime.ingest_event`. That bridge is not the source of the three market aggregate event types.

### 3.3 Market aggregate source path

The tracked `market_rest_bridge.py` maps:
- `ka90005` -> `PROGRAM_FLOW`;
- `ka20001` -> `MARKET_INDEX_BREADTH`;
- `ka10051` -> `MARKET_INVESTOR_FLOW`.

The tracked runner creates `SQLiteMarketCapturePoller` only when `--market-capture-db` is supplied. That mode additionally requires an explicit positive `--market-capture-max-age-sec` and explicit non-negative `--market-capture-start-after-sequence`; it does not invent a source DB path or cursor. The poller is not created in the runner's `else` path. A valid configured poller is therefore the tracked-source path for injecting those three aggregate types into the runtime.

### 3.4 Why the 404 is compatible with this source design

`ConsumerRuntime` stores market aggregate events separately and calls `build_market_snapshot` from the accepted component events. The app's `/v1/markets/{market}/snapshot` route returns 404 when the in-memory market snapshot is absent. Consequently, a running Consumer can be healthy and the Gateway can report realtime callbacks, while market snapshots remain absent if the required market aggregate events never arrive or fail quality/freshness gates.

## 4. Adjudication and confidence boundary

**Static-design conclusion:** the default tracked OpenAPI stock/futures bridges do not provide the three market aggregate event types needed by the market snapshot builder. The tracked code uses a separate, optional persisted-capture poller path for those aggregates.

This materially strengthens the hypothesis that a missing/unconfigured/unstarted market-capture ingestion path can explain an empty market snapshot in a runtime built from these exact source files.

It does **not** prove:
- that the user's current local Consumer uses these exact tracked blobs;
- that its launch command omitted `--market-capture-db`;
- that an approved existing capture database is present, correct, current, or safe to read;
- that an appropriate starting cursor or source freshness policy has been established;
- the actual root cause of the currently observed 404 or successful recovery.

The user's screenshot supports OpenAPI connectivity and generic callbacks, not callback event type, market aggregate acceptance, or snapshot freshness. The current `ServerType=PRODUCTION` display raises the risk of any operational change.

## 5. Next stage — minimum decision/evidence packet

Before any runtime or database-related operation, the project lead must prepare a decision packet containing:
1. Exact intended environment: production vs non-production, established by admissible evidence.
2. Exact Consumer source/run/config provenance, or a clear statement that it remains unknown.
3. Whether a separately approved existing capture source and fixed path exist; no database content access or broad path discovery.
4. Evidence for the source's `received_at` semantics, maximum age not exceeding 300 seconds, and an explicit non-negative starting sequence; no guessed defaults or historical backfill.
5. Exact allowed observation scope, exclusions, stop conditions, and expected proof artifact.
6. Explicit joint approval before any operation that changes the current process-inspection/DB/HTTP restrictions.

If these inputs cannot be established without prohibited access, keep the runtime gate blocked. Do not enable capture, read database contents, start/restart Consumer, issue HTTP/provider/OAuth requests, or write configuration under this review.

## 6. Current gates and safety

- Static OpenAPI-to-market event path trace: **COMPLETE**.
- Deployed/live source identity: **BLOCKED / UNKNOWN**.
- Market aggregate delivery/acceptance: **NOT PROVEN**.
- KOSPI/KOSDAQ snapshot freshness/completeness: **NOT PROVEN**.
- Consumer snapshot 404 root cause / recovery: **NOT PROVEN**.
- I-11: **B — DEFER SOURCE ACCESS**.
- BWU-07: **BLOCKED**.
- BWU-08: **NOT READY**.
- Issue #22: **OPEN**.

This was a GitHub-only code/document review. No local command, runtime/process inspection, HTTP request, DB access, configuration change, process/service lifecycle action, capture activation, GitHub Actions, `main` change, or PR mutation occurred. Preserve P1–P10, `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, capture disabled, maximum freshness 300 seconds, existing worktrees/logs/artifacts, and canonical path `D:\\chatgpr\\AI-Kiwoom-Gateway`.
