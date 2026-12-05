# Storage Ingestion Provider Contracts and Availability v0.1

Status: SOURCE-INVENTORIED / APPLICATION COMPOSITION NOT WIRED  
Date: 2026-12-05  
Review base: PR #180 head `e3ae060cb59f2fdd2b5d2c967387a28f0f4fe62b` (itself based on `30dee569198616128d4e539b0a5189e77ba83ecd`)

## 1. Purpose and decision

This document inventories the actual input providers required by the three Storage Ingestion input families:

1. Kiwoom REST (ka10063 / ka90005).
2. Kiwoom 0B/0D Realtime WebSocket.
3. Windows OpenAPI+ Futures Adapter event bridge.

It separates (a) implementation exists, (b) historical bounded Production evidence exists, and (c) the provider is composed into a StorageIngestionHost-owned Application path. These are separate claims. Existing validation scripts are evidence of bounded source behavior; they are not the missing Application Factory and do not authorize live activation.

**Decision:** retain the three independent provider contracts. No provider is currently proven to be instantiated by a production Application composition root and transferred into the PR #180 StorageIngestionRuntime/Host lifecycle. Do not wire the Consumer API process into Storage Host to fill this gap.

## 2. Governing source and Ops boundaries

Review was performed against the PR #180 ancestry at the exact refs above. Relevant source contracts:

- `runtime/storage_ingestion.py`: accepts already-constructed REST and Realtime collector instances. It creates the one SQLiteStore / allocator / realtime backend / StorageWriter, starts Writer, then injects Writer into REST `_storage_writer` and Realtime `_storage_submitter`. It explicitly does not create transports, acquire tokens, connect to Kiwoom, or start Ops processes.
- `runtime/storage_ingestion_host.py`: accepts a Runtime, preconstructed `StorageRunnerBinding` values and registered REST collectors. It owns runner tasks, Host-gated REST operations, attached Scheduler shutdown and reverse runner closure. It explicitly creates no transports, tokens, network sessions or Ops processes.
- `10_Ops/config/storage_ingestion_host_v0.1.json`: `enabled=false`, `activation_authorized=false`, `mode=SYNTHETIC_ONLY`, `production_path_allowed=false`, `network_start_allowed=false`, `oauth_allowed=false`, `live_subscription_allowed=false`, `execution_enabled=false`, `orders_authorized=false`. It states it is design/preflight only and is not consumed by `start_gateway.ps1`.
- `10_Ops/config/ops_config_v0.1.json`: READ_ONLY, auto_start false, MANUAL_INTERACTIVE login, execution and orders false, REST ON_DEMAND_READ_ONLY, credentials named only by environment variable, Consumer Market Capture disabled by default.
- Existing `start_gateway.ps1`, `status_gateway.ps1`, `stop_gateway.ps1` own/report only Adapter and Consumer. They do not start, report or stop StorageIngestionHost.

Do not alter these safety settings in this contract task.

## 3. Family A — REST providers

### 3.1 Responsibility and current implementation

| Concern | Existing type / source | Contract |
|---|---|---|
| Credentials | `EnvironmentSecretProvider` | Read app key/secret from named process environment variables only; never persist/log values |
| Token issuance | `KiwoomTokenIssuer` implementing `TokenIssuer` | Uses explicit REST base URL, token path `/oauth2/token`, shared REST transport and SecretProvider |
| Token lifecycle | `TokenManager` | Owns refresh, expiry safety margin and concurrent refresh synchronization |
| HTTP | `HttpxRestTransport` | Async HTTP transport; transport interface is injected into collector |
| Request construction | `build_ka10063_request`, `build_ka90005_request` | Pure request builders; they do not issue requests |
| Collection | `BaseRestCollector` | Needs base URL, collector/session IDs, timeout, TokenManager, RestTransport, StorageWriter, optional endpoint resolver; `collect(request)` sends one request then submits one Raw capture |
| Scheduling | `RestSchedule`, `RestScheduler`, Host `rest_schedule()` | Request factory and Host-gated submit callback are explicit; scheduler lifecycle must be attached before Host.start |

### 3.2 Existing validation composition

The production-only validation tools compose their own one-shot graph:

`EnvironmentSecretProvider -> KiwoomTokenIssuer -> TokenManager`  
`HttpxRestTransport -> KiwoomTokenIssuer and BaseRestCollector`  
`SQLiteStore -> StoreSequenceAllocator -> StorageWriter -> BaseRestCollector`  
`build_ka10063_request / build_ka90005_request -> collector.collect()`

They use explicit `--ack-read-only-production` acknowledgement and a per-tool validation resolver. The resolver checks the endpoint name, read-only flag, SPEC_VERIFIED status and exact expected path, then returns a locally enabled copy of the endpoint spec. These validation resolvers are intentionally scoped to the validation scripts; they are not the default endpoint policy and must not be copied into the production Application path as an implicit enablement mechanism.

Historical source evidence:
- `KA10063_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`: bounded Production read-only sample of 800 rows; source and Normalizer/DQ replay promotion review recorded. The journal explicitly states this does not enable the default REST registry.
- `KA90005_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md` and `KA90005_PRODUCTION_SERIES_v0.1.md`: six bounded Production captures, 161 candidates, freshness/progression and replay review recorded. Auto-promotion false; default registry not enabled.

### 3.3 Settings mapping

| Setting | Existing source | Application contract |
|---|---|---|
| Environment | `ops_config_v0.1.json: rest.mode` = `ON_DEMAND_READ_ONLY` | REST source requests are on-demand unless a separately approved bounded schedule is specified |
| Credential names | `rest.app_key_env`, `rest.app_secret_env` | Pass names to SecretProvider; do not pass actual values in config |
| Base URL | Validation tool constant `https://api.kiwoom.com`; demo endpoint defined in runtime validation config | Environment-specific explicit input, never inferred from credentials or a mutable global |
| Token path | Validation tool constant `/oauth2/token` | Explicit provider configuration |
| Timeout | Validation scripts use 10 seconds; collector constructor requires timeout | Explicit timeout in provider set |
| Endpoint selection | REST endpoint registry | Must use default deny-by-default policy; ka10063/ka90005 remain `enabled=false` until a separately reviewed policy change |
| Request values | Request builder arguments | Supplied by caller; do not hard-code date, market or investor identity in infrastructure |

### 3.4 Missing / unavailable dependencies

- No reusable Application-level REST provider factory currently constructs SecretProvider, issuer, TokenManager, HttpxRestTransport, request suppliers and BaseRestCollector as one declared lifecycle.
- The validation tools' local SQLiteStore / StorageWriter are not the PR #180 StorageIngestionRuntime Writer. Reusing them as the production store would create a second Writer/DB ownership path and is prohibited.
- No approved production schedule table/cadence, on-demand trigger owner, request context provider or error/retry policy is supplied by `ops_config_v0.1.json`.
- REST endpoint Registry remains disabled. A past Production validation does not authorize changing it.
- Process environment availability of the required key/secret values is not established by repository source; no credentials were read during this review.
- No explicit close/ownership contract currently groups the shared `HttpxRestTransport` with the TokenIssuer and REST Collector lifecycle in Host.
- Host `rest_collectors` support is present, but a production set of actual Collector objects and schedules is not supplied.

**Disposition:** code and historical Production source evidence exist; current Host-owned REST provider composition and operating inputs are NOT AVAILABLE / NOT AUTHORIZED.

## 4. Family B — 0B/0D Realtime WebSocket providers

### 4.1 Responsibility and current implementation

| Concern | Existing type / source | Contract |
|---|---|---|
| Credentials | `EnvironmentSecretProvider` | Read environment names for the chosen environment |
| Token issuance | `KiwoomTokenIssuer` | Explicit HTTP URL and `/oauth2/token`, shared HTTP transport |
| Token lifecycle | `TokenManager` | Async refresh and expiry handling |
| Runner token callback | Validation-local async `token_provider()` | Calls `get_valid_token()` and returns token string; no long-term provider object currently exists |
| WebSocket | `KiwoomRealtimeWebSocketTransport` | Explicit base URL, timeout, LOGIN ACK and PING handling |
| Subscription | `RealtimeSubscription` | Explicit subscription ID, symbol tuple, endpoint tuple, group/refresh options |
| Collection | `BaseRealtimeCollector` | Session/collector identity and async Raw submitter; emits Raw entries only for endpoints present in subscription and SPEC_VERIFIED |
| Runner | `RealtimeSubscriptionRunner` | Owns connect/auth/subscribe/receive/reconnect loop and `close()`; requires transport, collector and token callback |

### 4.2 Existing validation composition

`09_Validation/tools/realtime_0b0d_validation_common.py` provides the concrete reference graph:

- DEMO: `https://mockapi.kiwoom.com`, `wss://mockapi.kiwoom.com:10000`, secret environment names `APP_KEY_MOCK` / `APP_SECRET_MOCK`.
- PRODUCTION: `https://api.kiwoom.com`, `wss://api.kiwoom.com:10000`, secret environment names `KIWOOM_APP_KEY` / `KIWOOM_APP_SECRET`.
- One `HttpxRestTransport` is shared between `KiwoomTokenIssuer` and the token manager's issuer path.
- An async token callback obtains a valid token from TokenManager.
- A bounded `RealtimeSubscriptionRunner` receives the WebSocket transport, BaseRealtimeCollector and callback.
- The validation code writes with a standalone RealtimeSegmentStorageWriter and standalone SQLite store, not StorageIngestionRuntime's central Writer.
- The tool closes Runner and HTTP transport in its finally block. The runner closes its WebSocket.

Historical source evidence:
- `REALTIME_0B0D_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`: bounded Production 0B/0D capture on 005930 (23 trade and 10 orderbook events), segment audit and Normalizer/DQ replay recorded; execution/orders disabled, auto-promotion false.
- This verifies source semantics and the bounded validation graph. It does not prove Host-owned Production composition.

### 4.3 Settings mapping

| Setting | Existing source | Application contract |
|---|---|---|
| Environment | `RuntimeEnvironment` in validation common | Explicit DEMO or PRODUCTION object; must not be selected implicitly |
| HTTP token URL | `RuntimeEnvironment.http_base_url` | Same environment as selected WebSocket |
| WebSocket URL | `RuntimeEnvironment.websocket_base_url` | Exact permitted Kiwoom host and port |
| Secret variable names | `app_key_env`, `app_secret_env` | Environment-specific names; do not persist values |
| Timeout | validation CLI bounded timeout | Explicit connect/receive timeout |
| Reconnect | Runner `max_reconnect_attempts` | Explicit finite retry budget; production value needs approval |
| Subscription | validation CLI `symbol`, `types` | Explicit allowlisted symbol/endpoint set and unique subscription ID |
| Registry | `REALTIME_ENDPOINTS` | 0B and 0D currently `enabled=false`; no automatic activation |

### 4.4 Missing / unavailable dependencies

- The validation's `token_provider()` is a nested closure, not a reusable Application provider object; no production injection point has been identified.
- No operating configuration supplies Storage Host session ID, Collector ID, subscription ID, symbols, 0B/0D activation decision, refresh behavior or reconnect budget for an approved Host run.
- The registry denies 0B/0D because `enabled=false`. Past Production validation does not authorize enabling it.
- Validation creates its own store, allocator and RealtimeSegmentStorageWriter. It cannot be reused directly alongside StorageIngestionRuntime without violating the single central Writer ownership boundary.
- StorageIngestionRuntime accepts an already-created realtime collector and injects submitter, but does not create the Runner or connect the collector to the Runner.
- StorageIngestionHost can own a generic RunnerBinding, but no concrete Application binding supplies this Runner and its close callback.
- The Host's generic Runner task is canceled before the Host calls its binding's close method. The exact runner cancellation, task completion and transport close contract must be tested as a combined ownership case before composition is accepted.
- Current Ops settings explicitly prohibit network start, OAuth and live subscriptions for this Host configuration.

**Disposition:** reusable provider implementations and historical bounded Production evidence exist; Host-owned live subscription input contract is NOT APPROVED / NOT AVAILABLE.

## 5. Family C — Windows OpenAPI+ Futures Adapter bridge

### 5.1 Responsibility and current implementation

| Concern | Existing type / source | Contract |
|---|---|---|
| OCX / login / realtime registration | C# Windows Adapter process | Separate Windows x86 process and explicitly operator-controlled login |
| Core HTTP client | `OpenApiWindowsClient` | Read-only localhost HTTP client, default `http://127.0.0.1:18765`; rejects other base URLs |
| Adapter event reader | `events_after(after_sequence, limit)` | Fetches bounded event sequence, checks every event has `ExecutionEnabled is False`, reports overflow |
| Raw mapping | `OpenApiFuturesCollector` | Converts event into Raw capture, submits via injected callback, advances Adapter sequence only after persisted acknowledgement |
| Polling loop | Not included in `OpenApiFuturesCollector` | A distinct Runner/Binding is required; must define poll cadence, limit, cancellation and error behavior |
| Host lifecycle | `StorageRunnerBinding` | Must own exactly one polling task and its client close callback |

Historical source evidence:
- `OPENAPI_FUTURES_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`: the Adapter/OCX path captured 68 events in a bounded interval with strictly increasing unique AdapterSequence and no overflow; execution/orders disabled.
- `OPENAPI_WINDOWS_ADAPTER_BATCH3_v0.1.md`: C# Adapter / local Python bridge validation recorded.
- Adapter README documents localhost-only read API and explicit interactive login; default Adapter stock subscription is empty and opt-in.

### 5.2 Settings mapping

| Setting | Existing source | Application contract |
|---|---|---|
| Host/port | `ops_config_v0.1.json: adapter.bind_host/port` | Use configured localhost endpoint only; Client currently permits 127.0.0.1 or localhost on port 18765 |
| Login | `openapi_login=MANUAL_INTERACTIVE`, Adapter login flag | Existing operator-owned Adapter process; no Host-managed login |
| Adapter process | Ops launcher | Do not start/restart it from Storage Host |
| Execution safety | adapter event field + global Ops safety | reject any event without `ExecutionEnabled=false`; no order methods |
| Cursor | Collector `start_after_sequence` | Require explicit checkpoint/recovery policy; default zero is not an approved production restart cursor |
| Batch limit | Client requires 1..1000 | Explicit poll batch size |
| Poll cadence | Not specified for this collector | Not available; do not borrow Consumer Bridge interval without evidence |
| Error/overflow policy | Client/Collector surface overflow and continuity state | Must pause/reset or mark RESET_REQUIRED; never silently skip |

### 5.3 Missing / unavailable dependencies

- OpenAPI Futures writer injection is now explicitly supported: `OpenApiFuturesCollector.bind_storage_submitter()` is accepted by `StorageIngestionRuntime`, which binds the central `StorageWriter.submit` at start and a rejecting callback during shutdown. This seam was validated at integrated exact HEAD `39e67b556d80b1dcd748734cfd041b8980641e00` (Windows/Python 3.12: 532 passed). This resolves collector-to-writer injection only; it does not provide a production poll Runner, cadence, durable cursor, restart/overflow recovery or Host-owned production provider composition.
- No Host-owned poll loop/Runner implementation for `OpenApiFuturesCollector` has been identified.
- No approved Storage Host config key supplies the Client base URL, poll cadence, batch size, initial/recovered cursor or collector identity.
- Existing Consumer OpenAPI Futures Bridge is a separate ConsumerRuntime ingestion path and is not this Raw Collector; its lifecycle belongs to `run_consumer_api.py`. Do not reuse its task or change its owner.
- The Adapter process lifecycle and login remain operator-controlled. Storage Host must neither start nor stop the Adapter.
- The current Adapter README describes production futures OCX validation at its historical checkpoint but also notes current market-time status may be pending in a later feature area; historical evidence is not a current runtime health check.
- No current source evidence proves Adapter is running, connected or producing new events now. No local health endpoint was called in this documentation task.
- A durable sequence checkpoint/restart and buffer-overflow recovery policy is required; the Collector's constructor default `start_after_sequence=0` alone is not sufficient.

**Disposition:** localhost-only client and collector exist, with historical Production source evidence; Host-owned polling provider and operational cursor/cadence are NOT AVAILABLE.

## 6. Cross-family ownership and unavailable inputs

The following are shared Application-level requirements, not responsibilities of the individual provider classes:

1. One explicit environment selection per provider family; no mixed Production/DEMO credentials and URLs.
2. One StorageIngestionRuntime as sole owner of Store, allocator, Raw backends and central StorageWriter.
3. Existing Collector objects are constructed before Runtime.start and passed through StorageIngestionComponents. Runtime injects the Writer. No other Writer or standalone Raw DB may coexist.
4. Every long-running runner is represented by one uniquely named StorageRunnerBinding with deterministic run and close ownership.
5. Each REST Collector is registered exactly once with Host; each RestSchedule uses Host.rest_schedule / Host submitter and scheduler is attached before Host.start.
6. ConsumerRuntime and Consumer API remain independent/read-only. Consumer MarketCapturePoller is a read-only DB reader and is not a substitute for Raw Writer.
7. Ops activation and process orchestration remain outside this source contract and require a separate approved design.

### Missing input register

| Input / dependency | REST | Realtime 0B/0D | OpenAPI Futures |
|---|---|---|---|
| Secret env values available to process | Unverified / not accessed | Unverified / not accessed | Not required by Collector; Adapter login independently owned |
| Environment/base URL selection | Validation scripts only; Ops uses ON_DEMAND_READ_ONLY | Validation common only; no Ops Host selector | Localhost address fixed/controlled |
| Host session/collector identities | Not supplied | Not supplied | Not supplied |
| Concrete Collector instances built for Host | No | No | No |
| Request/Subscription values | No approved request schedule or caller | No approved symbol/type subscription | No approved poll request/cursor |
| Token provider callback in Host app | No | Validation-local closure only | Not applicable |
| Runner/polling binding | REST Scheduler API exists, but no real schedules/Collectors supplied | No real binding supplied | No polling runner supplied |
| Registry activation approval | Disabled | Disabled | Client's read-only route; Adapter must already be operator-ready |
| Durable restart cursor | Not applicable to one-shot REST | No provider sequence; transport continuity only | Required and not configured |
| Runtime operational permission | Denied by SYNTHETIC_ONLY config | Denied by SYNTHETIC_ONLY config | Network start denied by Host policy |

## 7. Readiness gates before any Application Factory implementation

Do not implement a factory that silently fills these absent dependencies with guesses. The next work must first produce explicit, reviewable inputs:

- REST: decide whether ka10063/ka90005 are still only manual validation/on-demand tools or whether a separately approved Raw capture schedule is required; keep Registry disabled until separately authorized.
- Realtime: define whether a new Host-owned 0B/0D session is in scope; identify approved subscription symbols and Registry policy without turning it on during this work.
- OpenAPI Futures: define Host-owned poll cadence, batch size, persistent cursor/recovery semantics and ownership of the existing Adapter process (Adapter stays outside Host).
- Shared: define Runtime config path/schema and lifecycle/health integration only after all inputs have an authorized source.

Only after those contracts are supplied should a synthetic Application composition test instantiate fake providers with deterministic values, verify Writer injection happens before runner start, verify no provider starts during object construction, and verify Host shutdown closes runners before Runtime. Synthetic PASS must not be labeled Production readiness.

## 8. Non-actions / safety

This task is source/documentation only:
- no HTTP/OAuth/token issuance, WebSocket connection, Adapter/Consumer health call, TR request or market-data collection;
- no reading or writing credentials;
- no production database or Raw runtime data access;
- no process start/stop/restart or login;
- no Registry enablement, Ops activation, execution or order operations;
- no existing Ops or Consumer code changes;
- no GitHub Actions run;
- no Main change, no merge, no retarget and no promotion.

## 9. Source inventory

Reviewed:
- `runtime/storage_ingestion.py`
- `runtime/storage_ingestion_host.py`
- `scheduling/rest_scheduler.py`
- `collectors/rest/base.py`
- `collectors/rest/endpoint_registry.py`
- `collectors/rest/ka10063.py`, `ka90005.py`
- `auth/token_manager.py`, `auth/protocol.py`
- `transport/httpx_transport.py`, `transport/realtime_websocket.py`
- `collectors/realtime/base.py`, `collectors/realtime/runner.py`, `collectors/realtime/endpoint_registry.py`
- `collectors/openapi_futures.py`, `openapi_windows/client.py`
- `09_Validation/tools/capture_ka10063_production_readonly.py`
- `09_Validation/tools/capture_ka90005_production_readonly.py`
- `09_Validation/tools/realtime_0b0d_validation_common.py`
- `09_Validation/tools/run_consumer_api.py`
- `10_Ops/config/ops_config_v0.1.json`
- `10_Ops/config/storage_ingestion_host_v0.1.json`
- `10_Ops/scripts/start_gateway.ps1`, `status_gateway.ps1`, `stop_gateway.ps1`
- Existing Production evidence journals for REST, 0B/0D and OpenAPI Futures dated 2026-09-28.

End state: provider contracts documented; all missing dependencies explicitly marked unavailable; no Application Factory or live wiring introduced.
