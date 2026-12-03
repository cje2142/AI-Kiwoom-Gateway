# Collector / Runner Static Composition Inventory — Gateway v0.1

작성일: 2026-12-03 (KST)
조사 기준 브랜치: `fix/storage-host-drain-accepted-work-20261203`
조사 기준 HEAD: `e3ae060cb59f2fdd2b5d2c967387a28f0f4fe62b`
문서 목적: 기존 Collector / Runner 생성·주입 경계를 재사용하여 P4 StorageIngestionRuntime에 연결 가능한지 정적으로 기록한다.

## 1. 결론

**P4 single-Writer injection contract exists; production application composition is not wired.**

- REST Collector base accepts one `StorageWriter` and submits Raw captures through it.
- Realtime Collector base accepts one async `storage_submitter` callback.
- `StorageIngestionRuntime` creates one SQLiteStore / allocator / realtime backend / StorageWriter and injects the same Writer into supplied REST collectors and its bound `submit` method into supplied realtime collectors.
- Existing Collector / Transport construction is external to the Runtime. The Runtime does not create TokenManager, transports, network sessions, subscriptions, or Runner tasks.
- Existing Gateway Ops launcher currently does not consume the storage-host policy or start / stop / report StorageIngestionHost.
- Existing Consumer process independently owns Adapter polling bridge tasks. It must not be silently handed to the Storage Host or made dependent on the Raw Writer DB.

This is an inventory and design boundary record, not an operational integration or activation approval.

## 2. Source inventory

| Family | Source | Constructor / interface | Responsibility | Storage path |
|---|---|---|---|---|
| REST common | `04_Core/src/ai_kiwoom_gateway/collectors/rest/base.py` | `BaseRestCollector(..., storage_writer=...)` | REST request → transport → RawCaptureBuilder | `_storage_writer.submit(capture)` |
| REST request builders | `collectors/rest/ka10051.py`, `ka10063.py`, `ka20001.py`, `ka90005.py` | `build_ka10051_request`, `build_ka10063_request`, `build_ka20001_request`, `build_ka90005_request` | Construct validated `CollectorRequest` data; not independent Writer/Runner objects | Used by REST Collector caller |
| Realtime common | `04_Core/src/ai_kiwoom_gateway/collectors/realtime/base.py` | `BaseRealtimeCollector(..., storage_submitter=...)` | WebSocket REAL frame validation/filtering → Raw capture | `_storage_submitter(capture)` |
| Realtime Runner | `collectors/realtime/runner.py` | `RealtimeSubscriptionRunner(transport, collector, token_provider, ...)` | Connect/authenticate/subscribe/receive/reconnect; delegates frames to collector | Indirect via BaseRealtimeCollector |
| OpenAPI Futures polling | `collectors/openapi_futures.py` | `OpenApiFuturesCollector(client, storage_submitter, session_id, ...)` | Poll Adapter localhost event cursor and build Raw capture | Injected submitter callback |
| Storage Runtime | `runtime/storage_ingestion.py` | `StorageIngestionRuntime(config, components=...)` | Own Store, allocator, realtime backend, single StorageWriter; inject Collector callbacks | Single queue / worker / sequence / ACK |
| Storage Host | `runtime/storage_ingestion_host.py` | `StorageIngestionHost(runtime, runners=..., rest_collectors=...)` | Own registered runner tasks, tracked REST operations and attached REST Schedulers | Starts Runtime before its registered runners; shuts down through coordinated drain |
| Consumer bridges | `consumer/openapi_stock_bridge.py`, `consumer/openapi_futures_bridge.py` | Constructed by Consumer API application | Poll Adapter localhost HTTP and feed in-memory ConsumerRuntime | Separate from Raw StorageWriter |
| Consumer launcher | `09_Validation/tools/run_consumer_api.py` | Builds ConsumerRuntime, both bridges and optional read-only Market Capture Poller | FastAPI startup/shutdown owns bridge task lifecycle | No StorageIngestionRuntime integration |

Note: REST request-builder modules are not concrete HTTP collector instances. Their caller / application-level factory still needs to be identified and assembled. Realtime WebSocket Runner and OpenAPI Futures Adapter poller are distinct collection mechanisms and must not be conflated.

## 3. P4 injection contract reuse

The existing `runtime/storage_ingestion.py` P4 implementation documents and implements:

1. `StorageIngestionComponents.rest_collectors` and `realtime_collectors` receive already-constructed instances.
2. Before database open, injection attributes are validated (`_storage_writer` / `_storage_submitter`).
3. Runtime creates one Store connection, allocator bound to that exact connection, one Realtime backend and one StorageWriter.
4. REST Collector receives that Writer object.
5. Realtime Collector receives `writer.submit`.
6. Startup order is schema/session → allocator/backend/writer → writer start → inject Collector submitters → RUNNING.
7. Shutdown rejects new Collector intake → drains/stops Writer → closes realtime segments only after clean Writer close → finalizes session → closes Store.

Existing owner-run Windows P4 evidence in the design record:
- exact P4 HEAD `8bb4d955563d41fe769fe7a3b449dd81bfda43bf`: P4 composition + P2 Writer lifecycle + P3 catalog tests **22 passed**.
- P1 regression set **21 passed**.
This is historical, targeted synthetic validation at that exact HEAD; it is not a validation of this inventory branch or the current PR #180 HEAD.

P5 historical owner-run evidence in the design record:
- exact P5 HEAD `4f92dccec158814af2c2a311fbb2558cf2b258d6`: P5 acceptance **5 passed**, combined P1–P4 regression **37 passed**.
This also does not authorize Ops / live runtime activation.

## 4. Missing application composition

No confirmed production application factory currently supplies all of the following as one deterministic composition:

- REST TokenManager and REST Transport;
- REST BaseRestCollector instance(s) plus the chosen request schedule / request builders;
- Realtime WebSocket Transport, BaseRealtimeCollector, subscription definitions and RealtimeSubscriptionRunner;
- Adapter polling OpenApiFuturesCollector, if that ingestion family is in scope;
- the explicit StorageIngestionConfig and StorageIngestionComponents;
- StorageIngestionHost RunnerBinding entries;
- attached REST Scheduler bindings;
- sanitized health/status and one lifecycle owner.

The next implementation unit is a **synthetic-only application composition factory**, not a production launcher edit. It should take explicit dependencies/configuration and construct Collector objects, pass those objects to StorageIngestionRuntime, and register runner closures with StorageIngestionHost. It must not implicitly acquire credentials or connect to network during object construction.

Before coding, confirm which Collector families are in the v0.1 storage scope:
- REST collectors using BaseRestCollector;
- Realtime WebSocket collectors using BaseRealtimeCollector + RealtimeSubscriptionRunner;
- OpenAPI Futures Adapter poller using OpenApiFuturesCollector.
Do not substitute Consumer bridges for any of these.

## 5. Lifecycle ownership decision

Current ownership observed:

- Windows Adapter owns OCX/OpenAPI+ callback ingestion and localhost HTTP/cursor interface.
- Consumer API process owns OpenAPI Stock/Futures HTTP polling bridges and optional read-only Market Capture Poller.
- StorageIngestionRuntime owns storage resources and the central Writer.
- StorageIngestionHost owns only RunnerBinding tasks, registered REST operations and attached REST Schedulers explicitly supplied to it.

No automatic discovery or ownership transfer exists. A new application factory must explicitly register only the Runner tasks it creates. It must not start duplicate Consumer bridge tasks or stop tasks owned by the Consumer process.

Preferred synthetic startup order:
1. Validate explicit config and all injection points before opening storage.
2. Construct non-started Collector / Transport / TokenManager objects without network side effects.
3. Start StorageIngestionRuntime and Writer.
4. Register/inject submitters.
5. Start only the explicitly owned runners.
6. Publish readiness only when Runtime and all required owned runners are healthy.

Preferred shutdown order:
1. Close public operation and scheduler intake.
2. Stop owned runners/transports and await their tasks.
3. Drain and stop Storage Writer.
4. Close realtime segments only after clean Writer stop.
5. Finalize capture session.
6. Close Store.
7. Report failed/CRASHED state if any step fails.

Consumer process lifecycle remains independent unless a separately approved design proves an explicit non-duplicating ownership model.

## 6. Existing Ops boundary

`10_Ops/config/storage_ingestion_host_v0.1.json` is explicitly:
- `enabled=false`;
- `activation_authorized=false`;
- `mode=SYNTHETIC_ONLY`;
- `production_path_allowed=false`;
- `network_start_allowed=false`;
- `oauth_allowed=false`;
- `live_subscription_allowed=false`;
- execution and orders disabled.

The config says it is not consumed by `start_gateway.ps1`. Existing `start_gateway.ps1`, `stop_gateway.ps1`, and `status_gateway.ps1` continue to manage existing Adapter / Consumer processes; this inventory does not authorize changing them.

Ops integration requires a separately reviewed design for:
- disabled-by-default config parsing and strict fail-closed policy;
- preflight of path, ACL, free space, schema, session and writer readiness;
- runner-before-writer start and runner-after-intake stop ordering;
- health/status integration and sanitized diagnostics;
- startup rollback, stale PID/state handling and duplicate-process prevention;
- no effect on Consumer or Adapter ownership.

## 7. Required next stages to complete Gateway v0.1

| Stage | Work | Exit evidence | Status |
|---|---|---|---|
| P1 | SQLite backend/catalog safety | Synthetic safety and failure-injection tests | Historical targeted Windows PASS |
| P2 | Generic StorageWriter lifecycle | Queue, shutdown, worker-failure and cancellation tests | Historical targeted Windows PASS |
| P3 | Realtime backend integration | Shared sequence, quarantine, reconciliation tests | Historical P3 test record; see validation caveat in design history |
| P4 | Storage Runtime composition root | Same-connection allocator, single Writer injection, lifecycle tests | Historical targeted Windows PASS |
| P5 | End-to-end synthetic storage acceptance | Mixed REST/Realtime, saturation, restart sequence, fatal worker, close-failure tests | Historical targeted Windows PASS |
| C1 | Collector / Runner inventory | Source inventory and ownership map | DONE — static only |
| C2 | Synthetic application composition factory | Explicit Collector construction, Writer injection, Runner registration tests | NOT STARTED |
| C3 | Lifecycle ownership & Consumer isolation regression | No duplicate bridge ownership; failure rollback and shutdown tests | NOT STARTED |
| C4 | Ops integration design / preflight | Disabled-by-default config, readiness/status/rollback tests | NOT STARTED |
| C5 | Operating-boundary synthetic validation | Full startup/stop/readiness and failure matrix in isolated paths | NOT STARTED |
| G1 | Storage readiness and durability evidence | Path/ACL/free-space, segment reconciliation, storage failure and recovery evidence | NOT PROVEN |
| G2 | Separately approved isolated operational acceptance | Operator approval and exact-head evidence | NOT APPROVED |
| G3 | v0.1 release gate | Traceable requirements, exact-head regression, documented limitations and owner approval | BLOCKED |

## 8. Explicit exclusions / safety

This inventory and next-stage plan do not authorize:
- editing or merging `main`;
- merging PR #180 or changing its base;
- GitHub Actions execution;
- modifying existing Adapter or Consumer runtime boundaries;
- starting/stopping real Adapter, Consumer, Collector, Scheduler or WebSocket sessions;
- OAuth/REST credentials, TR calls, production databases, live capture or real orders;
- setting `enabled=true` or `activation_authorized=true`.

All next implementation and validation should remain on a dedicated branch / isolated worktree and use fake transports, temporary storage paths and synthetic data until each separate gate is approved.
