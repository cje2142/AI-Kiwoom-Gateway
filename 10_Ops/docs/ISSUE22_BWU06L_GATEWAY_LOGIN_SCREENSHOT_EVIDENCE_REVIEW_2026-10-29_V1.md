# Issue #22 — BWU-06L Gateway / OpenAPI Login Screenshot Evidence Review V1

Date: 2026-10-29 KST  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22: **OPEN**  
Status: **USER-PROVIDED SCREENSHOT REVIEW COMPLETE; MARKET INGEST / RUNTIME IDENTITY NOT PROVEN**

## 1. Evidence item

- User-provided screenshot: `image(20261028-235838).png`
- SHA-256 of uploaded PNG: `ee06ff553545ceea15d6c3114d2feae13386c5c3ea7a38e3afcd56c8db410d56`
- Evidence type: visual screenshot of the user's Windows terminal and Adapter UI. No independent local process inspection or HTTP request was performed by the assistant for this review.
- The screenshot's filename and container file timestamp are not treated as authoritative screen-capture time. The screenshot shows a `LastRealtimeAt` timestamp, but freshness at capture time is not independently established.

## 2. Visible observations

The terminal first reports an initial state:
- `Overall: WAITING_FOR_OPENAPI_LOGIN`
- `Reason codes: OPENAPI_NOT_CONNECTED`
- `OpenAPI Connected: False`
- `ExecutionEnabled: false (enforced)`
- `Adapter process: RUNNING`
- `Consumer process: RUNNING`
- `Consumer health: READY_NO_DATA`
- `REST runtime: ON_DEMAND_READ_ONLY`
- `REST credentials: NOT_PRESENT`
- `Retention: 7 days / apply=False`

In the subsequent “Gateway Connection Diagnosis” visible in the same screenshot:
- `Connection verdict: OPENAPI_CONNECTED (API reports Connected=True)`
- `Gateway state: READY`
- `OpenAPI Connected: True`
- `ServerType: PRODUCTION`
- `FrontFutureCode: A016C000`
- `ExecutionEnabled: False`
- `RealtimeRegistered: True`
- `SetRealRegReturnCode: 0`
- `RawRealtimeCallbackCount: 5`
- `LastRealtimeAt: 2026-10-28T23:56:26.7658378+00:00`
- The console itself cautions: `CALLBACK_COUNT_GT_ZERO (not proof of current freshness)`.

The visible Consumer health JSON reports:
- `status: READY`
- `read_only: true`
- `execution_enabled: false`
- `raw_market_stream_exposed: false`
- `feature_usage_class: RESEARCH`

The Adapter UI reports:
- `State: READY`
- `OCX: True / Connected: True`
- `Realtime: True`
- `Execution: DISABLED`

The later connection diagnosis is consistent with login/connection having succeeded by that later diagnostic step; the earlier disconnected state is retained as the startup-stage observation, not treated as the final state.

## 3. What this evidence supports

- The user-provided screenshot shows that the Gateway reports OpenAPI connected in the later diagnostic and the Adapter UI reports READY / connected / realtime registered.
- The visible execution state remains disabled.
- At least five raw realtime callbacks were counted by the Gateway diagnostic, and a last-callback timestamp was displayed.
- The Consumer's health summary reports READY and read-only, but also reports `raw_market_stream_exposed=false` and `feature_usage_class=RESEARCH`.

## 4. What this evidence does not prove

- It does not prove the exact source revision, loaded module contents, or effective runtime configuration of the process.
- It does not prove that callbacks represent KOSPI/KOSDAQ market-level events, nor that those events reached or were accepted by `ConsumerRuntime`.
- It does not prove KOSPI/KOSDAQ snapshots or market bundles are present, complete, or within the 300-second freshness ceiling.
- It does not prove that `LastRealtimeAt` was within 300 seconds of the actual screenshot capture time; capture time is not independently established, and the console explicitly warns that callback count alone is not a freshness proof.
- It does not resolve whether the screenshot reflects the same exact source/run instance previously associated with PID 4116.
- The `PRODUCTION` server type is an environment-risk indicator, not permission for trading, Production REST capture, database access, or additional API calls.

## 5. Adjudication

The screenshot adds useful evidence of Gateway/OpenAPI connectivity and registered realtime callbacks at the time represented. It does not close the market-ingress or source/runtime-provenance gaps.

- I-11: **B — DEFER SOURCE ACCESS**.
- E1 source/runtime identity: **BLOCKED / UNKNOWN**.
- Market-event delivery to Consumer: **NOT PROVEN**.
- KOSPI/KOSDAQ snapshot freshness/completeness: **NOT PROVEN**.
- Consumer 404 root cause and recovery: **NOT PROVEN**.
- BWU-07: **BLOCKED**.
- BWU-08: **NOT READY**.
- Issue #22: **OPEN**.

## 6. Next step and safety

Continue with GitHub-only evidence reconciliation and the existing exact-scope decision boundary. Do not issue another HTTP request, poll the endpoints, access DB content, inspect process memory/handles/debugger, change configuration, restart/stop processes, or activate capture under this checkpoint. The authorized Desktop Commander device was observed OFFLINE during this turn, so no local command was run or claimed.

Any future local evidence batch must be grouped into one PowerShell stage targeting `D:\\chatgpr\\AI-Kiwoom-Gateway`, and must first have the required explicit scope approval. Preserve P1–P10, `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, capture disabled, and the maximum freshness ceiling of 300 seconds.
