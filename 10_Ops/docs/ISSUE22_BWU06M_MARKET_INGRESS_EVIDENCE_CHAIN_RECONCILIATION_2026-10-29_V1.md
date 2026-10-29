# Issue #22 — BWU-06M Market-Ingress Evidence-Chain Reconciliation V1

Date: 2026-10-29 KST  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22: **OPEN**  
Status: **GITHUB-ONLY SOURCE/EVIDENCE CHAIN REVIEW COMPLETE; LIVE MARKET INGEST NOT PROVEN**

## 1. Objective

Reconcile the new Gateway/OpenAPI connection screenshot with the existing tracked Consumer source path, and define the minimum evidence that would distinguish a successful OpenAPI connection from accepted KOSPI/KOSDAQ market events and a fresh Consumer snapshot. Do not repeat prior runtime probes or manifest diagnostics.

## 2. Exact tracked-source evidence

The following files were fetched from `docs/issue22-stepwise-plan-20261026` and reviewed in this checkpoint:

1. `09_Validation/tools/run_consumer_api.py`
   - Blob SHA: `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`
   - The runner always constructs `OpenApiFuturesConsumerBridge` and `OpenApiStockConsumerBridge`.
   - Market-capture ingestion is optional. `--market-capture-db` defaults to `None`; if it is not supplied, `app.state.market_capture_ingestor` and `app.state.market_capture_poller` are set to `None` and no market poller task is started.
   - If `--market-capture-db` is supplied, the runner requires an explicit positive `--market-capture-max-age-sec` and non-negative `--market-capture-start-after-sequence`; this option does not infer a production path or cursor.
2. `04_Core/src/ai_kiwoom_gateway/consumer/runtime.py`
   - Blob SHA: `fcd6b4dd2fbf9c11fd30b98f6bc1efdb8ef6cd2a`
   - Market event types are `PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, and `MARKET_INVESTOR_FLOW`.
   - Each market event must include an explicit market key; events with `quality_report.gate_action == BLOCK` are not retained for market snapshot construction. The source logic stores accepted component events and publishes a market snapshot when its builder returns one.
3. `04_Core/src/ai_kiwoom_gateway/consumer/app.py`
   - Blob SHA: `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1`
   - `/v1/markets/{market}/snapshot` returns 404 when `consumer.market_snapshot(market)` is `None`. A 404 indicates no snapshot payload in that runtime at the time of a prior observation; it does not identify an upstream failure layer.
4. `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py`
   - Blob SHA: `4114662d8a9710a722aff8b6dbc66c7225c17495`
   - The persisted-capture ingestion path handles market REST collector outputs and validates explicit market mapping, timestamps, quality and a configured freshness gate. Its diagnostics identify `freshness_basis=RECEIVED_AT_AGE_ONLY`; the `ka90005` source-verification marker is `PENDING_DIRECT_RUNTIME`. Static implementation does not prove the live process created or started this poller.
5. `04_Core/src/ai_kiwoom_gateway/consumer/openapi_futures_bridge.py`
   - Blob SHA: `ca17b18b0fe61c77decb219335b4bfb32ba57316`.
6. `04_Core/src/ai_kiwoom_gateway/consumer/openapi_stock_bridge.py`
   - Blob SHA: `4aff7bc88451084282e07fbe167600f9d144aba7`.
7. `04_Core/src/ai_kiwoom_gateway/snapshot/market.py`
   - Blob SHA: `b0d32ff64dca7aa66aca9fe8c12aa4baadf5bcc8`.

These are tracked-source findings on the documentation branch, not proof that these exact files/modules are loaded by the currently displayed local processes.

## 3. Screenshot reconciliation

The user screenshot was separately recorded in BWU-06L. It shows the later diagnostic as `OPENAPI_CONNECTED`, Gateway `READY`, `RealtimeRegistered=True`, return code `0`, raw realtime callback count `5`, and `ExecutionEnabled=False`. The Consumer summary shows `READY`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, and `feature_usage_class=RESEARCH`.

Interpretation:
- The screenshot supports that the Gateway reports an OpenAPI connection and registered realtime callbacks at the represented diagnostic point.
- It does not show event-type labels, `market=KOSPI/KOSDAQ`, Consumer accepted-event counters, current poller diagnostics, or market snapshot responses.
- Raw realtime callback count cannot be equated with any of the three Consumer market event types.
- The screen's `LastRealtimeAt` value is not proven to be within 300 seconds of actual capture time.
- It does not show that the running Consumer was launched with `--market-capture-db`, a valid max-age, or an explicit start cursor.

Therefore successful login / generic realtime callbacks are not market-ingress acceptance evidence.

## 4. Minimum proof required for the market-ingress gate

A future properly authorized evidence stage must establish, without inference:

1. Exact Consumer process identity and the source/release/config identity attributable to that process start.
2. Whether the same process launched the optional market capture poller and whether the required DB path, max age, and cursor were supplied; no guessed or default path/cursor.
3. For both `KOSPI` and `KOSDAQ`, evidence of the expected market event types, explicit market mapping, timezone-aware timestamps, non-BLOCK quality decisions, and accepted-ingestion result.
4. Snapshot payload presence and completeness, with event timestamps/freshness evidence demonstrating compliance with the immutable 300-second ceiling. A callback count, health status, `/v1/capabilities`, or stored configuration alone is insufficient.
5. Any gap between capture ingestion and Consumer acceptance must be attributed to evidence, not assumed from the historical `events_rejected=198` count.

The prior five-GET authorization is consumed, and the current operating restriction prohibits further HTTP/provider/OAuth requests. This document does not authorize any new request, DB-content access, process inspection, service lifecycle action, source instrumentation, runtime/configuration change, or capture activation. The Desktop Commander device was OFFLINE at the last device check; no local operation was performed for this stage.

## 5. Decision and current gates

- BWU-06M GitHub-only source/evidence-chain reconciliation: **COMPLETE**.
- OpenAPI connection: supported by the user screenshot as historical visual evidence.
- Consumer market-ingress acceptance: **NOT PROVEN**.
- KOSPI/KOSDAQ snapshot freshness/completeness: **NOT PROVEN**.
- E1 source/runtime identity: **BLOCKED / UNKNOWN**.
- I-11: **B — DEFER SOURCE ACCESS**.
- Consumer snapshot 404 root cause and recovery: **NOT PROVEN**.
- BWU-07: **BLOCKED**.
- BWU-08: **NOT READY**.
- Issue #22: **OPEN**.

## 6. Recommended next stage and guardrails

Recommended next step is a jointly approved, exact-scope evidence method that can bind a runtime instance to loaded source/config identity and show market-ingress diagnostics without violating current protections. The BWU-06J PID-only query is insufficient by itself. Do not execute a process/runtime query until its existing prohibition is explicitly amended.

Preserve the canonical path `D:\\chatgpr\\AI-Kiwoom-Gateway`, P1–P10, `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, capture disabled, 300-second freshness ceiling, all existing worktrees/logs/artifacts, no GitHub Actions, no `main` or PR mutation, no extra HTTP/provider/OAuth, no DB content access, no process memory/handles/debugger, and no process/service lifecycle actions.
