# Runtime Provider / Consumer Validation Checkpoint — 2026-11-23

## Scope and safety

This checkpoint records an operator-provided local runtime observation for the isolated worktree:
`AI-Kiwoom-Gateway-Runtime-Provider-20261122`.

- Observation only; no source/configuration changes were performed as part of this checkpoint.
- Adapter and Consumer were queried through localhost read-only endpoints.
- Consumer reports `read_only=true` and `execution_enabled=false`.
- Adapter reports `ExecutionEnabled=False`.
- No orders, trades, REST market-data calls, TR/history probes, credentials, account identifiers, or raw tick payload archives are included.
- This checkpoint is separate from the frozen Gateway v0.1 contract and does not promote feature policy or modify main.

## Observed runtime evidence (operator output)

### Adapter realtime endpoints — localhost:18765

Endpoint: `GET /futures/realtime/latest`

- Latest trade event: `FUTURES_TRADE_RAW`, symbol `A016C000`, sequence `3115`.
- Latest orderbook event: `FUTURES_ORDERBOOK_RAW`, symbol `A016C000`, sequence `3118`.
- Both events report `SourceVerification=VERIFIED_DIRECT_FID_REGISTRY`.
- Both events report `ExecutionEnabled=False`.

Endpoint: `GET /futures/realtime/events?after_sequence=0`

- `oldest_sequence=1`
- `latest_sequence=3121`
- `event_count=500`
- `overflow` was blank/null in the displayed PowerShell output.
- First returned events included orderbook and trade types with populated FID dictionaries.
- The first three shown records had sequences 1, 3, and 4, timestamps, symbol `A016C000`, and direct FID registry verification.

Prior adapter status/health evidence supplied in this session:

- Adapter state `READY`, OpenAPI connected `true`.
- Server type `PRODUCTION`.
- Futures realtime registered `true`, registration return code `0`.
- Raw realtime callback count was greater than zero (prior observation: 1,049).
- Execution remained disabled.

### Consumer endpoints — localhost:18766

Endpoint: `GET /health`

- `status=READY`
- `api_version=0.1`
- `read_only=true`
- `execution_enabled=false`
- `raw_market_stream_exposed=false`
- `feature_usage_class=RESEARCH`

Endpoint: `GET /v1/capabilities`

- `consumer_contract_version=0.1`, `api_version=0.1`
- `read_only=true`, `execution_enabled=false`, `localhost_only_runner=true`
- `broker_native_fields_exposed=false`, `raw_market_stream_exposed=false`
- Reported data products as AVAILABLE: stock_snapshot, futures_context, quality_state, consumer_bundle, compact_websocket, market_snapshot, sector_snapshot.
- Market snapshot components: program_flow, primary_market_index, breadth, aggregate_investor_flow report AVAILABLE_DIRECT_RUNTIME; reference_index reports PARTIAL_KOSPI200_CONTEXT_ONLY.
- Sector snapshot components: sector_index_breadth, sector_investor_flow, market_reference report AVAILABLE_DIRECT_RUNTIME; relative_strength reports RESEARCH; validation_scope is REPRESENTATIVE_SECTOR_PATHS.
- feature_policy.default_usage_class is RESEARCH; core_feature_set is empty; automatic_promotion is false.
- AI_MARKET_MASTER available_now lists stock_snapshot, futures_context, quality_state, consumer_bundle, market_snapshot, sector_snapshot.
- AI_TRADING_MASTER available_now lists stock_snapshot, futures_context, quality_state, consumer_bundle.
- The displayed pending arrays are empty.

## Evidence-based assessment

| Gate | Assessment | Basis / limitation |
|---|---|---|
| Adapter/OpenAPI+ connected | PASS (observed) | Prior supplied /status and /health output |
| Futures realtime registration | PASS (observed) | RealtimeRegistered=true, return code 0 |
| Trade and orderbook callbacks | PASS (observed) | Both latest endpoint records and callback count |
| Raw FID payload presence | PASS (observed) | Sampled event Fields dictionaries populated |
| Event sequence/store visibility | PASS (observed) | Sequence range and 500 returned events |
| Consumer health/read-only guard | PASS (observed) | /health response |
| Consumer capability contract | PASS (reported) | /v1/capabilities response |
| Adapter-to-Consumer actual futures payload ingestion | NOT VERIFIED | Health/capability metadata does not prove a Consumer futures snapshot contains fresh values |
| Consumer data freshness/quality | NOT VERIFIED | No consumer futures-context payload or quality-state response sampled in this checkpoint |
| End-to-end correctness against broker source values | NOT VERIFIED | No independent value reconciliation performed |

## Next minimal validation

Read-only query only: inspect the actual Consumer futures-context product and its quality/freshness metadata for `A016C000`, using the documented Consumer API route already present in the running service. Do not assume a route; confirm the exact route from the repository's current Consumer API source before invoking it.

Do not run history/TR probes, REST OAuth requests, capture writers, scheduler/watchdog/recovery actions, or any order path. Keep execution disabled. Do not change Gateway environment, frozen contracts, feature weights/policies, or main.


## Follow-up — Consumer futures payload and bundle validation (operator output)

Queries against Consumer localhost port 18766 for symbol `A016C000`:

- `GET /v1/futures/A016C000/context` returned a populated context.
- `GET /v1/quality/futures/A016C000` returned two quality events.
- `GET /v1/bundle/futures/A016C000` returned a populated bundle.

### Consumer futures context observed

- `snapshot_time=2026-11-23T01:16:25.347323+00:00` (10:16:25.347 KST).
- Quote: last 721.0, best bid 721.05, best ask 721.2.
- Cumulative volume 53,150; cumulative turnover 9,676,998.0.
- Open interest 172,471; open interest change 0.
- Basis context returned: KOSPI200 722.85, market basis -1.85, theoretical basis 1.12, theoretical price 723.97, divergence -0.41.
- Participant flow values are null; verification status is HOLD.
- Microstructure feature version `microstructure-0.1.0`; usage class remains RESEARCH.
- Trade and orderbook data quality both VERIFIED; continuity CONTIGUOUS.

### Consumer quality events observed

- `FUTURES_TRADE_PRINT`: `VERIFIED / ACCEPT`, source time 10:16:24 KST, received at 10:16:24.543884 KST, store sequence 55920.
- `FUTURES_ORDERBOOK_SNAPSHOT`: `VERIFIED / ACCEPT`, source time 10:16:25 KST, received at 10:16:25.347323 KST, store sequence 55924.
- Both quality events report `CONTIGUOUS`.

### Consumer bundle observed

- Bundle schema `0.1`, generation and snapshot_generation `41575`.
- Readiness state `READY`; meaning explicitly states `DATA_READINESS_ONLY_NOT_TRADING_ACTION`.
- Required trade and orderbook events both have latest gate `ACCEPT`.
- Continuity is `CONTIGUOUS`.
- Constraints explicitly retain `read_only=true`, `execution_enabled=false`, broker-native fields hidden, raw market stream hidden, and feature usage class `RESEARCH`.

## Updated evidence-based assessment

| Gate | Assessment | Basis / limitation |
|---|---|---|
| Adapter/OpenAPI+ connected and futures realtime registered | PASS (observed) | Prior /status and /health evidence |
| Adapter raw futures trade/orderbook callbacks | PASS (observed) | Adapter latest/events output; populated FID fields |
| Consumer futures-context payload exists | PASS (observed) | Actual context response for A016C000 |
| Consumer trade/orderbook quality gates | PASS (observed) | Both events VERIFIED / ACCEPT |
| Consumer event continuity | PASS (observed) | Both quality events and bundle report CONTIGUOUS |
| Consumer futures bundle readiness | PASS (observed) | Bundle readiness READY, data-readiness-only |
| Read-only / execution-disabled restrictions | PASS (observed) | Consumer health, capabilities and bundle constraints |
| Participant flow verification | HOLD | Foreign and institution net-buy values null; verification_status HOLD |
| Feature promotion | NOT AUTHORIZED / RESEARCH | Feature usage remains RESEARCH; auto-promotion false |
| Consumer freshness relative to latest Adapter observation | STALE / NOT PASS | Consumer snapshot 10:16:25 KST vs prior Adapter latest event 11:20:44 KST; about 64m19s behind |
| Live Adapter-to-Consumer propagation | NOT VERIFIED | Consumer has data, but observed payload is materially older than Adapter latest output; matching event lineage/sequence has not been proven |
| Independent broker-value reconciliation | NOT VERIFIED | No independent source comparison performed |

The timestamps above are from separately sampled endpoints. The 64m19s gap is a cross-sample observation, not a measured continuous lag. Re-sample both endpoints within one short window before concluding the actual current lag or diagnosing the cause.

## Next minimal validation — paired freshness sample

Perform read-only sampling only, within the same PowerShell session and immediately one after the other:

1. Adapter `GET /futures/realtime/latest` on port 18765: record each trade/orderbook `ReceivedAt` and `AdapterSequence`.
2. Consumer `GET /v1/futures/A016C000/context` on port 18766: record `snapshot_time`.
3. Consumer `GET /v1/quality/futures/A016C000`: record each `source_time`, `received_at`, `store_sequence`, and `continuity_status`.

Do not infer direct adapter-to-consumer linkage from capabilities or a READY bundle. Compare timestamps and repeat once after a short interval to see whether the Consumer snapshot advances with the Adapter. If it does not, inspect the existing read-only runtime status/diagnostics and source wiring before considering any change.

No history/TR probe, REST OAuth request, writer/capture operation, restart/relogin, scheduler/watchdog/recovery action, Gateway environment change, contract change, feature policy/weight change, PR merge, GitHub Actions run, or order path is authorized by this checkpoint. Do not modify `main`.


## Paired freshness sampling — confirmed Consumer staleness (operator output)

Two sequential read-only sample rounds were taken at approximately 11:28:12 and 11:28:18 KST on 2026-11-23.

| Signal | Sample 1 | Sample 2 |
|---|---:|---:|
| Adapter trade sequence | 10081 | 10185 |
| Adapter orderbook sequence | 10080 | 10190 |
| Adapter trade received time | 11:28:11.838 KST | 11:28:17.547 KST |
| Adapter orderbook received time | 11:28:11.838 KST | 11:28:18.840 KST |
| Consumer snapshot time | 10:16:25.347 KST | 10:16:25.347 KST |
| Consumer trade store sequence | 55920 | 55920 |
| Consumer orderbook store sequence | 55924 | 55924 |
| Consumer trade source time | 10:16:24 KST | 10:16:24 KST |
| Consumer orderbook source time | 10:16:25 KST | 10:16:25 KST |

Calculated Adapter event time minus Consumer snapshot time:
- Sample 1: about 4,306.5 seconds (71m46.5s).
- Sample 2: about 4,312.2 seconds (71m52.2s).

### Updated assessment

- Adapter realtime ingress remains PASS: Adapter trade and orderbook sequences both advanced during the paired sample.
- Consumer has a populated futures context/bundle and prior accepted quality events, but these are stale.
- Consumer refresh / propagation from the currently active Adapter is FAIL for this observation window: snapshot_time and both quality store sequences remained unchanged across two samples, while Adapter sequences advanced.
- Adapter-to-Consumer live propagation is NOT PASS. This does not yet identify the root cause or prove exactly which component is disconnected.
- Existing Consumer `ACCEPT` gates and `CONTIGUOUS` status apply to the old stored events; they do not establish freshness relative to current Adapter ingress.
- The time difference is an observed cross-endpoint gap, not an independently synchronized broker latency measurement.

### Next minimal investigation

Read-only source and runtime inspection only:
1. Trace the already-existing Adapter-to-Consumer event handoff / bridge and the Consumer runtime event-ingest path for futures trade and orderbook events.
2. Identify whether the current Consumer process has that bridge/poller enabled, attached to this Adapter instance, and successfully ingesting new events.
3. Inspect existing diagnostics/status endpoints or logs for source identity, last-ingested event time/sequence, rejected-event counts, and lifecycle state, if already exposed.

Do not alter code/configuration, restart/relogin, activate capture writers, run TR/history/REST requests, enable new pollers, or invoke recovery. No changes to `main`, contracts, feature policy, weights, or execution permissions.


## Read-only source trace (repository `main`)

The following source-level path exists in the repository `main` snapshot inspected during this review:

1. `09_Validation/tools/run_consumer_api.py` creates one `ConsumerRuntime`.
2. It creates `OpenApiFuturesConsumerBridge(runtime, adapter_base_url=args.adapter_base_url)`.
3. Its FastAPI startup hook schedules `asyncio.create_task(bridge.run())`.
4. `OpenApiFuturesConsumerBridge.run()` initializes its cursor from the Adapter event endpoint's `latest_sequence`, then polls `/futures/realtime/events?after_sequence=<cursor>&limit=1000` every 0.20 seconds by default.
5. Each Adapter raw event is normalized by `normalize_adapter_event()` into a final Consumer event and sent to `ConsumerRuntime.ingest_event()`.
6. `ConsumerRuntime.ingest_event()` accepts futures event types `FUTURES_TRADE_PRINT` and `FUTURES_ORDERBOOK_SNAPSHOT`, builds the context and publishes the bundle.

Important source observability limitation:

- `OpenApiFuturesConsumerBridge` has in-memory `cursor`, `running`, `ingested`, `rejected`, and `errors` counters.
- Its run loop catches poll/normalization/ingestion exceptions and increments `errors`, but this inspected implementation does not expose a diagnostics method or log the exception details.
- `app.py` exposes `/v1/diagnostics/market-ingest` only for the optional SQLite market-capture poller. That is a different ingestion path and does not report the OpenAPI futures bridge.
- `start_gateway.ps1` reads `consumer.runner_relative_path` from Ops config. The inspected `main` Ops config points to `09_Validation/tools/run_consumer_api.py`. Its optional SQLite market-capture poller is configured disabled; this does not disable the separate OpenAPI futures bridge in the inspected runner.

This source review establishes what the repository `main` runner is designed to do, not that the currently running Consumer process was launched from this exact source or that its bridge task is healthy. The local worktree, actual process command line, runner file, and current log files must be checked before assigning a root cause.

## Next minimal local inspection

Read-only only: verify the live Consumer process command line, the runner path resolved from the active worktree's Ops config, and the local runner's bridge wiring. Inspect recent Consumer stdout/stderr lines for startup or bridge errors. Do not stop/restart the process or edit any file.


## Live process provenance and Adapter restart / sequence-reset hypothesis

Operator read-only process inspection on 2026-11-23 reported:

- Consumer PID 19684, created 09:30:32 KST, runs Python 3.12 with script path under the original repository: `D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\tools\\run_consumer_api.py`.
- Active Adapter PID 13360, created 11:16:09 KST, runs the executable from the isolated worktree `D:\\chatgpr\\AI-Kiwoom-Gateway-Runtime-Provider-20261122` with `--bind 127.0.0.1 --port 18765 --login`.
- Consumer parent PID 24940 was no longer present in the CIM process snapshot.
- Original repository's current Consumer log `consumer_20261123_093032_stderr.log` shows Uvicorn startup complete and listening on 127.0.0.1:18766; the searched tail has no visible ERROR/Traceback/bridge lines. This does not prove the futures bridge task remains alive because bridge polling errors are not logged in the inspected code.
- The attempted PowerShell source-hash comparison did not execute: Windows PowerShell parser rejected piping directly after the `foreach` statement. No hashes were obtained.

Source correlation:
- `normalize_adapter_event()` assigns Consumer event `lineage.store_sequence` from the raw Adapter event's `AdapterSequence`.
- Previously observed Consumer quality rows had store sequences 55920 and 55924.
- The current Adapter process (started later, 11:16:09 KST) returned sequences around 10080–10190 at 11:28 KST.
- `OpenApiFuturesConsumerBridge.initialize_cursor()` captures the Adapter `latest_sequence` at startup. The inspected bridge does not visibly handle a later Adapter sequence rollback / process restart by resetting its cursor.
- This makes an Adapter restart with a reset in-memory event sequence, leaving the still-running Consumer bridge cursor above the new Adapter's latest sequence, a strong candidate explanation for the stale Consumer data.

This is a root-cause hypothesis, not yet proven. Next verify the Adapter event endpoint behavior for `after_sequence=55924` versus a cursor near the current Adapter tail, then inspect runtime bridge cursor/reconnect behavior without changing or restarting anything.


## Adapter cursor comparison — restart / sequence-reset mechanism confirmed

Operator read-only query against Adapter realtime event endpoint:

### Request A — old Consumer sequence cursor

Request:
`GET /futures/realtime/events?after_sequence=55924&limit=5`

Response:
- `after_sequence=55924`
- `oldest_sequence=13617`
- `latest_sequence=19044`
- `event_count=0`
- `overflow_detected=false`

### Request B — cursor within the current Adapter sequence range

Request:
`GET /futures/realtime/events?after_sequence=10190&limit=5`

Response:
- `after_sequence=10190`
- `oldest_sequence=13622`
- `latest_sequence=19048`
- `event_count=5`
- `overflow_detected=true`
- Returned records began at sequence 13622 and included current `FUTURES_TRADE_RAW` / `FUTURES_ORDERBOOK_RAW` events for `A016C000`.

### Root cause conclusion

The sequence comparison confirms the cursor mismatch mechanism:

- The running Consumer's last accepted event lineage was around sequence 55924.
- The current Adapter process has restarted its in-memory sequence and is currently around sequence 19048.
- The bridge source initializes its cursor from the Adapter's `latest_sequence` once at bridge startup.
- The inspected bridge has no explicit detection/recovery for Adapter process restart or sequence rollback.
- With Consumer cursor 55924 and Adapter latest 19044, the Adapter endpoint correctly returns zero events and `overflow_detected=false`; the bridge's polling loop therefore has no indication to lower/reset its cursor.
- A cursor within the active range returns retained events, but because it is older than `oldest_sequence`, the endpoint flags `overflow_detected=true`. This is distinct from the ahead-of-tail cursor case.

**Assessment: CONFIRMED ROOT CAUSE for the observed stale Consumer window — Consumer's still-running Futures Bridge retained an old Adapter sequence cursor after the Adapter process restarted and reset its event sequence.** This explains why Adapter event sequences advanced while Consumer snapshot time and store sequences remained frozen.

The earlier Consumer quality `ACCEPT` / `CONTIGUOUS` values describe the last accepted event pair, not the currently active Adapter feed. They must not be interpreted as current freshness.

## Minimal recovery boundary (not executed)

The narrowest runtime recovery candidate is to restart the Consumer process only while leaving the currently logged-in Adapter process untouched. On startup, the bridge should initialize its cursor from the current Adapter latest sequence and then consume subsequent events.

This would:
- reset the Consumer's in-memory context, quality and bundle state;
- not restart the Adapter or initiate another Kiwoom login;
- leave execution/orders disabled;
- cause Consumer snapshots to rebuild only after fresh trade and orderbook events arrive.

This recovery has **not** been executed or authorized by this checkpoint. Before execution, use the existing operational controls only after confirming they target the observed live Consumer PID and the active Adapter endpoint. No code/configuration change is justified for this immediate incident until the Consumer-only recovery is validated. If Adapter process restarts are expected during a Consumer lifetime, a separate later engineering task should add explicit sequence-reset/reconnect handling and tests; do not implement it as part of this minimal runtime recovery.

No changes to `main`, frozen contracts, feature policy/weights, Gateway environment, or execution permissions.


## Managed PID record inspection — adapter record does not match active process

Operator read-only inspection of the original repository's `runtime_data/ops/pids`:

- Adapter managed record: PID 396, marker `AI.Kiwoom.OpenApi.WindowsAdapter.exe`, recorded start `2026-11-23T00:30:31.4886620+00:00` (09:30:31 KST).
- Consumer managed record: PID 19684, marker `run_consumer_api.py`, recorded start `2026-11-23T00:30:32.8022232+00:00` (09:30:32 KST).
- Previously observed actual Consumer: PID 19684, created 09:30:32 KST, matching its managed record.
- Previously observed actual Adapter: PID 13360, created 11:16:09 KST, executable located in the isolated Runtime Provider worktree, not the original repository.

Operational implication:
- Consumer process identity record appears consistent.
- Adapter managed record is stale or otherwise mismatched relative to the active Adapter PID 13360.
- Existing `restart_consumer.ps1` first invokes `status_gateway.ps1`, which uses managed PID records and requires Adapter process state RUNNING, connected, PRODUCTION, realtime registered, and execution disabled. It may refuse to proceed because of the Adapter record mismatch.
- Do not invoke `restart_consumer.ps1` until PID 396 is checked for existence and process identity, and the behavior of the status guard against the active Adapter is understood.
- Do not edit/delete PID records manually or restart the Adapter as a workaround.

Next step: read-only inspect PID 396 (if it exists) and compare its process identity with the currently active Adapter PID 13360. Consumer-only recovery remains pending.


## PID 396 verification — stale managed Adapter record confirmed

Operator queried CIM for all three relevant PIDs:

- PID 396: no process returned; the managed Adapter PID record points to a process that no longer exists.
- PID 13360: active `AI.Kiwoom.OpenApi.WindowsAdapter.exe`, created 11:16:09 KST, executable under the isolated Runtime Provider worktree, command line includes `--bind 127.0.0.1 --port 18765 --login`.
- PID 19684: active Python 3.12 Consumer process, created 09:30:32 KST, command line points to the original repository's `09_Validation/tools/run_consumer_api.py`.

Operational decision:
- Original repository's `runtime_data/ops/pids/adapter.json` is stale (PID 396).
- `consumer.json` still correctly identifies PID 19684.
- The existing original-repository `restart_consumer.ps1` is guarded by `status_gateway.ps1`, which evaluates the adapter using the stale managed PID record. It will not see PID 13360 as its managed Adapter and therefore should not be invoked as-is.
- Do not rewrite the Adapter PID record to 13360 or remove the stale record as a shortcut: the active Adapter belongs to a different isolated worktree and its ownership/session boundary should remain untouched.
- Consumer-only recovery remains possible in principle, but first validate local source hashes and live endpoint safety state. A separately controlled Consumer-only stop/start may be required if all preconditions pass; it must not touch PID 13360 or trigger Adapter login.


## Source hash comparison outcome and worktree source review

Operator attempted SHA256 comparison across four files in the original repository and Runtime Provider worktree. All four file pairs produced distinct displayed SHA256 prefixes:

- `09_Validation/tools/run_consumer_api.py`: different.
- `04_Core/src/ai_kiwoom_gateway/consumer/openapi_futures_bridge.py`: different.
- `04_Core/src/ai_kiwoom_gateway/consumer/runtime.py`: different.
- `04_Core/src/ai_kiwoom_gateway/consumer/app.py`: different.

Full hash values were truncated by PowerShell table formatting, therefore only mismatch (not exact hash values) is recorded.

The corresponding Runtime Provider worktree source versions were fetched from GitHub branch `docs/runtime-provider-realtime-validation-20261123` for comparison. The runner and futures bridge code shown in that branch match the implementation previously inspected on `main` at source-text level for the key startup and cursor logic:
- runner constructs `OpenApiFuturesConsumerBridge` and schedules `bridge.run()` in startup;
- bridge initializes cursor from Adapter `latest_sequence` and polls from that cursor;
- no visible adapter process restart / cursor rollback recovery exists in the inspected bridge implementation.

But the live process command line points to the original repository, not the Runtime Provider worktree. Therefore the exact live Python module source depends on the original repository's code and its `PYTHONPATH`; it is not proven by worktree files or by repository `main` alone.

Next local read-only task: compare the relevant function bodies in the actual original repository and worktree, and inspect the live consumer's Python module import paths using the original repo's source and process context. Do not assume the worktree changes are active. No changes or restart authorized yet.


## Local source comparison — original live repository vs Runtime Provider worktree

Operator-provided read-only PowerShell output compared the exact local files at:

- Original/live repository: `D:\\chatgpr\\AI-Kiwoom-Gateway`
- Runtime Provider worktree: `D:\\chatgpr\\AI-Kiwoom-Gateway-Runtime-Provider-20261122`

### Runner wiring

Original repository `09_Validation/tools/run_consumer_api.py`:

- Imports `OpenApiFuturesConsumerBridge` and `OpenApiStockConsumerBridge`.
- Constructs both bridges.
- FastAPI startup schedules `asyncio.create_task(bridge.run())` and the stock bridge task.

Runtime Provider worktree runner has additional market-capture ingestor/poller imports and startup wiring, while it still schedules the Futures and Stock bridges.

This confirms that the live Consumer command-line runner path points to the original repository's runner, not the Runtime Provider worktree runner. It does not yet prove which on-disk `ai_kiwoom_gateway` package path the live Python process imported.

### Futures bridge source difference

The original repository's local `openapi_futures_bridge.py` and the Runtime Provider worktree's file are not identical in the cursor initialization URL:

- Original/live repository: `/futures/realtime/events?after=0&limit=1`
- Runtime Provider worktree: `/futures/realtime/events?after_sequence=0&limit=1`

Both displayed implementations then poll with `after_sequence=<cursor>`, set the cursor to `max(self.cursor, sequence)` for returned events, and do not show an explicit cursor reset when the Adapter process restarts and its in-memory sequence rolls back.

The displayed `run()` structure initializes the cursor before entering the recurring poll loop. Poll/ingest exceptions inside that loop increment an internal error counter; there is no visible exception-detail logging in the displayed excerpt. If the initial cursor request itself fails, the shown structure does not retry that initialization from inside the recurring poll loop.

### Assessment / unresolved checks

- Confirmed: original and worktree runner/bridge source differs.
- Confirmed: the original runner wires the Futures bridge at Consumer startup.
- Confirmed: original bridge's initial cursor query uses `after=0`, whereas its recurring poll uses `after_sequence`.
- Still unverified: whether the live Adapter endpoint accepts the `after` alias and returns the expected `latest_sequence` for that initial request.
- Still unverified: the exact module file path imported by the live Python PID 19684. The process command line proves the runner script path only; Python package resolution may depend on that runner's `sys.path`, environment and working directory.
- The sequence-reset/cursor mismatch remains consistent with the frozen Consumer observations, but do not assume all live source details are proven until the imported module path and initial query behavior are checked.

### Next minimal read-only checks

1. Inspect the original runner's top section to identify any `sys.path` manipulation and the package import setup.
2. Inspect the Adapter route/query parsing for `/futures/realtime/events` to determine whether `after` is an accepted alias or whether only `after_sequence` is supported.
3. Inspect the exact original bridge `run()` body and startup request behavior; do not execute a restart or change any source/configuration.

No Consumer restart, Adapter restart/relogin, PID-file edit, Gateway environment change, source/configuration edit, main change, PR merge, GitHub Actions run, TR/history/REST request, capture writer, scheduler/recovery action, or order path was performed or authorized by this source comparison.


## Adapter query parameter handling — `after=0` is not a failure cause

Operator-provided read-only source inspection of Runtime Provider worktree file
`05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs` shows:

- `QueryRealtimeEvents()` initializes local `after = 0` and `limit = 500`.
- It reads only `request.QueryString["after_sequence"]`; it does not read the `after` query key.
- If `after_sequence` is absent, the local default `after = 0` remains in effect.
- It parses `limit` and calls `_realtime.QueryAfter(after, limit)`.

The original Consumer bridge's initial request is `/futures/realtime/events?after=0&limit=1`. Although the Adapter ignores the unrecognized `after` key, its default `after=0` is preserved and `limit=1` is honored. Therefore, based on the inspected handler, this request can still return the first retained event and the response's `latest_sequence`; the parameter-name mismatch alone is not a sufficient explanation for the Consumer freeze.

The original Consumer bridge subsequently polls using `after_sequence=<cursor>`, matching the Adapter handler's supported query parameter.

### Updated assessment

- The initial-query spelling mismatch (`after` vs `after_sequence`) is confirmed.
- It is not established as a failure: Adapter defaults `after` to zero when `after_sequence` is absent.
- The stale-cursor-after-Adapter-sequence-reset mechanism remains consistent with the paired freshness and cursor endpoint evidence.
- Exact imported Python module path for live Consumer PID 19684 remains unverified. The runner source has no visible `sys.path` manipulation in its first 80 lines; the actual package resolution may depend on the process environment / working directory / installed package.

No endpoint was invoked by this source inspection and no process, source, configuration, PID record, or Gateway environment was changed.


## Python package resolution probe — editable install points to PR77 validation worktree

Operator-provided read-only PowerShell output from a new Python 3.12 process showed:

- Current shell working directory: `D:\\chatgpr\\AI-Kiwoom-Gateway-Runtime-Provider-20261122`.
- Current shell `PYTHONPATH`: not set.
- `importlib.util.find_spec('ai_kiwoom_gateway').origin` resolved to:
  `D:\\chatgpr\\AI-Kiwoom-Gateway-pr77-validation\\04_Core\\src\\ai_kiwoom_gateway\\__init__.py`.
- Python 3.12 site-packages contains `__editable__.ai_kiwoom_gateway-0.1.0.pth`, whose content points to:
  `D:\\chatgpr\\AI-Kiwoom-Gateway-pr77-validation\\04_Core\\src`.

This proves the new Python probe in the current PowerShell context resolves the package from the PR77 validation worktree via an editable-install `.pth` file. It does not, by itself, prove the already-running Consumer PID 19684 imported from that path: its environment and import resolution were established at process startup and may differ from the current shell.

Launch-script distinction seen in the operator's search output:

- Original repository `10_Ops/scripts/start_gateway.ps1` explicitly prepends the original repo's `04_Core\\src` to `PYTHONPATH` before launching Consumer, uses `-WorkingDirectory $repo`, and restores the parent shell's prior `PYTHONPATH` after process creation.
- Original repository `10_Ops/scripts/restart_consumer.ps1` launches with `-WorkingDirectory $repo`, but the displayed matching launch lines show no corresponding `PYTHONPATH` setup. This needs a complete targeted source inspection before drawing a definitive conclusion about all script behavior.

### Updated assessment

- Confirmed: current standalone Python probe resolves the package from PR77 validation worktree due to editable-install `.pth`.
- Confirmed: `start_gateway.ps1` and `restart_consumer.ps1` have different visible PYTHONPATH launch behavior.
- Not verified: exact `ai_kiwoom_gateway` module path imported by the live Consumer PID 19684.
- Not verified: which exact launch path created PID 19684 and whether its inherited `PYTHONPATH` pointed to original repo source.
- Do not infer the live Consumer module path from the standalone probe.

### Next minimal read-only checks

1. Inspect complete relevant sections of `start_gateway.ps1` and `restart_consumer.ps1`, including config/runner resolution and environment setup.
2. Inspect Ops logs and Consumer stdout/stderr timestamps around PID 19684 creation to identify which launcher started it.
3. Record the current Consumer PID / process creation time again only as identity confirmation; do not stop it.

No process was restarted, no environment variable was changed, no editable install or `.pth` file was modified, and no source/config/PID file was changed. No main/PR/Actions/order path was touched.


## Launch script comparison and Consumer package-source inference

Operator-provided read-only PowerShell source output for original repository launch scripts:

### `start_gateway.ps1`

- Resolves runner from Ops config.
- Builds `$coreSrc = Join-Path $repo "04_Core\\src"`.
- Prepends that path to `$env:PYTHONPATH` before `Start-Process`.
- Launches Consumer with `-WorkingDirectory $repo`.
- Restores the parent PowerShell's prior `PYTHONPATH` in a `finally` block after `Start-Process` returns.
- The child process inherits the environment at its launch, so later restoration in the parent does not undo the child's startup environment.

### `restart_consumer.ps1`

- Launches the configured original runner with `-WorkingDirectory $repo`.
- The displayed complete launch section (lines 44–58) does not prepend original repo `04_Core\\src` to `PYTHONPATH`.
- It then saves the new Consumer PID record.
- It first invokes `status_gateway.ps1`, whose Adapter readiness gate depends on managed Adapter process state.

### Live PID evidence

The latest operator snapshot again identifies Consumer PID 19684:
- Created 2026-11-23 09:30:32 KST.
- Command line points to original repository runner `D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\tools\\run_consumer_api.py`.
- Consumer managed PID record was previously observed with the matching PID and start time.
- Original Adapter managed PID record was previously observed with PID 396, start time 09:30:31 KST; PID 396 no longer exists. The active Adapter is PID 13360 from the Runtime Provider worktree, started 11:16:09 KST.

### Evidence-based inference

The Consumer process start time and the original repository `start_gateway.ps1` launch behavior are consistent with PID 19684 having been launched by `start_gateway.ps1` at about 09:30:32 and inheriting original repository `04_Core\\src` as the leading `PYTHONPATH` entry. If so, the original source package was selected at process startup despite the current Python environment's editable-install pointer to PR77 validation.

This remains a strong inference rather than direct proof of PID 19684's historical imported module path: the current process environment cannot be read from the CIM fields shown, and the actual launcher log record has not yet been examined in this output.

### Operational decision

Do NOT run original repository `restart_consumer.ps1` as-is. Its launch section does not set `PYTHONPATH`; in the current environment, a new Python process may resolve `ai_kiwoom_gateway` through the editable install pointing at `AI-Kiwoom-Gateway-pr77-validation\\04_Core\\src`, not the original repository. Separately, its readiness guard still relies on the stale managed Adapter PID record 396 and may reject the active worktree Adapter PID 13360.

Do not manually alter `.pth`, `PYTHONPATH`, PID records, or live processes. No restart has been performed.

### Next minimal read-only verification

Inspect original repository operational logs around 09:30:31–09:30:33 KST for the `START requested`, Adapter-started, and Consumer-started entries and verify the runner path / PID. Then, if necessary, perform a narrowly scoped read-only check of the startup environment recorded in any existing launch logs. Do not restart either process or change configuration.


## Ops log location identified — launcher evidence pending

Operator-provided read-only PowerShell output confirmed the original repository's Ops log directory:
`D:\\chatgpr\\AI-Kiwoom-Gateway\\runtime_data\\ops\\logs`.

Relevant files present:
- `ops_20261123.log` (1,959 bytes)
- `consumer_20261123_093032_stdout.log` (863 bytes)
- `consumer_20261123_093032_stderr.log` (868 bytes)

The Ops common source constructs the logs directory from `Config.runtime.ops_root` + `logs`, and `Write-OpsLog` writes timestamped entries to `ops_YYYYMMDD.log`.

File existence, size, and last-write metadata were observed; log contents have not yet been read. Therefore the exact launcher of Consumer PID 19684 and the process startup environment remain unverified.

Next read-only step: inspect `ops_20261123.log` and the stdout/stderr files for the 09:30:31–09:30:33 entries. No restart, relogin, environment/configuration change, PID-file change, or source edit.


## 09:30 startup log correlation — Consumer PID 19684 launch provenance

Operator-provided read-only log output from original repository `runtime_data/ops/logs`:

From `ops_20261123.log`:
- `2026-11-23T09:30:30.290+09:00 START requested; read_only=true execution_enabled=false`
- `09:30:30.303+09:00 core runtime metrics dir=...\\runtime_data\\ops\\runtime_metrics`
- `09:30:30.695+09:00 adapter launch flags login=True research_history_probe=True`
- `09:30:31.698+09:00 adapter started pid=396 login_request=True research_history_probe=True`
- `09:30:32.805+09:00 consumer started pid=19684`
- `09:30:32.809+09:00 REST mode=ON_DEMAND_READ_ONLY credential_env_present=False`
- `09:30:34.548+09:00 STATUS overall=WAITING_FOR_OPENAPI_LOGIN adapter=RUNNING consumer=RUNNING execution_safe=True`

The Consumer stdout file `consumer_20261123_093032_stdout.log` contains successful HTTP 200 responses for health, capabilities, futures context, quality, and bundle queries.

The Consumer stderr file `consumer_20261123_093032_stderr.log` contains:
- FastAPI `on_event` deprecation warnings for startup/shutdown decorators.
- Uvicorn process 19684 started.
- Application startup complete.
- Uvicorn listening on `127.0.0.1:18766`.
- No visible ERROR or Traceback in the full displayed file.

### Provenance assessment

The Ops log's START / Adapter PID 396 / Consumer PID 19684 sequence matches the observed Consumer PID and exact creation time (09:30:32 KST). The original `start_gateway.ps1` source prepends original repository `04_Core\\src` to `PYTHONPATH` before starting Consumer, then restores the parent shell environment. The PID/time correlation strongly supports that PID 19684 inherited the original repository source path at startup, rather than using the currently observed PR77 editable-install path from a later standalone PowerShell probe.

This is strong launch-provenance evidence, but not a direct historical dump of PID 19684's `sys.path` / `sys.modules`.

The lack of a bridge-specific error in stderr does not establish that the bridge task remained healthy: the inspected original futures bridge increments an internal error count while suppressing polling-loop exception details, and an exception during initial cursor initialization can terminate that task without being represented by the HTTP server's successful health responses.

### Updated status

- Consumer launch event / PID correlation: PASS (strongly supported by Ops log + CIM timestamp).
- Original runner source path: PASS (command line).
- Original package source selected at launch: strongly inferred from the matching `start_gateway.ps1` launch and its PYTHONPATH setup; historical import path not directly captured.
- Consumer HTTP startup: PASS.
- Visible startup exception in Consumer stderr: NOT OBSERVED.
- Futures bridge task health: NOT VERIFIED.
- Consumer current data freshness: FAIL from paired sample evidence above.
- Adapter current process: remains PID 13360 from Runtime Provider worktree; do not overwrite PID records or restart/relogin it.

No runtime process, source, configuration, environment variable, or PID file was modified. No Consumer restart has been performed.


## Adapter initial cursor request validation — both query forms return equivalent response

Operator-provided read-only live queries against Adapter localhost port 18765:

Request A: `GET /futures/realtime/events?after=0&limit=1`
- latest_sequence: 88281
- event_count: 1
- first returned event AdapterSequence: 82694

Request B: `GET /futures/realtime/events?after_sequence=0&limit=1`
- latest_sequence: 88281
- event_count: 1
- first returned event AdapterSequence: 82694

Both request forms returned the same latest sequence, event count, and first event sequence. This live endpoint result confirms that the original Consumer's initial query spelling `after=0` works against the currently active Adapter: the handler defaults its internal `after` cursor to zero when `after_sequence` is absent, and honors `limit=1`.

The bridge initialization reads response `latest_sequence`, so its initial cursor would be 88281 from either request. The fact that the one returned record has sequence 82694 reflects the oldest retained event returned for `after=0` with `limit=1`; it does not change the response's `latest_sequence` used to initialize the cursor.

### Updated recovery gate

- Adapter event endpoint reachable: PASS.
- Legacy initial request `after=0`: PASS.
- Explicit initial request `after_sequence=0`: PASS.
- Initial cursor source `latest_sequence`: verified as 88281 in both responses.
- Query parameter spelling mismatch as root cause: ruled out for the current Adapter endpoint behavior.
- Consumer remains stale based on paired freshness samples.
- Consumer-only restart is the narrow recovery candidate; not yet executed.
- Preserve active Adapter PID 13360 and its logged-in session. Do not use the original `restart_consumer.ps1` as-is because it omits the explicit original-source `PYTHONPATH` launch setup and its Adapter readiness guard depends on the stale managed Adapter PID 396.

No restart, relogin, PID-file update, environment or source/configuration modification, or trading action occurred during this query validation.


## Consumer-only recovery preflight — process control helpers and port listeners

Operator-provided read-only inspection of original `10_Ops/scripts/Ops.Common.ps1` confirmed:

- `Save-ManagedProcess` writes a process record (role, PID, marker, UTC start timestamp) to the selected role PID file.
- `Get-ManagedProcessState` reads the PID record, checks process existence, then verifies the command-line or image path contains the recorded marker.
- `Get-PythonExecutable` resolves `python` from the current PowerShell command lookup.
- `Resolve-RepoRelativePath` resolves configured runner paths beneath the supplied repository root.

Current CIM process identities at the time of the operator sample:
- Consumer PID 19684, Python 3.12, command line references the original repository runner, created 09:30:32 KST.
- Adapter PID 13360, executable under Runtime Provider worktree, command line `--bind 127.0.0.1 --port 18765 --login`, created 11:16:09 KST.

Listening port sample:
- 127.0.0.1:18766 owned by PID 19684.
- 127.0.0.1:18765 reported as owned by PID 4 (System) by `Get-NetTCPConnection`, despite the Adapter executable PID 13360 being active and previously verified through its HTTP endpoints. Do not interpret PID 4 output alone as proof the Adapter process is absent; .NET HttpListener may use HTTP.sys kernel-mode listener ownership. Adapter process identity and health must be checked separately.

### Recovery preflight result

- Consumer PID 19684 and port 18766 ownership match: PASS.
- Adapter process PID 13360 and executable identity match expected worktree: PASS.
- Adapter port listener attribution through `Get-NetTCPConnection`: NOT DIRECTLY ATTRIBUTED to PID 13360; prior HTTP endpoint health and process checks remain separate evidence.
- `Save-ManagedProcess` can register a newly launched Consumer under the original Consumer PID record; this is a runtime metadata write and must occur only after successful start and identity verification.
- Do not run `restart_consumer.ps1` as-is; its Adapter managed-state guard depends on stale PID 396 and its launch block omits the original `PYTHONPATH` prepend.
- Any controlled recovery must stop only verified Consumer PID 19684, preserve Adapter PID 13360 and its login session, launch the original repo runner with explicit original repo `04_Core\\src` first in `PYTHONPATH`, and verify fresh Consumer snapshot/store sequences advance after new Adapter events.
- Do not update `adapter.json` to PID 13360 or otherwise alter the Adapter PID record as part of this recovery.

No processes were stopped or started, and no PID record, environment variable, source, or configuration was modified during this preflight.


## Consumer-only runtime recovery — executed successfully (operator output)

On 2026-11-23 at approximately 13:00 KST, the operator ran the controlled Consumer-only recovery block.

### Pre-stop gates

- Original Python executable, original runner and original `04_Core\\src` paths existed.
- Adapter PID 13360 executable identity matched the Runtime Provider worktree.
- Adapter `/status`: READY, Connected=true, ServerType=PRODUCTION, RealtimeRegistered=true, ExecutionEnabled=false.
- Consumer PID 19684 command line matched the original repository runner.
- Consumer listener 127.0.0.1:18766 belonged to PID 19684.
- Python import probe with explicitly prepended original source resolved:
  `D:\\chatgpr\\AI-Kiwoom-Gateway\\04_Core\\src\\ai_kiwoom_gateway\\__init__.py`.

### Recovery actions and results

- Stopped only old Consumer PID 19684.
- Confirmed old PID exited and port 18766 was released.
- Started original Consumer runner with Python 3.12 and explicit original repo source path first in `PYTHONPATH`.
- New Consumer PID: 12168.
- Consumer health: READY.
- Consumer `read_only=true`.
- Consumer `execution_enabled=false`.
- New Consumer command line matched expected original runner.
- Updated only original repository Consumer PID record to PID 12168 via `Save-ManagedProcess`.
- Rechecked Adapter PID 13360 and executable path; Adapter remained present.
- Adapter Connected=true; Adapter ExecutionEnabled=false.
- Parent PowerShell `PYTHONPATH` restored after launch.

New log files:
- `runtime_data/ops/logs/consumer_recovery_20261123_130016_stdout.log`
- `runtime_data/ops/logs/consumer_recovery_20261123_130016_stderr.log`

Final operator result: `CONSUMER_RESTARTED_HEALTHY`.

### Scope / safety

Only Consumer PID 19684 was stopped; Consumer PID 12168 started and was registered. Adapter PID 13360 and its logged-in session were preserved. No Adapter restart/relogin, REST request, TR/history request, capture writer, order path, execution permission, source/config edit, `.pth` edit, main change, PR merge, or GitHub Actions operation occurred during the recovery.

### Remaining validation (not yet passed)

Consumer process health is not the same as live data freshness. Next read-only check must query:
- `GET /v1/futures/A016C000/context`
- `GET /v1/quality/futures/A016C000`
- `GET /v1/bundle/futures/A016C000`
and compare snapshot time / store_sequence / source_time against a contemporaneous Adapter `/futures/realtime/latest` observation. Require values to advance on a second sample. Do not claim end-to-end recovery until this passes.


## Post-recovery live ingestion validation — first sample PASS

Operator-provided read-only API responses after Consumer-only recovery (Consumer PID 12168, Adapter PID 13360):

### Adapter latest — symbol A016C000
- Trade event `FUTURES_TRADE_RAW`: AdapterSequence 96069; ReceivedAt `2026-11-23T04:05:03.0719808+00:00`.
- Orderbook event `FUTURES_ORDERBOOK_RAW`: AdapterSequence 96074; ReceivedAt `2026-11-23T04:05:04.0674492+00:00`.
- Both SourceVerification `VERIFIED_DIRECT_FID_REGISTRY`; execution disabled.

### Consumer context
- snapshot_time `2026-11-23T04:05:04.067449+00:00` (13:05:04.067 KST).
- Quote last 726.45, best_bid 726.25, best_ask 726.40.
- Context data_quality: trade VERIFIED, orderbook VERIFIED, continuity CONTIGUOUS, feature_usage_class RESEARCH.
- Participant flow remains null / HOLD; this does not block the observed trade/orderbook ingestion.

### Consumer quality response
- `FUTURES_TRADE_PRINT`: VERIFIED / ACCEPT; source_time 13:05:03 KST; received_at `2026-11-23T04:05:03.071980+00:00`; store_sequence 96069; continuity CONTIGUOUS.
- `FUTURES_ORDERBOOK_SNAPSHOT`: VERIFIED / ACCEPT; source_time 13:05:04 KST; received_at `2026-11-23T04:05:04.067449+00:00`; store_sequence 96074; continuity CONTIGUOUS.

The Consumer quality response exposes `store_sequence` directly on each event; there is no nested `lineage.store_sequence` property in this response shape. The prior freshness script failed only because it referenced that nonexistent nested property. It did not indicate an API or ingestion failure.

### Bundle
- readiness state READY; meaning `DATA_READINESS_ONLY_NOT_TRADING_ACTION`.
- latest trade and orderbook gates ACCEPT; continuity CONTIGUOUS.
- constraints read_only=true, execution_enabled=false, broker_native_fields_exposed=false, raw_market_stream_exposed=false, feature_usage_class RESEARCH.

### Assessment
- First post-recovery Adapter-to-Consumer sample: PASS. Adapter sequences match Consumer quality store_sequence values exactly for both trade and orderbook.
- Consumer snapshot_time matches the orderbook received_at to displayed precision.
- This demonstrates that the new Consumer consumed current Adapter events after its restart.
- Sustained propagation: pending second sample; require sequences and snapshot_time to advance again.
- No trading/execution action is enabled or authorized.

Next check: repeat the same four read-only GET requests after a short interval. In PowerShell use `$Q.events[0].store_sequence` and `$Q.events[1].store_sequence` or filter each event and read its top-level `store_sequence`; do not dereference `lineage`.


## Sustained post-recovery realtime propagation — PASS (two paired samples)

Operator-provided read-only freshness samples for symbol `A016C000`, Consumer PID 12168:

| Metric | Sample 1 (13:06:37.583 KST) | Sample 2 (13:06:42.660 KST) |
|---|---:|---:|
| Adapter trade sequence | 97326 | 97403 |
| Consumer trade store sequence | 97326 | 97403 |
| Adapter trade received_at | 13:06:36.2680345 KST | 13:06:42.056161 KST |
| Consumer trade received_at | 13:06:36.268034 KST | 13:06:42.056161 KST |
| Adapter orderbook sequence | 97331 | 97406 |
| Consumer orderbook store sequence | 97331 | 97405 |
| Adapter orderbook received_at | 13:06:37.4562778 KST | 13:06:42.5597807 KST |
| Consumer orderbook received_at | 13:06:37.456277 KST | 13:06:42.256269 KST |
| Consumer snapshot_time | 13:06:37.456277 KST | 13:06:42.256269 KST |
| Trade / orderbook gate | ACCEPT / ACCEPT | ACCEPT / ACCEPT |
| Continuity | CONTIGUOUS | CONTIGUOUS |
| Bundle readiness | READY | READY |
| Execution enabled | false | false |

Advancement checks explicitly returned:
- TradeSequenceAdvanced: true
- OrderbookSequenceAdvanced: true
- SnapshotTimeAdvanced: true
- ExecutionRemainsDisabled: true

### Interpretation and precision

- Consumer trade sequence matches Adapter exactly in both samples.
- In sample 1, Consumer orderbook store sequence matches Adapter exactly.
- In sample 2, Consumer orderbook sequence 97405 is one behind the sampled Adapter latest sequence 97406, while Consumer received_at is 13:06:42.256 KST and Adapter latest orderbook received_at is 13:06:42.559 KST (about 0.303 sec difference). This is consistent with sampling at slightly different moments while the live stream continues; the Consumer orderbook sequence and snapshot both advanced from sample 1.
- Both quality gates remained ACCEPT and continuity CONTIGUOUS.
- Bundle readiness remained READY and execution remained disabled.
- These two samples support sustained live propagation after the Consumer-only restart. They do not prove zero latency or independent broker-value reconciliation.

### Recovery assessment

- Consumer-only restart: PASS.
- Correct original source import: PASS.
- Consumer API health / read-only guard: PASS.
- Adapter process/session preservation: PASS.
- Adapter-to-Consumer live Futures propagation: PASS (two advancing samples).
- Latestness / sequence advancement: PASS (two samples).
- Broker-source independent reconciliation: NOT PERFORMED.
- Participant flow verification: HOLD / null values as previously recorded.
- Trading readiness or trading permission: NOT established; bundle readiness remains data-readiness-only, feature usage RESEARCH, execution disabled.

No additional runtime change was made during these two read-only samples.


## Operator BAT launcher review — 2026-11-23

Operator supplied a read-only inspection of:
`D:\\chatgpr\\AI-Kiwoom-Gateway\\Start_Kiwoom_Gateway_Login_Final_StatusCheck.bat`

The BAT was inspected but **not executed**. No process, login session, configuration, source file, environment variable, or managed PID record was changed by this inspection.

### File metadata observed

- Path exists.
- Length: 6,621 bytes.
- Last write time: 2026-10-16 13:52:12 local time.
- SHA-256: NOT VERIFIED — the supplied console transcript did not include a visible hash value.
- Creation time: output was truncated/wrapped and is NOT VERIFIED.

### BAT control-flow review

1. It checks for the original-repository Adapter executable and `10_Ops\\scripts\\start_gateway.ps1`.
2. It tests the process name `AI.Kiwoom.OpenApi.WindowsAdapter.exe` and calls `http://127.0.0.1:18765/status`.
3. If the endpoint reports `Connected=true`, it goes directly to `SHOW_STATUS`; it does not restart the Adapter.
4. If the Adapter process exists but the endpoint reports disconnected, it prompts for Y/N. N goes to status display.
5. On Y, it selects Adapter processes by executable name only and invokes `Stop-Process` for every match. It does not restrict termination to the intended PID, repository path, or worktree. It then directly starts the Adapter executable under the original repository with:
   `--bind 127.0.0.1 --port 18765 --login --research-history-probe`.
6. If no Adapter process is detected, it invokes the full `start_gateway.ps1` script, not a status-only command.
7. It polls /status for up to 30 seconds, then displays Adapter status and Consumer /health. It explicitly notes that callback count alone is not proof of current market-data freshness and that execution must remain disabled.

### Live runtime sample from the same operator inspection

| Check | Observed result | Assessment |
|---|---|---|
| Adapter process | PID 13360, executable from `AI-Kiwoom-Gateway-Runtime-Provider-20261122`, command line ends `--login` | PASS — process present |
| Adapter /status | READY; Connected=true; OcxCreated=true; ServerType=PRODUCTION | PASS — status endpoint |
| Futures realtime | RealtimeRegistered=true; SetRealRegReturnCode=0; callback count 102812 | PASS — registration/callback evidence at sample time |
| Execution guard | ExecutionEnabled=false | PASS |
| Consumer process | PID 12168, original repository Consumer runner | PASS — process present |
| Consumer /health | READY; read_only=true; execution_enabled=false; feature_usage_class=RESEARCH | PASS |
| Listener 18766 | PID 12168 | PASS — Consumer listener attribution |
| Listener 18765 | PID 4 reported by Get-NetTCPConnection while Adapter process and HTTP endpoint were present | NOT DIRECTLY ATTRIBUTED — do not infer Adapter absence from this PID-4 row alone |
| BAT execution | Not executed | PASS — inspection only |

Adapter /status last realtime timestamp in this sample was `2026-11-23T04:12:52.7561147+00:00` (13:12:52.756 KST). This is a point-in-time callback/status observation, not a paired Consumer freshness measurement.

### Key safety and provenance findings

- **Current connected path:** based on the BAT logic, if it were invoked while the observed `Connected=true` state remained, it would branch to status display and would not restart the Adapter. This is a control-flow inference from the supplied BAT contents; the BAT was not run to test it.
- **Worktree mismatch:** the currently running Adapter executable is from the Runtime Provider worktree, whereas the BAT's `ADAPTER_EXE` points to the original repository. The BAT's health test does not compare the live process executable path with its configured executable path.
- **Recovery branch risk:** choosing Y can terminate all matching Adapter processes, including the currently active Runtime Provider process, and then launch a different binary from the original repository. The stop operation is process termination, not a verified graceful Adapter shutdown.
- **Research probe flag:** the BAT unconditionally passes `--research-history-probe` in its direct restart branch. Its exact runtime effects were not established by this BAT review; treat the flag as out of bounds under the current no-TR/history-probe restriction.
- **Full-start branch:** when no Adapter process is found, the BAT calls `start_gateway.ps1`, which is a startup/orchestration script rather than a read-only status check. The corresponding repository-branch script initializes runtime paths/logging, evaluates managed PID records and Ops configuration, and may start Adapter and Consumer processes. The local script's file hash/content was not compared against that branch copy in this inspection.

### BAT review verdict

- File presence and content inspection: PASS.
- Current Adapter/Consumer read-only status: PASS at the supplied sample time.
- BAT is a status-only utility in every branch: **FAIL** — recovery/start branches perform process control and startup.
- Safe to use its Y recovery branch under the current operating constraints: **NO**.
- Local BAT SHA-256 and exact local dependency parity: NOT VERIFIED.

### Operating instruction

Until a separate controlled review is authorized, do not select Y in this BAT and do not use it as an Adapter recovery tool. Avoid invoking it when the Adapter is disconnected or absent, because those branches can stop/start processes or start the full Gateway stack. The present Adapter session (PID 13360) and Consumer (PID 12168) are to remain untouched. Keep `ExecutionEnabled=false`, `read_only=true`, and `feature_usage_class=RESEARCH`.

No changes to `main`, frozen contracts, feature policy/weights, credentials, Gateway environment, source/configuration, or execution permissions were made. No PR merge or GitHub Actions run occurred.


## REST API connectivity and OAuth authentication review — 2026-11-23

### Source/configuration review (GitHub branch snapshot)

Inspected:
- `10_Ops/config/ops_config_v0.1.json`
- `10_Ops/scripts/status_gateway.ps1`
- `10_Ops/scripts/start_gateway.ps1`
- `09_Validation/tools/capture_market_snapshot_production_readonly.py`

Observed configuration:
- Ops mode is `READ_ONLY`; auto_start is false.
- REST mode is `ON_DEMAND_READ_ONLY`.
- Credential environment-variable names are `KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET`.
- REST shadow is enabled in configuration, with 600-second probe interval and six expected read-only market requests per probe.
- Credential input policy is `SECURE_INTERACTIVE_PROCESS_ONLY`; `persist_credentials=false`.
- This describes configuration only; it does not prove a probe was executed.

Status script behavior:
- `status_gateway.ps1` checks whether both configured environment variables are nonblank.
- It reports only `credential_env_present` / PRESENT or NOT PRESENT and explicitly does not expose credential values.
- It does not request an OAuth token, validate a token, or issue a REST market-data request.
- Therefore a status result with `credential_env_present=true` would prove presence only, not credential validity or successful authentication.

REST source path:
- The production base URL in the inspected capture script is `https://api.kiwoom.com`.
- The token endpoint is `/oauth2/token`.
- The script constructs `EnvironmentSecretProvider`, `KiwoomTokenIssuer`, and `TokenManager`, then a `BaseRestCollector`.
- The validation resolver allows only `ka90005`, `ka20001`, and `ka10051`, and requires `execution_enabled=false`, read-only endpoint metadata, and `SPEC_VERIFIED`.
- The script explicitly requires `--ack-read-only-production`; it starts a storage writer and collects market snapshots. This review did not execute it.

### Credential/runtime evidence currently available

- Earlier local operator inspection (2026-11-22 context) reported the REST credential environment variables were not present.
- The previous Windows Credential Manager inspection reported stored entries named for `AI-Kiwoom-Gateway/KIWOOM_APP_KEY` and `AI-Kiwoom-Gateway/KIWOOM_APP_SECRET`, but the REST runtime still reported `credential_env_present=false`.
- Those Credential Manager entries do not establish that the application environment provider can read them. Do not infer environment-variable injection from Credential Manager presence.
- Current PC re-check was not possible during this review because the connected Desktop Commander device was offline. The old `false` result is therefore historical evidence, not a fresh 2026-11-23 runtime measurement.
- No OAuth token issuance success, token refresh success, REST HTTP success, or market response evidence was present in the reviewed checkpoint.

### Assessment

| Gate | Assessment | Basis / limitation |
|---|---|---|
| OpenAPI+ Adapter login/session | PASS (previously observed) | Adapter /status Connected=true; distinct from REST OAuth |
| REST mode configuration | PASS (configured) | ON_DEMAND_READ_ONLY |
| Credential variable names/wiring | PASS (source/config) | Config and capture script agree on env names |
| Credential environment presence | FAIL (last historical local check) / CURRENT NOT RECHECKED | Previous credential_env_present=false; PC offline now |
| OAuth token issuance | NOT VERIFIED | No successful token response evidence |
| OAuth refresh handling | IMPLEMENTED, NOT VERIFIED | TokenManager is wired in source; no refresh test evidence |
| Production REST market-data request | NOT VERIFIED | No successful response evidence |
| REST data correctness/source reconciliation | NOT VERIFIED | No independent comparison |
| Execution disabled / read-only intent | PASS (configured/source) | Ops mode READ_ONLY; collectors pass execution_enabled=false |

### Operating boundary / next minimal check

- Do not print, copy, log, or commit credentials or access tokens.
- Do not inspect Credential Manager secret values.
- Do not add keys to machine/user environment or change Windows Credential Manager.
- Do not issue OAuth or REST requests until the user explicitly authorizes a separately scoped, read-only authentication probe.
- The next local check should report only Boolean presence for the two configured environment variables and the configured REST mode; no values.
- If both variables are present and an explicit authentication-only probe is later authorized, it must keep any token in process memory, redact Authorization/token fields from all output, avoid market-data collection/storage, and report only token endpoint HTTP/result classification and expiry metadata.
- Keep REST market collection, shadow scheduler/probes, TR/history probes, capture writers, and orders out of scope until individually authorized.

No local runtime setting, credential, source/configuration, contract, main branch, PR, or Actions workflow was changed or executed by this review.


## REST credential environment recheck — operator output (2026-11-23)

The operator re-ran a value-redacted environment-presence check in PowerShell from:
`D:\\chatgpr\\AI-Kiwoom-Gateway-Runtime-Provider-20261122`

Observed result:

| Variable | User scope | Machine scope | Process scope |
|---|---:|---:|---:|
| `KIWOOM_APP_KEY` | false | false | false |
| `KIWOOM_APP_SECRET` | false | false | false |

Ops configuration output reconfirmed:
- `mode=READ_ONLY`
- `rest.mode=ON_DEMAND_READ_ONLY`
- `rest.app_key_env=KIWOOM_APP_KEY`
- `rest.app_secret_env=KIWOOM_APP_SECRET`

### Updated REST readiness assessment

- Credential environment presence: **FAIL / NOT PRESENT in all three inspected scopes**.
- OAuth token issuance: **BLOCKED / NOT ATTEMPTED**; no usable values were present through the configured environment-variable path.
- OAuth refresh: **NOT VERIFIED**.
- REST market-data request: **NOT ATTEMPTED**.
- OpenAPI+ Adapter login remains a separate path and does not establish REST OAuth authentication.
- This check did not inspect or expose credential values, read Credential Manager secret contents, write environment variables, or change Gateway settings.

### Next permissible boundary

No credential injection or authentication request is authorized by this observation. Do not set User/Machine/Process variables, change Credential Manager, alter the Gateway environment, or start REST probes without separate explicit authorization. Keep all values and tokens out of output and GitHub. The current REST status is **credentials absent through configured environment scopes; OAuth and REST connectivity unverified and blocked pending an authorized credential-provisioning method**.


## Credential Manager integration options review — 2026-11-23

### Source facts

Inspected on the validation branch:
- `04_Core/src/ai_kiwoom_gateway/config/secrets.py`
- `04_Core/src/ai_kiwoom_gateway/auth/kiwoom_issuer.py`
- `04_Core/src/ai_kiwoom_gateway/auth/token_manager.py`
- `09_Validation/tools/capture_market_snapshot_production_readonly.py`

Confirmed implementation:
- The current `EnvironmentSecretProvider` reads only `os.getenv(...)`; it does not query Windows Credential Manager.
- The OAuth issuer obtains both values from the injected `SecretProvider` immediately before creating the client-credentials token request body.
- TokenManager holds the access token in process memory and applies a refresh safety margin. No token persistence is shown in the inspected TokenManager.
- The existing production read-only capture script wires EnvironmentSecretProvider to the two configured environment names, then creates a SQLite store and starts a StorageWriter before making the collector available. It is a market-data capture workflow, not an authentication-only diagnostic.
- The capture script requires explicit `--ack-read-only-production`, makes six configured market requests across KOSPI/KOSDAQ, and persists captures locally. It must not be used as a credential-discovery or authentication-only test.

### Options considered

| Option | Gateway config / persistent environment | Secret exposure | Assessment |
|---|---|---|---|
| Temporary child process with inherited Process-scope variables | No persistent User/Machine variable change; child only | Secret exists in child environment and process memory | Best immediate fit for existing EnvironmentSecretProvider if separately authorized; cleanup and process lifetime must be controlled |
| Credential Manager-backed SecretProvider | No environment variable needed; requires code change and review | Secret retrieved into process memory | Best long-term architecture; out of scope for current frozen/source-unchanged constraints |
| PowerShell SecureString / PSCredential -> child stdin or named pipe -> custom provider | No persistent env change; requires custom helper/provider | Avoids command-line arguments; secret still in memory/pipe | More complex; do not add ad-hoc shell glue without a bounded implementation/review |
| Write secrets to .env, JSON, BAT, config, or temporary plaintext file | Changes secret storage / leaves recoverable artifact risk | High | Rejected |
| Set User/Machine environment variables | Persistent OS environment change | Broad process inheritance | Rejected under Gateway environment preservation constraint |
| Print/export Credential Manager secret values | Unnecessary disclosure | High | Rejected |

### Recommended direction

**Immediate, minimum-change path:** keep Gateway and its long-running Adapter/Consumer processes untouched. If separately authorized, launch a dedicated short-lived child PowerShell/Python process whose only task is an authentication-only OAuth token issuance check. The child should receive credentials only for its own process lifetime, keep them out of command-line arguments/stdout/stderr/files, use the existing issuer/token transport components without constructing BaseRestCollector/SQLiteStore/StorageWriter, and return only a redacted result classification plus token expiry metadata. The parent shell should not set or retain the variables. The implementation and error handling must be reviewed before execution.

This immediate path is **a design recommendation, not an executed or already-implemented operation**. A parent-to-child injection path still has in-memory exposure risks and must not be treated as equivalent to a hardware-backed secret vault.

**Long-term path:** introduce a separately reviewed Windows Credential Manager SecretProvider that implements the existing SecretProvider protocol and retrieves the two named credentials at runtime; make provider selection explicit and preserve EnvironmentSecretProvider as the existing default. This requires code, dependency, test, and security review and is not authorized or performed in this task.

### Authentication-only test acceptance criteria (proposed, not run)

- Retrieve only the two exact Credential Manager entries already confirmed by the operator; never enumerate or dump all credential values.
- Do not place credentials in command-line arguments, script source, logs, GitHub, files, User/Machine environment variables, or the long-running Gateway process environment.
- Request only `POST https://api.kiwoom.com/oauth2/token` using client_credentials.
- Do not issue any market-data, TR/history, account, order, or execution request.
- Do not create a storage session, SQLite database, capture manifest, or StorageWriter.
- Keep token in memory only; never print or persist the token, Authorization header, response body, app key, or secret.
- Output only: `credential_retrieval=PASS/FAIL`, `token_http_status`, provider return code category (redacted), `token_issued=TRUE/FALSE`, and expiry timestamp/remaining seconds.
- Always clear local variables and terminate the short-lived child process; PowerShell/.NET immutable strings cannot be guaranteed securely zeroed, so the residual process-memory exposure must be acknowledged.
- Do not change Adapter PID 13360, Consumer PID 12168, Gateway settings, environment, or execution guard.

### Current decision / boundary

- Immediate no-change integration route: **RECOMMENDED IN PRINCIPLE, NOT IMPLEMENTED**.
- OAuth authentication-only probe: **NOT RUN / requires separate explicit authorization**.
- Credential Manager secret value retrieval: **NOT performed in this review**.
- Long-term Credential Manager provider code change: **NOT authorized / NOT performed**.
- No REST API call, market data request, TR/history query, storage write, environment change, config/source change, or process restart was performed.
- Keep `ExecutionEnabled=false`, Consumer `read_only=true`, and feature usage `RESEARCH`.


## Minimal Credential Manager integration design — 2026-11-23

### Objective
Connect the two already-existing Windows Credential Manager entries to the current REST OAuth SecretProvider seam while preserving the existing Gateway architecture and OpenAPI+ Adapter session.

### Confirmed current-branch source
- `04_Core/src/ai_kiwoom_gateway/config/secrets.py` defines `SecretProvider` and `EnvironmentSecretProvider`. The latter reads only `KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET` from the process environment.
- `04_Core/src/ai_kiwoom_gateway/auth/kiwoom_issuer.py` already consumes the injected `SecretProvider`; it does not need to know where credentials are stored.
- `04_Core/src/ai_kiwoom_gateway/auth/token_manager.py` owns in-memory token lifecycle and does not need credential-storage changes.
- Existing REST capture script directly constructs `EnvironmentSecretProvider` and also creates the SQLite store/StorageWriter. It is not suitable as an authentication-only diagnostic path.

### Minimal target design
1. Add or reuse one `WindowsCredentialManagerSecretProvider` implementing the existing `SecretProvider` protocol.
2. Read only the two exact current-user Generic Credential targets already recorded by the operator:
   - `AI-Kiwoom-Gateway/KIWOOM_APP_KEY`
   - `AI-Kiwoom-Gateway/KIWOOM_APP_SECRET`
3. Add one explicit provider-construction/selection seam for REST auth. Preserve `EnvironmentSecretProvider` as the current default; do not silently change the default provider.
4. Leave `KiwoomTokenIssuer`, `TokenManager`, OpenAPI+ Adapter, Consumer, REST collectors, storage/writer, Ops contract and runtime configuration unchanged.
5. Add focused tests for target selection, missing/empty values, non-Windows behavior, blob decoding, and secret-redacted errors. Never assert or print real credential values.

### Blocking implementation detail
Historical implementation branches contain Credential Manager readers with conflicting Credential Blob assumptions:
- Some decode the Generic Credential blob as UTF-16LE.
- Another explicitly defines the application blob contract as UTF-8.
The current-branch source does not specify the encoding used when the existing Windows entries were written. This must be verified from the original credential-writing method or an operator-provided non-secret metadata check. Do not try both encodings heuristically and do not rewrite the stored entries.

### Essential work sequence
- Step 1: verify the existing entries are Generic Credentials and confirm the write-time encoding without reading or displaying secret values.
- Step 2: implement the single provider using that confirmed encoding; add the smallest explicit selection seam while retaining the environment provider default.
- Step 3: run isolated unit tests only; do not invoke Credential Manager against actual values during test.
- Step 4: separately authorize a one-shot authentication-only OAuth probe if the user wishes to verify real credentials. That probe must not create collectors, market-data requests, SQLite stores, capture manifests, or writers.

### Acceptance and safety
- No credential values/tokens in command line, logs, files, GitHub, or output.
- No persistent User/Machine/Process environment changes.
- No Credential Manager writes/deletes/updates.
- No OAuth or REST request without separate explicit authorization.
- Do not touch current Adapter PID 13360 or Consumer PID 12168.
- Keep execution disabled, Consumer read-only, and feature usage RESEARCH.
- No main changes, PR merge, GitHub Actions, or scope expansion.

### Current status
- Design: COMPLETE.
- Reusable historical provider code found: YES, but not safe to copy until blob encoding is confirmed.
- Current-branch implementation: NOT STARTED; blocked on encoding confirmation and verifying the provider-selection location.
- OAuth authentication: NOT ATTEMPTED.


## Credential Manager target existence check — operator output (2026-11-23)

The operator ran a value-redacted `cmdkey /list` presence check for the two exact target names.

| Target | Exists |
|---|---:|
| `AI-Kiwoom-Gateway/KIWOOM_APP_KEY` | true |
| `AI-Kiwoom-Gateway/KIWOOM_APP_SECRET` | true |

Assessment:
- Both named Credential Manager targets are discoverable by `cmdkey /list`: PASS.
- This output does not establish credential type (Generic vs. another type), blob encoding (UTF-8 vs. UTF-16LE), secret readability through the Windows CredRead API, or credential validity.
- No credential values were read or displayed; no credential was created, changed, or deleted.
- No OAuth token request or REST request was performed.

Next minimal step:
- Confirm the original write-time storage method or non-secret metadata proving credential type and blob encoding. Do not probe values by decoding guesses and do not rewrite entries.
- Once encoding/type is confirmed, implement only the existing `SecretProvider` extension and explicit construction seam; preserve the EnvironmentSecretProvider default. Keep KiwoomTokenIssuer, TokenManager, Adapter, Consumer, REST collectors, storage, and Ops runtime config unchanged.


## Credential Manager original write-path investigation — 2026-11-23

### Repository evidence reviewed
- PR #99 (integration/n2e-credential-provider-source-time-20261116) defines Windows Generic Credential blob encoding as UTF-8 application bytes, explicitly rejects invalid UTF-8, and records that Windows leaves Generic Credential blob format application-defined.
- PR #99 WindowsCredentialManagerSecretProvider reads the exact current-user Generic Credential targets AI-Kiwoom-Gateway/KIWOOM_APP_KEY and AI-Kiwoom-Gateway/KIWOOM_APP_SECRET.
- PR #99 provider-selection factory keeps environment as default and allows windows-credential-manager only by explicit selection; unknown selections fail closed.
- Existing tests use synthetic values and verify UTF-8 decode, invalid byte rejection, named target use, non-Windows failure, and explicit provider selection.
- PR #99 defines UTF-8 as the application contract, but that body alone is not proof of how local credential values were originally written.

### Operator-provided operational evidence recorded in the existing 2026-11-17 handoff
- The two existing targets were updated from secure PowerShell prompts.
- Win32 CredReadW read-back compared each stored UTF-8 blob with the corresponding secure prompt input in memory.
- Operator result recorded: CREDENTIAL_PAIR_MATCH=PASS.
- No values or hashes were printed.
- The same checkpoint records a subsequent explicit Credential Manager provider OAuth-only check with HTTP 200 / PASS.
- This demonstrates that the populated current Credential Manager entries were read back and matched the prompted input under the project's UTF-8 blob contract on 2026-11-17. It does not disclose or establish the earlier historical method used before that correction.

### Finding / confidence boundary
- Confirmed for the 2026-11-17 correction: the entries are Windows Generic Credentials, their blobs were treated as UTF-8 bytes, and a CredReadW read-back equality check passed.
- The exact original command/script used to first create the entries before that correction is not present in the inspected repository record.
- Strongest supported conclusion: the existing entries were corrected/validated using secure PowerShell prompt input plus Win32 CredReadW comparison with UTF-8 Generic Credential blobs; the earlier initial-write method is not documented in GitHub.
- Do not describe this as proven initial history; do not assume a PowerShell cmdkey or CredentialManager module write path.

### Impact on minimum implementation
- The current branch may target the established UTF-8 Generic Credential contract for the corrected entries.
- Reuse the existing UTF-8 provider implementation and explicit factory from PR #99 as a reference; do not copy the UTF-16LE historical variant.
- This investigation performed no Credential Manager read or write, OAuth request, REST call, runtime/config change, process restart, PR merge, Actions run, or Main edit.


## Minimal UTF-8 Credential Manager SecretProvider implementation — 2026-11-23

### Scope
Implemented only on branch docs/runtime-provider-realtime-validation-20261123:
- Added a Windows Generic Credential reader and WindowsCredentialManagerSecretProvider to config/secrets.py.
- It reads only the two fixed current-user Generic Credential targets, uses the established UTF-8 byte contract, calls CredFree in a finally block, rejects empty/invalid/oversized data, and has no environment fallback.
- Added an explicit --secret-provider selector to the existing bounded Production read-only capture entrypoint. Choices: environment (default) or windows-credential-manager.
- Left SecretProvider protocol, EnvironmentSecretProvider behavior/default, KiwoomTokenIssuer, TokenManager, Adapter, Consumer, REST endpoint definitions, storage schema, Ops config, and Main unchanged.
- Added focused unit tests using synthetic mocked values only.

### Safety boundary
- No real Credential Manager secret value was read during this code change.
- No OAuth, REST market-data, TR/history, account, order or execution request was issued.
- No environment variable or Credential Manager entry was changed.
- No Adapter/Consumer process, DB, WAL/SHM, Writer, scheduler or runtime setting was touched.
- No PR merge, GitHub Actions run, or Main edit.

### Validation status
- Source patch applied on feature branch only.
- Offline validation still required before code change is considered complete.
- Live credential retrieval and isolated OAuth-only test remain unattempted and require separate explicit authorization.


## Operator offline test result — 2026-11-23

Operator executed from `D:\\chatgpr\\AI-Kiwoom-Gateway-Runtime-Provider-20261122` with `PYTHONPATH` set to that worktree's `04_Core\\src`:

- Command: `python -m pytest 08_Tests/unit/config/test_secrets.py -q`
- Result: **2 passed in 3.24s**, exit code 0.
- Pytest emitted a `pytest-asyncio` deprecation warning because `asyncio_default_fixture_loop_scope` is unset; this warning did not fail the tests.

Interpretation:
- This run validates the two EnvironmentSecretProvider tests present in that local worktree's test file at execution time.
- It does **not** validate Windows Credential Manager retrieval, UTF-8 blob decoding, or explicit provider selection: the observed count of two passing tests corresponds to the older two-test version, not the expanded provider test suite committed on this GitHub feature branch.
- It does not establish that the Runtime Provider local worktree contains or imports the latest GitHub feature-branch code.
- No actual Credential Manager values were read, no OAuth/REST request was made, and no Gateway process or runtime setting was changed by this test.

Next validation required before claiming the new provider code is tested:
- Fetch/check out the exact feature-branch commit in an isolated worktree (do not modify the live Runtime Provider worktree or current Gateway processes), then run the expanded `08_Tests/unit/config/test_secrets.py` offline suite there.
- Keep OAuth-only verification separate and require explicit authorization.
