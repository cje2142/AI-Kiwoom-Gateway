# AI-Kiwoom-Gateway — Stock Ingestion Investigation Handoff (2026-10-13, checkpoint 2)

## Scope
Continuation backup after inspecting the 0B/0D stock normalizer outputs, latest-event state, stock snapshot builder, and runtime test coverage. This checkpoint is documentation first; no production capture, process restart, login, scheduler change, order, or execution was performed.

## Repository checkpoint
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Default branch at check: `main`
- Base commit observed: `a4fdb090469f01a4fe5f9d2a7d5a27143b83a021`
- Prior handoff: `01_Docs/KIWOOM_GATEWAY_DATA_INGESTION_HANDOFF_2026-10-13.md`
- This follow-up is additive and does not replace the prior handoff.

## Safety invariants
- Keep `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.
- Do not run GitHub Actions; usage is exhausted.
- Do not use Remote Desktop Commander.
- Do not start production 0B/0D WebSocket capture or market REST capture without explicit approval. “Read-only” capture still makes real Production network requests.
- Do not restart/relogin the shared Adapter or Consumer as part of offline validation.
- Do not merge implementation work into `main` without a reviewed result.

## Local-machine observations supplied by operator (not independently live-checked here)
- Adapter PID 6200, localhost port 18765; Consumer PID 10048, localhost port 18766.
- Adapter reported READY/Connected/PRODUCTION/RealtimeRegistered with futures callback activity.
- Consumer health reported READY with `read_only=true`, `execution_enabled=false`; the futures context endpoint returned data.
- `/v1/stocks/005930/snapshot`, stock bundle, and market snapshot requests returned 404; stock quality/features routes returned 200 with empty/default-null state.
- Treat PIDs, ports, and endpoint results as the operator's snapshot at the time collected, not current live proof.

## Findings confirmed from source and output
1. `09_Validation/tools/run_consumer_api.py` creates one `ConsumerRuntime` and starts only `OpenApiFuturesConsumerBridge`. This operational entrypoint has no stock 0B/0D bridge wired in.
2. `ConsumerRuntime.ingest_event()` supports `TRADE_PRINT` and `ORDERBOOK_SNAPSHOT`, calls `LatestEventState.ingest()`, then calls `build_stock_snapshot()` and publishes a stock topic/bundle when an accepted stock event produces a snapshot.
3. `build_stock_snapshot()` expects:
   - trade: `payload.trade.current_price_native_signed_krw`, `payload.trade.change_pct`;
   - market: `payload.market.cumulative_volume_share`, `payload.market.cumulative_turnover_krw`;
   - book: `payload.summary.best_bid_native_signed_krw`, `payload.summary.best_ask_native_signed_krw`.
4. The inspected 0B normalizer output includes the required trade and market fields in the expected nested locations. The 0D normalizer output includes `payload.summary` and `payload.levels`; the exact required best-bid/ask keys should remain asserted in tests.
5. `LatestEventState` keys events by `(event_type, symbol)` and rejects events whose `lineage.store_sequence` is not strictly newer than the previous event of that type/symbol.
6. The 0B/0D endpoint registry was previously inspected and both stock endpoints are `enabled=False`. The standalone realtime runner persists raw capture; it is not itself the running ConsumerRuntime bridge.
7. Existing integration test `08_Tests/integration/test_consumer_api.py` covers the read-only health boundary, futures snapshot/WebSocket, and stock 404 behavior when no stock snapshot exists. Existing consumer runtime tests cover futures, not an end-to-end stock event path.
8. The operator reported 35 passing tests across prior offline test groups (endpoint guard, realtime runner/WebSocket/audit, normalizers, quality, runtime, bundle runtime, and consumer API). Those are previously reported results, not a new test run in this checkpoint.

## Diagnosis
The normalizer fields are broadly compatible with the stock snapshot builder. The strongest current explanation for missing live stock snapshots is that the long-running Consumer only starts the futures bridge, while the stock realtime capture/normalization path is standalone and disabled by default. This is a source-level conclusion; it does not independently establish the live local process state at this moment.

## Next task — offline-only, no runtime wiring yet
1. Add focused tests for synthetic accepted 0B/0D canonical events flowing through `ConsumerRuntime.ingest_event()` to stock snapshot creation and the existing Consumer API route.
2. Assert canonical price sign semantics, best bid/ask, volume fields, quality gate behavior, and that a request remains 404 before an event is ingested and becomes 200 after accepted synthetic input.
3. Run only those tests locally/offline if a suitable local environment is available; do not invoke GitHub Actions.
4. After test coverage exists, design (do not yet deploy) how normalized events can safely reach the existing runtime without creating a second Kiwoom production session or bypassing quality/lineage gates.
5. Keep architecture/data-contract v0.1 frozen. No change to production endpoint enablement, Consumer entrypoint, or execution settings in this phase.

## Not done
- No code change or test execution was performed as part of writing this checkpoint.
- No production HTTP/WebSocket capture, live session, process restart, or login was performed.
- No claim is made that the live Consumer has been repaired.


## Follow-up implementation checkpoint (2026-10-13)
- Confirmed schema mismatch: the 0D normalizer emits best bid/ask prices under `payload.levels[level=1].bid/ask.price_native_signed_krw`; it does not populate the top-level summary keys `best_bid_native_signed_krw` / `best_ask_native_signed_krw` expected by the original stock snapshot builder.
- On branch `test/stock-ingestion-runtime-20261013`, updated `snapshot/builders.py` to use summary best-bid/ask fields when present, falling back to level-1 bid/ask prices when those summary keys are absent. This preserves compatibility with either producer shape.
- Added `08_Tests/integration/test_stock_runtime_ingestion.py` with synthetic, offline canonical events. It covers stock API 404-before-ingestion / 200-after-ingestion, normalized level-1 quote mapping, volume fields, read-only health flags, and BLOCK-gate non-overwrite behavior.
- This change has not been executed in a local Python environment in this checkpoint. GitHub Actions were not run. The branch is not merged.
- Next: run the new integration test and relevant existing builder/runtime tests locally, then review results. Keep the live Consumer/Adapter untouched and do not enable 0B/0D production endpoints.


## Offline test result and import-path diagnosis (2026-10-13, operator-run)
- The first local test attempt reported 1 failure / 9 passes because the global Python environment imported a stale temporary checkout at `C:\\Users\\CJE\\AppData\\Local\\Temp\\AI-Kiwoom-Gateway-test-20261012-095022\\04_Core\\src\\...`.
- Confirmed active branch: `test/stock-ingestion-runtime-20261013`; working tree was reported clean before this test rerun.
- Set session-only `PYTHONPATH=D:\\chatgpr\\AI-Kiwoom-Gateway\\04_Core\\src`. Verified both package and builders module import from the active local checkout and `build_stock_snapshot` source included level-1 fallback logic.
- Reran offline checks with `python -m pytest -q 08_Tests/integration/test_stock_runtime_ingestion.py 08_Tests/integration/test_consumer_api.py 08_Tests/unit/snapshot/test_builders.py 08_Tests/unit/consumer/test_runtime.py`.
- Result reported by operator: **10 passed, 0 failed, 1 StarletteDeprecationWarning in 0.46s**.
- Scope: synthetic/offline tests only. This does not prove the running Consumer receives real Kiwoom 0B/0D stock events.
- Warning: Python was invoked with the current repository source via session-only `PYTHONPATH`; a newly opened PowerShell session may need the environment setting repeated. The temporary checkout remains on the import path only if another environment setting reorders the package path.
- No GitHub Actions run, production capture, process restart, login, deployment, execution setting change, or merge was performed.

## Next task — design-only integration investigation (no live source added yet)
1. Inspect the exact Adapter local status/realtime route contract and the existing futures bridge's polling, cursor, reconnect and event-ingest patterns.
2. Determine whether the shared Windows Adapter can safely expose stock 0B/0D events from its already-owned session, versus any alternative that would create a second Kiwoom production session. Do not start or enable a separate WebSocket runner.
3. Design normalization and quality-gate placement from raw capture records to canonical `TRADE_PRINT` / `ORDERBOOK_SNAPSHOT` events, preserving symbol, source time, store sequence, freshness and lineage. Do not bypass `ConsumerRuntime.ingest_event()`.
4. Add offline tests/design contract first; preserve v0.1 frozen boundaries and read-only controls. No runtime wiring or endpoint enablement until source/session ownership is established from evidence and reviewed.
5. Reconfirm that `read_only=true`, `execution_enabled=false`, and `orders_authorized=false` remain invariant. Do not run GitHub Actions; do not merge to `main`.


## Shared Windows Adapter source audit (2026-10-13)
- Static source inspection confirms Program.cs constructs only FuturesRealtimeEventStore; OpenApiHostForm.OnShown() registers only the front futures contract and its callback always uses FuturesRealtimeExtractor.
- FuturesRealtimeExtractor recognizes only futures trade/orderbook real types; unsupported real types are dropped from the normalized event stream.
- LocalStatusServer.cs has routes for health/status/futures front/futures latest/futures events/research futures history; no stock realtime event route exists in the current source.
- Therefore the existing shared Adapter currently has no 0B/0D stock event queue or HTTP route. The standalone Python 0B/0D collector uses its own Kiwoom WebSocket transport and must not be started as a workaround because that may create a second production session.
- Important sequence finding: current callback sequence is allocated globally before futures classification. If stock records are added to a separate stream, reusing global sequence values with a stock-only bounded queue can make unrelated futures events look like stock sequence gaps. Specify and test per-stream cursor/overflow semantics before wiring.
- The detailed design note was updated to reflect these source findings and a staged implementation direction: extend the existing Windows Adapter/session with explicit opt-in stock subscriptions; add a stock-specific event model/extractor and bounded queue/localhost route; add a stock Consumer bridge that performs 0B/0D normalization and DQ before ConsumerRuntime.ingest_event; keep the existing futures route/cursor contract unchanged.
- Following the source audit, a first Adapter-only implementation slice was committed on this feature branch: stock raw event/spec/extractor/store types; explicit `--stock-symbols` opt-in; localhost stock status/latest/events routes; stock event dispatch inside the existing OCX callback; and synthetic checks in AdapterSelfTest.
- This implementation has not yet been built or executed locally. The Windows x86 structural self-test/build remains a required gate. No Consumer stock bridge/normalization/DQ wiring is present yet, so the live Consumer API remains unchanged.
- No endpoint registry default was enabled, no stock symbols are configured by default, and no production capture/login/restart/order/execution occurred. Do not run live subscription until local build/tests pass and the operator explicitly approves market-time validation.

## Stock bridge source implementation checkpoint (2026-10-13; local verification pending)
- Added an opt-in stock raw event path to the existing Windows Adapter: StockRealtimeSpec/Event/Extractor/EventStore; `--stock-symbols` requires 1-100 unique six-digit codes and defaults to no symbols; stock routes are localhost GET-only.
- Added the Consumer OpenApiStockConsumerBridge, which converts raw 0B/0D fields to the existing normalizer raw-capture contract, runs endpoint-specific normalizers and DQ evaluators, then calls ConsumerRuntime.ingest_event. The new path remains PENDING_DIRECT_RUNTIME so it cannot be promoted to VERIFIED on source edits alone.
- Updated run_consumer_api.py source to start/stop this stock bridge alongside the futures bridge. This does not change the already-running Consumer process until a separately approved deployment/restart.
- Added synthetic bridge tests in 08_Tests/unit/consumer/test_openapi_stock_bridge.py and AdapterSelfTest assertions for symbol opt-in, FID registry, raw fields, independent stock sequence, and execution-disabled status.
- No local Python tests or Windows x86 build/self-test have been run for this new implementation. GitHub Actions remain disabled. No PR, merge, production capture, login, process restart, or live stock subscription was performed.
- Next mandatory operator gate: fetch the feature branch into the local checkout; inspect the diff; run the Windows Adapter x86 publish/self-test and Python bridge/integration tests with the local PYTHONPATH set. If failures occur, fix them before wiring/deployment claims. Do not pass `--login --stock-symbols` on Production as part of this test.

## Operator validation checkpoint — isolated Windows build required (2026-10-13)
- Operator fetched and fast-forwarded the local checkout from `4bc3ba6` to `429c14c` on `test/stock-ingestion-runtime-20261013`; the pull reported 16 files changed.
- Offline Python regression command completed with **26 passed, 1 StarletteDeprecationWarning in 0.64s**. This covers the selected stock bridge, futures bridge, 0B/0D normalizer, realtime quality, stock ingestion integration, Consumer API, snapshot builder, and runtime tests.
- Windows Adapter publish did **not** reach a source compilation verdict: MSBuild failed while copying the apphost because `AI.Kiwoom.OpenApi.WindowsAdapter.exe` was locked by existing process PID `6200` (MSB3027/MSB3021 after retries).
- The subsequent `--self-test` command could not find the expected publish artifact because publish failed. It is not a self-test failure; the executable was absent at that path.
- **Do not terminate/restart PID 6200** to free the file. The next validation step is a separate output/intermediate directory so the currently running Adapter and its files remain untouched. Example from the adapter project directory:

  ```powershell
  $BuildRoot = Join-Path $env:TEMP "AI-Kiwoom-Gateway-Adapter-buildcheck-20261013"
  New-Item -ItemType Directory -Force -Path $BuildRoot | Out-Null
  dotnet publish -c Release -r win-x86 --self-contained true `
    "-p:BaseOutputPath=$BuildRoot\bin\" `
    "-p:BaseIntermediateOutputPath=$BuildRoot\obj\" `
    "-p:PublishDir=$BuildRoot\publish\"
  if ($LASTEXITCODE -ne 0) { throw "Isolated Adapter publish failed." }
  & (Join-Path $BuildRoot "publish\AI.Kiwoom.OpenApi.WindowsAdapter.exe") --self-test
  if ($LASTEXITCODE -ne 0) { throw "Isolated Adapter self-test failed." }
  ```
- If isolated publish succeeds, the self-test remains an offline structural test and must not use `--login` or `--stock-symbols`. Do not test live stock registration yet.
- No source fix is justified by the file-lock failure alone. No GitHub Actions, PR, merge, login, production capture, process restart, or execution-setting change occurred. Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.

## Follow-up: first isolated build command had a property-isolation issue (2026-10-13)
- Operator attempted to isolate both `BaseOutputPath` and `BaseIntermediateOutputPath` under the temp directory. Compilation then failed with duplicate `TargetFrameworkAttribute`, `AssemblyCompanyAttribute`, and related generated assembly attributes (`CS0579`).
- This output does not establish a source-level compile bug. The previous command changed the intermediate path while the project still had its normal in-tree `obj` artifacts, which can result in generated source being included twice by default item globs.
- Corrected next attempt: keep the project's normal intermediate path and override only `OutputPath` plus `PublishDir` so the existing running Adapter's normal `bin` executable is not overwritten. If this still fails, capture the first compiler error and stop; do not delete `obj` or terminate PID 6200.
- Example from the adapter project directory:

  ```powershell
  $BuildRoot = Join-Path $env:TEMP "AI-Kiwoom-Gateway-Adapter-buildcheck-20261013-v2"
  New-Item -ItemType Directory -Force -Path $BuildRoot | Out-Null
  dotnet publish -c Release -r win-x86 --self-contained true `
    "-p:OutputPath=$BuildRoot\bin\" `
    "-p:PublishDir=$BuildRoot\publish\"
  if ($LASTEXITCODE -ne 0) { throw "Isolated Adapter publish failed; do not start another Adapter." }
  $Exe = Join-Path $BuildRoot "publish\AI.Kiwoom.OpenApi.WindowsAdapter.exe"
  if (-not (Test-Path $Exe)) { throw "Published executable missing: $Exe" }
  & $Exe --self-test
  if ($LASTEXITCODE -ne 0) { throw "Isolated Adapter self-test failed." }
  ```
- The executable must be run only with `--self-test`; no `--login`, no stock symbol arguments, and no live session validation. This is still a pending operator-run step.


## Operator validation checkpoint — build and Python regression passed (2026-10-13, checkpoint 3)

### Verified operator-run results
- Local branch: `test/stock-ingestion-runtime-20261013`.
- HEAD and upstream were both reported as `429c14cb1486a829cc9dc3b7eb8583502838a7a0`; `git status -sb` showed a clean worktree.
- Isolated Adapter publish succeeded using temporary `OutputPath` and `PublishDir` while leaving the normal intermediate path unchanged. Output was under `%TEMP%\AI-Kiwoom-Gateway-Adapter-buildcheck-20261013-v2\publish`.
- Isolated executable `--self-test` printed `OPENAPI_ADAPTER_SELF_TEST_PASS`; checks included `execution_enabled=false`, `localhost_only=true`, `entrypoint_sta=true`, `ocx_instantiated=false`, futures registry/extractor/buffer, stock FID registry, stock realtime opt-in, and stock event buffer.
- Python regression command ran against current repo source with session-only `PYTHONPATH=D:\chatgpr\AI-Kiwoom-Gateway\04_Core\src`: **26 passed, 1 StarletteDeprecationWarning in 0.54s**. Covered stock/futures bridges, 0B/0D normalizers, quality, stock runtime ingestion, Consumer API, snapshot builders and runtime.
- UTF-8 source inspection confirmed the real-type strings are intact: `주식체결` and `주식호가잔량`. Earlier garbled display was caused by terminal encoding/display, not confirmed source corruption.
- Adapter PID 6200 remains the existing process at the normal `bin\Release` path with command line `--bind 127.0.0.1 --port 18765 --login --research-history-probe`. Do not kill/restart it; do not launch another adapter.

### Static review findings / unresolved
1. `OpenApiStockConsumerBridge.initialize_cursor()` sets its cursor to `latest_sequence`, so events already in the event queue at bridge startup are deliberately skipped. This should be documented as a known startup policy or changed in a separately tested patch if startup replay is required.
2. `poll_once()` only forwards `overflow_detected` to each event processed in the response. If `overflow_detected=true` but `events=[]`, no Consumer event receives `RESET_REQUIRED`; the discontinuity may therefore not be reflected in Consumer quality state until a later event arrives. Add an offline test and design a safe way to surface persistent stream discontinuity without fabricating a market event.
3. The stock event store correctly tracks `dropped_through_sequence` using the sequence of events actually removed from its own queue. Confirm the Adapter sequence allocator used for stock is independent from futures; an independent stock cursor must not consume gaps from unrelated futures events.
4. Normalizers still label the canonical `source_channel` as `KIWOOM_REST` and `transport` as `WEBSOCKET`; the new bridge reads local Adapter HTTP routes over loopback, whose upstream events originate in the Kiwoom OpenAPI+ OCX callback. Review the semantics and lineage policy before altering these fields; no change has been made.
5. FID lists and native field semantics have not yet been checked against an authoritative Kiwoom OpenAPI+ field reference. Self-test only confirms registry structure; it does not validate actual FID meanings/values.
6. `StockRealtimeExtractor` currently labels extracted stock fields `SourceVerification="VERIFIED_DIRECT_FID_REGISTRY"`; bridge DQ deliberately overrides downstream quality evaluation with `PENDING_DIRECT_RUNTIME`. Confirm this raw metadata is not treated elsewhere as a verified production source.
7. The shared Adapter is structurally integrated, but `--self-test` reports `ocx_instantiated=false`; there is no evidence from this test that the OCX callback, live stock registration or consumer end-to-end path works.

### Safety / scope maintained
- No GitHub Actions were run. No PR was created, no merge or `main` update occurred.
- No login, production capture, stock subscription, process restart, or order/execution was initiated during this checkpoint.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; no endpoint defaults or execution controls changed.
- Runtime FID/live market validation remains an explicit later approval gate, not part of offline checks.

### Next tasks (ordered)
1. Review authoritative Kiwoom FID mappings for all trade and ten-level orderbook fields and identify any wrong/duplicate/missing IDs before asserting correctness.
2. Add offline tests for overflow response with empty event list, recovery/continuity transitions, initialization cursor semantics, and repeated fetch/runtime exceptions. Decide whether startup should start from latest or replay retained events.
3. Review the quality report shape and source-channel/transport lineage for Adapter-originated OCX records. Keep `PENDING_DIRECT_RUNTIME` until direct runtime validation.
4. Run the focused Python tests after any local fix; publish/self-test only in a separate temporary output path. Do not use live session arguments.
5. Append final test results and chosen continuity/cursor policy to this handoff. Only after static audit and explicit operator approval consider any live market-time validation; do not deploy/restart the current Consumer as part of this offline phase.


## Backup index update (2026-10-13)
- Most recent validation / risk log is also recorded in `01_Docs/KIWOOM_GATEWAY_STOCK_BRIDGE_DESIGN_NOTE_2026-10-13.md`, append checkpoint 3.
- Documentation commits this turn:
  - `d8f050685fc8b346019b9aa4a1a05caf7e6df546` — backup test/build results and remaining risks in this handoff.
  - `5f4ffba6be6bd6cdb8016a71954267244794edec` — source-audit notes and next steps in design note.
- Feature branch compare checked after the documentation updates: `test/stock-ingestion-runtime-20261013` is **42 commits ahead, 0 behind** `main`. This is not a PR or merge; the feature branch remains separate.
- Latest test evidence remains operator-provided: isolated Adapter build/self-test pass and 26 Python tests passed with one deprecation warning. No new test execution occurred from the GitHub documentation updates.


## Checkpoint 4 — bridge continuity hardening and official FID audit (2026-10-13)

### Code committed to feature branch
- Commit: `9b628c5f6581bb83f459526da645e7df090126f3` — `fix: harden stock bridge continuity and add FID audit`.
- Hardened `OpenApiStockConsumerBridge` with an explicit `replay_retained_events` option (default remains false/start-at-latest for compatibility), a diagnostics snapshot, oldest/latest/overflow tracking, an overflow latch, sequence duplicate/order checks, and structured error counters.
- If overflow is reported with an empty event list, the bridge now keeps `continuity_status=RESET_REQUIRED` in its diagnostics and does not invent a fake trade/quote event.
- Normalization/runtime-ingest exceptions now preserve the cursor for retry and record error diagnostics. Deterministic runtime `False` outcomes are counted as rejections and advance the cursor to avoid retry loops.
- Canonical v0.1 `source_channel`/ `transport` strings were not silently rewritten. A separate `bridge_diagnostics` field notes the known path (Windows Adapter local HTTP, upstream Kiwoom OCX, verification still pending).
- Added focused offline bridge tests for empty overflow responses, overflow latching into the next event, replay/start-at-latest cursor policies, normalizer failure, runtime exception, deterministic rejection, duplicate sequence, and poll failure.
- Added `01_Docs/KIWOOM_GATEWAY_STOCK_FID_AUDIT_2026-10-13.md` with official field references and unresolved IDs.

### Official source audit
- Official Kiwoom OpenAPI+ developer manual: https://download.kiwoom.com/web/openapi/oapimanual.pdf, sections 5.2 (주식체결) and 5.4 (주식호가잔량).
- Core trade FIDs (20, 10, 11, 12, 27, 28, 15, 13, 14, 16, 17, 18, 25, 228, 290) match the official manual.
- The 10-level orderbook mapping formulas (ask price 41–50, ask qty 61–70, ask delta 81–90, bid price 51–60, bid qty 71–80, bid delta 91–100; time 21; totals 121/122/125/126; 23/24, 128/129, 138/139, volume 13) match the official manual.
- Extra trade FIDs 9081, 1030, 1031, 1314, 1315, 1316 were **not found in the inspected official manual's stock trade section**. They were not auto-removed; the actual installed KOA Studio real-time registry must be consulted before claiming these values are supported by the installed build.
- Official manual's 311 (market capitalization) and 691 (special accessibility field) were not in current list; they are optional and not used by current normalizer. Add only if a product requirement needs them.
- This reference check is not a live OCX field-value test.

### Verification status / caveat
- The previous operator-run local evidence remains: isolated Adapter publish/self-test pass, and 26 Python tests passed with one Starlette deprecation warning. These checks occurred before this code update.
- This GitHub commit does not contain new local test output; the new tests and revised bridge require execution in the Windows PC checkout.
- Feature branch compare after this commit: 44 commits ahead, 0 behind `main`. No PR or merge was made.
- The direct PC connection is currently unavailable: Desktop Commander reported the only device `DESKTOP-OP59I5G` offline, last seen 102 hours ago. This blocks direct local file/build/test verification until the agent device reconnects.

### Next tasks
1. Run focused Python tests (stock bridge, futures bridge, normalizers, quality, Consumer runtime/API) locally with the active repo `PYTHONPATH`; expect new tests may expose test harness/policy adjustments.
2. Review the new bridge carefully around the semantics of a latched `RESET_REQUIRED` and the policy for deterministic `ingest_event(False)`. Do not silently clear the reset flag on a clean poll; a separately specified resynchronization rule should be implemented/tested before clearing.
3. On the actual Windows machine, compare extras 9081/1030/1031/1314–1316 against KOA Studio's **installed** `주식체결` real-time FID registry; update the FID audit with labels and observed API build/version. No stock subscription needed for this registry inspection if KOA Studio metadata is available offline.
4. Re-run isolated .NET x86 publish/Self-Test using temp output paths only. Do not terminate PID 6200 or overwrite its executable.
5. Only after local offline gates pass, create a reviewed, read-only preflight plan for a separate explicitly approved demo-market validation. No Production stock subscription or second Kiwoom session.

## Checkpoint 5 — diagnostics contract and test expectations (2026-10-13)

- Commit `93f758c129b4ad09dae3c3dc6f8c24ce4fcf6732` — `fix: make stock bridge errors observable and keep v0.1 event schema`.
- The bridge no longer appends `bridge_diagnostics` to the frozen v0.1 canonical event. The ingress/upstream path is exposed through `OpenApiStockConsumerBridge.diagnostics()` instead, avoiding an unversioned canonical-schema extension.
- Cursor initialization and direct polling failures now increment errors and record a structured `last_error`. The background loop does not double-count these exceptions.
- The offline tests were adjusted to match the implementation: normalization and runtime-ingest exceptions are fail-closed (return zero accepted), leave the cursor unchanged, and record diagnostics; poll failures propagate to a direct caller while being recorded by the bridge.
- Branch compare after this code update is **47 commits ahead, 0 behind** `main`. No PR, merge, Actions, live subscription, login, or process restart was performed.
- Critical: revised code and additional tests have **not been executed** because the remote PC device remains offline. Previous 26-passed results apply only to the earlier version.


## Checkpoint 6 — continuity gaps and poison-event handling (2026-10-13)

- Commit `748a408dbb2e6ba991102035b3c8d47e40389ed7` adds per-stream sequence-gap detection even when Adapter `overflow_detected` is false. Any forward sequence jump sets `continuity_status=RESET_REQUIRED` and exposes `sequence_gap_detected=true`; it is never silently treated as contiguous.
- A malformed event or Consumer ingest exception now latches `blocked_event` and retains the cursor. The bridge will not hot-loop the same bad event or skip later events. Diagnostics expose the blocked sequence. `retry_blocked_event()` is an explicit release hook for an operator after reviewing the failure; it does not advance the cursor or clear RESET_REQUIRED.
- Added a synthetic sequence-gap test and updated normalization/runtime exception tests to assert blocked-event behavior.
- Updated the FID audit after reviewing existing Gateway evidence: `NATIVE_FIELD_MAPPING_v0.1.md` and `REALTIME_0B0D_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md` document historical 0B/0D direct-runtime evidence, including 23 trade events and 10 orderbook snapshots. That historical evidence supports the existing FID map but does not verify the new Windows OCX bridge or the current PC's installed KOA Studio.
- Latest feature branch comparison before this checkpoint was 50 commits ahead / 0 behind. This update remains documentation/code on the feature branch only.
- No local test has run against the latest code because the Remote Desktop Commander device is offline. The prior 26-pass suite predates the changes in commits `9b628c5`, `93f758c`, and `748a408`; do not present the newer code/tests as locally passing until rerun.


## Checkpoint 7 — operator-run test feedback and fixture correction (2026-10-13)

- The operator fetched/pulled feature HEAD `77f6d38` successfully and ran the focused Python suite locally on Windows/Python 3.13.
- Observed result: **2 failed, 33 passed, 1 StarletteDeprecationWarning in 0.88s**. Failures were:
  1. `test_stock_bridge_overflow_with_empty_events_latches_discontinuity`: the fake fetch returned overflow on the first poll, while the test expected a no-overflow poll first. This was a test-fixture call-count mismatch.
  2. `test_stock_bridge_detects_sequence_gap_even_without_overflow_flag`: the bridge correctly marked `RESET_REQUIRED`; the quality gate rejected the event, so `poll_once()` returned 0 rather than the test's expected 1. The assertion was changed to verify the gap diagnostics and quality-state continuity marker, not ingestion success.
- Follow-up test-only commit: `11e0604077052a20db76e89663bb1e5a28cf4bb7` — `test: correct stock bridge overflow and gap expectations`.
- The test fixture now returns one clean empty poll before overflow; the sequence-gap test expects 0 accepted because a discontinuity-marked event may be rejected by the quality gate.
- This is a reasoned test correction, **not yet verified**: the operator must pull the new commit and rerun the exact test suite. If either test still fails, retain the new output and fix the implementation/test based on the actual behavior.
- No PC agent was needed for this change; the operator ran the commands directly. No Adapter process, live Kiwoom session, production stock subscription, execution setting, main branch, PR, or GitHub Actions was changed.


## Checkpoint 8 — second operator test run and URL-fixture bug (2026-10-13)

- Operator pulled `cf16b5e` and reran the focused Windows/Python 3.13 suite.
- Result: **1 failed, 34 passed, 1 StarletteDeprecationWarning in 0.79s**. The only failure was `test_stock_bridge_detects_sequence_gap_even_without_overflow_flag`.
- Root cause is the test's URL dispatch predicate: `"after_sequence=0&limit=1" in url` also matches the polling URL with `limit=1000`, because `limit=1000` starts with the characters `limit=1`. The fake fetch therefore returned the cursor-initialization response (empty events) during polling, so the sequence-gap branch never ran. This is a test fixture bug, not evidence that the bridge gap detector failed.
- Follow-up commit `fc7d71bb860060ce4500ce6811c09a312ee9a27c` changes the predicate to exact suffix matching: `url.endswith("after_sequence=0&limit=1")`.
- Not yet locally rerun. Pull the new commit and rerun the focused suite before treating this checkpoint as passed.
- No production Adapter/session, Kiwoom login, live stock subscription, orders, main branch, PR, or GitHub Actions were touched.


## Checkpoint 9 — operator rerun after exact URL matching (2026-10-13)

- Operator pulled `4f03dc6` and reran the focused suite: **1 failed, 34 passed, 1 StarletteDeprecationWarning in 0.79s**.
- The URL-fixture correction worked: the gap test now reaches `poll_once()`. It returns `1`, not `0`, because the runtime accepted the normalized event even though the bridge attached/latched `RESET_REQUIRED`. The failure was therefore a brittle assertion about the DQ acceptance decision, not a failure of sequence-gap detection.
- Follow-up commit `0fcac36dcac201c4f100f5820654f9c2450ada01` removes the acceptance-count assumption. The test now checks the intended diagnostics and quality-state continuity marker independently of whether the DQ runtime accepts or rejects the event.
- This latest test change has **not yet been run locally**. Re-pull and rerun the focused suite. If it passes, separately inspect whether the DQ contract intentionally permits an event marked `RESET_REQUIRED`; do not silently change production acceptance policy based only on this test.
- No Actions, main branch, PR/merge, live Adapter process, Kiwoom login/subscription, or execution settings were changed.


## Checkpoint 10 — focused Windows/Python suite passes (2026-10-13)

- Operator pulled `7691a01` and reran the nine targeted test files on Windows / Python 3.13.
- Result: **35 passed, 0 failed, 1 StarletteDeprecationWarning in 0.60s**.
- The passing test run confirms the focused Python stock bridge, futures bridge regression checks, 0B/0D normalizers, realtime quality, stock ingestion integration, Consumer API, snapshot builders, and consumer runtime tests all pass for this checkout.
- The warning is from FastAPI's test client importing Starlette's deprecated `httpx` integration; it did not fail the suite. Track separately; do not introduce an unrelated dependency change into this ingestion task without checking project dependency constraints.
- Next validation gate: run the isolated Windows Adapter `dotnet publish` and `--self-test` command recorded in the handoff, using a separate temp output directory and **without** setting `BaseIntermediateOutputPath`. Do not start a second Adapter or touch the already-running process. If the isolated publish/self-test succeeds, record that as offline validation only; live OCX/market validation remains a separately approved step.
- Safety unchanged: no GitHub Actions, no main/PR/merge, no Kiwoom login or stock subscription, no orders, and keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 11 — focused Python suite and isolated Adapter self-test pass (2026-10-13)

- Operator confirmed the nine targeted Python test files pass on Windows / Python 3.13: **35 passed, 0 failed, 1 StarletteDeprecationWarning in 0.60s**.
- Operator then ran an isolated .NET publish using temporary `OutputPath` and `PublishDir` (without overriding `BaseIntermediateOutputPath`). Publish completed successfully.
- The isolated executable reported `OPENAPI_ADAPTER_SELF_TEST_PASS` and:
  - `execution_enabled=false`
  - `localhost_only=true`
  - `entrypoint_sta=true`
  - `ocx_instantiated=false`
  - `futures_fid_registry=true`
  - `realtime_extractor=true`
  - `realtime_buffer=true`
  - `stock_fid_registry=true`
  - `stock_realtime_opt_in=true`
  - `stock_event_buffer=true`
- This establishes offline compile/publish and self-test success for the isolated binary, not live OCX, Kiwoom login, or market subscription validation. `ocx_instantiated=false` is expected for this self-test.
- Next safe checks: record exact local HEAD and working-tree state; inspect stock DQ contract around `RESET_REQUIRED` and whether an event can be accepted while continuity remains latched. Keep any change test-only unless policy/code evidence shows a production fix is required.
- Do not launch the isolated binary in interactive mode, restart or interfere with the already-running Adapter, enable stock symbols, or perform live subscription without separate approval.
- No GitHub Actions, main branch, PR/merge, or execution authorization changes. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 12 — full branch review after offline gates passed (2026-10-13)

### Repository and safety state
- Observed `main` HEAD: `9e54f43635755af4313607a24f01db46265c1901` (`docs: back up stock ingestion investigation checkpoint`).
- Observed stock-ingestion feature branch HEAD before this checkpoint: `6a1f3e5ada46d245a8bda88cbd87920c4bdc872f`.
- Feature branch comparison: **61 commits ahead, 0 behind** main. The branch contains the documented stock bridge implementation and prior branch history; do not merge it wholesale without a separate review of all accumulated commits.
- Existing Draft PRs #1, #2, #3, #5, #6, #7 were visible in repo-level open PR results. This checkpoint does not update or merge them; they cover independent market/sector bundle contract work.
- Operator locally reported nine targeted Python test files: **35 passed, 0 failed, 1 StarletteDeprecationWarning in 0.60s**; isolated win-x86 .NET publish succeeded and `--self-test` reported `OPENAPI_ADAPTER_SELF_TEST_PASS`. These are operator-run results, not executions initiated by this checkpoint.
- Keep the Adapter's already-running production process untouched. No Actions, branch merge, PR mutation, Kiwoom login/subscription, or order/execution change.

### Source-level data quality finding
- `quality/realtime_common.py` accepts `RESET_REQUIRED` as a valid continuity status and emits anomaly `SEQUENTIAL_FEATURE_RESET_REQUIRED` with WARNING severity. Unless another invalid/missing/stale condition applies, gate action is `DEGRADED`, rather than `BLOCK`.
- The stock bridge intentionally sends its normalized event to `ConsumerRuntime.ingest_event()` with that continuity marker, and the runtime rejects events only when `quality_report.gate_action == "BLOCK"`. Therefore a sequence-gap event being accepted while marked `RESET_REQUIRED` is consistent with the current shared DQ policy, and `snapshot_generation`/stock snapshot may advance from that degraded event. This is a source-level contract observation, not live market validation.
- Do not silently redefine the shared DQ policy: doing so could alter existing 0B/0D behavior beyond this stock bridge. A policy decision should explicitly choose whether continuity loss must be BLOCK, degraded-but-observable, or accepted only into diagnostics with snapshots frozen.
- Stock bridge diagnostics latch `continuity_status="RESET_REQUIRED"` after a gap/overflow; later events retain the marker until an explicit reset procedure exists. The gap detector checks `AdapterSequence > cursor + 1`; the Adapter store's stock sequence is separate from futures and bounded to 4096 retained events.

### Remaining risks and bounded next steps
1. **Continuity policy decision:** keep current shared behavior unchanged until an explicit contract is approved. Add a regression test that proves `RESET_REQUIRED` maps to the expected DQ action and documents whether runtime snapshots may advance.
2. **Adapter source audit:** the source shows stock `SetRealReg` occurs only when explicit symbols are supplied; self-test did not instantiate OCX. Keep opt-in disabled by default.
3. **Local repo state:** have operator capture `git status --short --branch`, `git rev-parse HEAD`, and `git diff --check` to verify exact local checkout and whitespace checks. Do not presume the PC is at remote HEAD solely because tests passed.
4. **Run broader offline regressions only if time/resources allow:** after local sync, run the focused group and additional relevant normalizer/quality/snapshot/runtime tests with session-only `PYTHONPATH`. Do not use GitHub Actions.
5. **Live validation remains gated:** no direct OCX callback or live stock subscription has been verified. A future read-only demo validation needs explicit operator approval and a bounded plan, and must not start a second Adapter or Consumer, log in again, or request `--stock-symbols` on Production.
6. **Integration/review:** preserve the separate feature branch; do not merge its 61-commit history as an undifferentiated unit. Extract/review the stock-specific change set relative to the appropriate verified checkpoint before any PR/merge.

### Validation evidence
- Python focused suite: operator-run result, 35 passed / 0 failed / 1 warning, 0.60s.
- Isolated Adapter publish: operator-run successful output.
- Adapter `--self-test`: operator-run `OPENAPI_ADAPTER_SELF_TEST_PASS`, `ocx_instantiated=false`.
- No claim of live OCX runtime verification or market subscription validation.


## Checkpoint 13 — explicit regression coverage for continuity quality policy (2026-10-13)

- Source review found an existing regression test for `RESET_REQUIRED`, but the surrounding policy is important enough to make both `RESET_REQUIRED` and `GAP_DETECTED` explicit: with otherwise complete, fresh input and `DIRECT_RUNTIME` verification, neither continuity state may yield `ACCEPT`; both must stay `PARTIAL/DEGRADED` with the continuity marker retained.
- Added two synthetic-only tests to `08_Tests/unit/quality/test_realtime_quality.py`: direct-verified 0B + `RESET_REQUIRED`, and direct-verified 0D + `GAP_DETECTED`. The tests assert the quality report's continuity status, gate action, and warning anomaly where applicable.
- Commit: `3d16d3f7f169761f29d7eb08d7cc9c38d61ce85f`.
- The test additions have **not yet been executed locally**. Pull the branch and run the relevant quality test module first, then re-run the focused nine-file suite. Do not claim this new commit passes until the operator provides test output.
- This captures the current shared DQ contract without changing runtime behavior. Current behavior is intentionally `DEGRADED`, not `BLOCK`: runtime snapshot generation may advance with a degraded event. Whether continuity loss should freeze snapshots or hard-block events remains a product-policy decision and is not changed here.
- No live requests, Adapter/Consumer restarts, login, stock subscription, Actions, main writes, PR mutation, or merge were performed.


## Checkpoint 14 — operator rerun instructions for added quality tests (2026-10-13)

New test file changes in commit `3d16d3f` were not locally executed at the time of the change. The complete command bundle below runs the quality module first, then all nine focused files, and records the user's local branch/working-tree identity and whitespace check. Do not claim the new tests pass before the operator returns actual output.

```powershell
Set-Location "D:\chatgpr\AI-Kiwoom-Gateway"

git pull --ff-only origin test/stock-ingestion-runtime-20261013

$env:PYTHONPATH = "$PWD\04_Core\src"

python -m pytest -q "08_Tests\unit\quality\test_realtime_quality.py"
if ($LASTEXITCODE -ne 0) { throw "Quality-policy regression tests failed." }

python -m pytest -q `
  "08_Tests\unit\consumer\test_openapi_stock_bridge.py" `
  "08_Tests\unit\consumer\test_openapi_futures_bridge.py" `
  "08_Tests\unit\normalizer\test_realtime_0b_normalizer.py" `
  "08_Tests\unit\normalizer\test_realtime_0d_normalizer.py" `
  "08_Tests\unit\quality\test_realtime_quality.py" `
  "08_Tests\integration\test_stock_runtime_ingestion.py" `
  "08_Tests\integration\test_consumer_api.py" `
  "08_Tests\unit\snapshot\test_builders.py" `
  "08_Tests\unit\consumer\test_runtime.py"
if ($LASTEXITCODE -ne 0) { throw "Focused stock-ingestion regression suite failed." }

git status --short --branch
git rev-parse HEAD
git diff --check
```


## Checkpoint 15 — source-level follow-up risks after operator regression pass (2026-10-13)

### Operator verification received
- Operator ran `08_Tests\\unit\\quality\\test_realtime_quality.py`: **8 passed in 0.05s**.
- Operator ran the nine-file focused stock-ingestion regression group: **37 passed, 0 failed, 1 StarletteDeprecationWarning in 0.55s**.
- Operator reported `git status --short --branch` as clean on `test/stock-ingestion-runtime-20261013...origin/test/stock-ingestion-runtime-20261013`, HEAD `2b07b47ebba9f6ed49c95b94d5754497ef6fc19d`, and `git diff --check` produced no errors.
- These are operator-executed offline results. No new test process was launched from this source review.

### Additional source-level observations (not live failures)
1. **Degraded-event state advancement:** `ConsumerRuntime.ingest_event()` records quality/generation metadata before checking the gate; it blocks only when `gate_action == "BLOCK"`. Consequently `DEGRADED` events may reach LatestEventState/FeatureEngine and can advance stock snapshots. This matches the currently tested policy but should be an explicit product choice, not an accidental assumption.
2. **Empty Adapter cursor initialization:** `StockRealtimeEventStore.QueryAfter()` reports `latest_sequence = null` when its retained queue is empty, while `OpenApiStockConsumerBridge.initialize_cursor()` converts a missing/null latest sequence to cursor 0. This looks harmless for a fresh store starting at sequence 0, but needs a test for queue-empty-after-overflow/restart and retained sequence boundaries before we call cursor recovery proven.
3. **Replay policy and overflow marker:** on initial cursor setup, `replay_retained_events=False` starts at `latest_sequence` by design (skipping retained records); `overflow_detected` is calculated relative to `after_sequence` and the dropped boundary. The operational contract should explicitly state whether startup intentionally discards retained events and whether that should surface as a reset/continuity warning.
4. **Source verification cap:** the bridge deliberately sets `source_verification="PENDING_DIRECT_RUNTIME"`, so its events should remain `PARTIAL/DEGRADED` until separately verified. No production or OCX proof exists from the self-test.
5. **Integration boundary:** source confirms `run_consumer_api.py` constructs both futures and stock bridges for a newly launched Consumer process. This source change does not alter an already-running process; deploying it would require a separately approved operational plan, which is outside this checkpoint.

### Next offline tests to add before operational approval
- Empty event store: initialization with `latest_sequence=null`, then the first event arrives.
- Existing retained events with default no-replay mode: assert cursor starts at tip and diagnostics make the intentional skip visible.
- Retained events plus overflow: test `replay_retained_events=True`, `oldest_sequence`, `dropped_through_sequence`, first retained event, and persistent `RESET_REQUIRED`.
- Sequence gap: assert whether runtime snapshot generation is expected to advance under current DEGRADED contract; keep policy assertion explicit.
- Poison event/runtime exception: assert cursor remains unchanged and later sequences stay blocked until the explicit retry path.
- Adapter sequence identity: prove stock sequence is independent from futures sequence and stock queue overflow cannot be inferred from futures traffic.
- Keep common DQ policy unchanged until an explicit policy decision is recorded.

### Safety and backup state
- Feature branch remains separate from `main`; comparison at review time: **65 commits ahead, 0 behind**; merge base/main SHA `9e54f43635755af4313607a24f01db46265c1901`.
- Do not merge the branch as a whole: extract and review the stock-specific delta against an agreed checkpoint first.
- No GitHub Actions, PR write, `main` change, production capture, login/subscription, process restart, order, or execution setting change was performed.
- Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.


## Checkpoint 16 — additional synthetic cursor/continuity tests committed (2026-10-13)

- Added `08_Tests/unit/consumer/test_openapi_stock_bridge_continuity.py` on feature branch. Commit: `e6ca0b6476881666ef29218a509ac80f4334a8a8`.
- Four tests cover:
  1. empty event queue reports null latest/oldest, cursor initializes at 0, and first stock event sequence 1 is ingested;
  2. default startup deliberately begins at latest sequence and skips retained records;
  3. replay mode starts at oldest-1 when overflow is reported and preserves the `RESET_REQUIRED` marker on retained input;
  4. a visible sequence gap is marked `RESET_REQUIRED` and, under the current shared `DEGRADED` policy, the synthetic event advances the stock snapshot.
- These tests are committed but have not been run in the user's Windows environment. Do not claim they pass until the operator executes them locally.
- Deliberate policy choice: this checkpoint does not change common DQ or runtime semantics. The fourth test documents current behavior; if product policy chooses to freeze snapshots on continuity loss, change policy and test expectation in a separate reviewed commit.
- Suggested operator commands:
  ```powershell
  Set-Location "D:\\chatgpr\\AI-Kiwoom-Gateway"
  git pull --ff-only origin test/stock-ingestion-runtime-20261013
  $env:PYTHONPATH = "$PWD\\04_Core\\src"
  python -m pytest -q "08_Tests\\unit\\consumer\\test_openapi_stock_bridge_continuity.py"
  if ($LASTEXITCODE -ne 0) { throw "Stock continuity tests failed." }
  python -m pytest -q `
    "08_Tests\\unit\\consumer\\test_openapi_stock_bridge.py" `
    "08_Tests\\unit\\consumer\\test_openapi_stock_bridge_continuity.py" `
    "08_Tests\\unit\\consumer\\test_openapi_futures_bridge.py" `
    "08_Tests\\unit\\normalizer\\test_realtime_0b_normalizer.py" `
    "08_Tests\\unit\\normalizer\\test_realtime_0d_normalizer.py" `
    "08_Tests\\unit\\quality\\test_realtime_quality.py" `
    "08_Tests\\integration\\test_stock_runtime_ingestion.py" `
    "08_Tests\\integration\\test_consumer_api.py" `
    "08_Tests\\unit\\snapshot\\test_builders.py" `
    "08_Tests\\unit\\consumer\\test_runtime.py"
  if ($LASTEXITCODE -ne 0) { throw "Expanded stock-ingestion regression suite failed." }
  git status --short --branch
  git rev-parse HEAD
  git diff --check
  ```
- No live processes, login, subscriptions, production capture, Actions, PR, or main writes were performed. Keep execution disabled/read-only invariants.


## Checkpoint 17 — operator confirms expanded continuity regression suite (2026-10-13)

### Confirmed local Windows results
Operator pulled through commit `e4129df4e55fb864f11f08e4c9ee64cbece6653e` and executed:
- `test_openapi_stock_bridge_continuity.py`: **4 passed in 0.10s**.
- Expanded ten-file focused regression suite (stock bridge + continuity tests, futures bridge, 0B/0D normalizers, realtime quality, stock ingestion integration, Consumer API integration, snapshot builders, runtime): **41 passed, 0 failed, 1 StarletteDeprecationWarning in 0.58s**.
- Previously run quality-only module: **8 passed in 0.05s**.
- Previously run focused nine-file suite before adding continuity module: **37 passed, 0 failed, 1 StarletteDeprecationWarning in 0.55s**.
- Local `git status --short --branch`: clean, tracking `origin/test/stock-ingestion-runtime-20261013`.
- Local `git rev-parse HEAD`: `e4129df4e55fb864f11f08e4c9ee64cbece6653e`.
- Local `git diff --check`: no output/errors.
- These results were provided by the operator's PowerShell transcript; they were not run by the GitHub connector.

### Interpretation
- The four newly added synthetic continuity tests pass on the operator's Windows Python 3.13 environment.
- The expanded offline suite is green. The single warning is Starlette's deprecation notice for using `httpx` with `starlette.testclient`; it did not fail the tests.
- This does not validate a live Kiwoom OCX callback, login, market subscription, running Adapter/Consumer, or production deployment.
- A passing test now explicitly records current policy: a sequence-gap event may advance a snapshot while its quality is `PARTIAL/DEGRADED`. Do not change that policy silently; a product decision is required if continuity loss should freeze snapshots or hard-block ingestion.

### Next checkpoint
1. Decide the expected product behavior for snapshots after `RESET_REQUIRED` / `GAP_DETECTED`: current degraded visibility vs freeze/block until explicit reset.
2. If retaining current behavior, consider tests for persistent reset state across several contiguous events and explicit reset semantics; do not invent an automatic recovery rule.
3. Review the stock-only diff against the agreed base before considering any PR/merge; the branch has 68 commits ahead of `main`, so do not merge it wholesale.
4. Live OCX validation remains a separately approved future task. No Actions, PR write, main change, login/subscription, production restart, order, or execution setting change was performed. Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.


## Checkpoint 18 — next-policy review and verification boundary (2026-10-13)

### Current verified baseline
- Operator confirmed the new continuity tests: **4 passed in 0.10s**.
- Operator confirmed the expanded ten-file focused suite: **41 passed, 0 failed, 1 StarletteDeprecationWarning in 0.58s**.
- Operator reported clean local tree and HEAD `e4129df4e55fb864f8f0e4c9ee64cbece6653e` was not assumed; the exact reported SHA remains `e4129df4e55fb864f11f08e4c9ee64cbece6653e`. No local command was run by the GitHub connector.
- Latest docs-only backup after that local test run is tracked remotely in the next handoff commit; after pulling it, the operator should recheck local HEAD/tree before further local actions.

### Policy alternatives — no silent change made
A sequence gap or store overflow currently latches `RESET_REQUIRED`, but quality gate action remains `DEGRADED` for otherwise valid input. `ConsumerRuntime` therefore may update state/features/snapshot under this condition. The project owner must choose a policy explicitly:
- **A — Observable degraded operation:** continue updating snapshots but mark quality/degraded readiness and forbid any consumer that requires continuous features from treating them as fully valid.
- **B — Freeze snapshot/feature updates:** keep diagnostic quality/generation metadata visible but do not advance canonical stock snapshots or sequential features until an explicit reset/reseed succeeds.
- **C — Hard block ingestion:** the event cannot affect runtime state while continuity is broken, with an explicit mechanism to restore continuity.
These alternatives have different data contracts. Do not implement B or C by changing the shared 0B/0D DQ policy without checking other consumers. No option is selected by this checkpoint.

### Tests recommended once policy is selected
- Start from a valid trade + orderbook snapshot; inject a sequence gap; assert policy-specific snapshot generation, feature state, quality state, and bundle readiness.
- Feed further contiguous events while reset is latched; assert there is no implicit recovery.
- Exercise an explicit reset/reseed action (not yet implemented) and assert what evidence is required before continuity can return to `CONTIGUOUS`.
- Inject an adapter fetch interruption after overflow and ensure diagnostics persist until reset policy executes.
- Verify independent stock sequence semantics remain unaffected by futures traffic.

### Guardrails
- The feature branch comparison is 69 commits ahead of `main`, 0 behind; merge base/main was `9e54f43635755af4313607a24f01db46265c1901`.
- Keep the feature work isolated and perform a file-by-file diff review; do not merge the branch wholesale.
- No Actions, PR changes, `main` edits, live Adapter/Consumer restart, production login/subscription, market data capture, orders, or execution-setting change was performed.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 19 — readiness/quality cross-check and review boundaries (2026-10-13)

### Additional static-source findings
Reviewed the current branch copies of `consumer/runtime.py`, `consumer/readiness.py`, and `quality/realtime_common.py`.

1. `ConsumerRuntime.ingest_event()` persists the latest quality row and increments the per-symbol generation before checking `gate_action == "BLOCK"`. A BLOCK returns `False` and does not pass the event to LatestEventState / FeatureEngine or rebuild the canonical stock snapshot.
2. For an ACCEPT or DEGRADED report, the stock event proceeds to LatestEventState / FeatureEngine; if state accepts it, snapshot generation may advance. Therefore a `RESET_REQUIRED` quality report with `DEGRADED` is diagnostically visible but is not an ingestion freeze.
3. `evaluate_readiness()` checks continuity from the *feature snapshot* and turns `RESET_REQUIRED` / `GAP_DETECTED` into `HOLD`. That gives a meaningful separation: existing snapshot can remain readable while bundle readiness is HOLD. This does **not** prevent consumers from ignoring readiness and using the snapshot directly.
4. Current bridge latches `RESET_REQUIRED` after queue overflow or a sequence jump; subsequent contiguous sequence IDs do not prove the missing data was reconstructed. The bridge has `retry_blocked_event()` for a poison event only; that is not a continuity reset/reseed operation.
5. `_generation` increments even for a BLOCKed event; `_snapshot_generation` increments only when the relevant snapshot is actually rebuilt/published. Tests should assert both counters separately to preserve their differing semantics.

### Review interpretation
- Source inspection supports **A (continue snapshot updates under DEGRADED, while readiness remains HOLD)** as the current implementation's behavior; it does not establish that this is the desired product policy.
- Do not describe A as safe for every downstream consumer. A consumer must check bundle readiness/quality, or a future policy may freeze snapshot/features while retaining diagnostics.
- No shared 0B/0D quality evaluator, readiness algorithm, runtime ingestion logic, or snapshot contract was changed in this checkpoint.
- No tests were run from this connector. The previously reported local 41-test result remains the last operator-provided test execution evidence.

### Next safe offline checks
After the product owner confirms the policy, add unit/integration tests for:
- `RESET_REQUIRED + DEGRADED`: snapshot remains available, readiness reports `HOLD`, and consumer guidance is explicit (Policy A) OR the snapshot and feature generations remain fixed (Policy B/C).
- `BLOCK`: quality/generation diagnostics may update but LatestEventState, FeatureEngine, and snapshot generation do not advance.
- Further contiguous events do not clear the reset latch without a defined reset/reseed procedure.
- A future explicit reset must validate the recovery evidence and ensure readiness cannot become `READY` merely because a contiguous sequence resumed.

### Operational state
- Branch remains isolated: no PR creation/update/merge, no changes to `main`, no GitHub Actions.
- No local Windows test was run by this source-only audit; no Adapter/Consumer process or OCX runtime was touched.
- Safety flags remain required: `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 20 — regression-test matrix and API-consumer safety audit (2026-10-13)

### Branch state rechecked
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Work branch: `test/stock-ingestion-runtime-20261013`
- Compare against `main`: 71 commits ahead, 0 behind.
- Merge base reported by GitHub compare: `9e54f43635755af4313607a24f01db46265c1901`.
- Latest operator-provided offline suite remains 41 passed, 0 failed, 1 non-failing StarletteDeprecationWarning. This checkpoint does not claim a new test run.

### Additional read-only audit findings
- The current continuity unit tests cover empty-store start, the default start-at-tip policy, replay retaining the overflow marker, and the fact that a gap event can move a stock snapshot under current DEGRADED policy.
- The stock runtime integration tests cover API snapshot creation from synthetic trade/orderbook events and ensure a BLOCKed trade does not overwrite an existing snapshot.
- The readiness function returns `HOLD` when its feature continuity field is `RESET_REQUIRED` or `GAP_DETECTED`, and emits a reason such as `CONTINUITY_RESET_REQUIRED`.
- `quality_state()` selects the latest quality row for each event type, while the feature continuity value is obtained from the feature engine's orderbook feature snapshot. Therefore, a sequence gap first observed on a trade event must be explicitly tested against readiness: the gap status recorded on the trade row is not necessarily the feature snapshot's continuity status. Do not assume readiness HOLD is guaranteed for every gap shape without that test.
- The API snapshot endpoint and consumer bundle are distinct consumption surfaces. Direct snapshot readers may not automatically enforce bundle readiness. Consumer safety therefore needs both contract documentation and a test asserting exact endpoint/bundle behavior when continuity is reset-required.
- Existing test files and source were read through GitHub; no repository checkout, Windows PowerShell, pytest, runtime process, OCX, or market subscription was invoked during this review.

### Proposed isolated regression matrix (test cases only; no policy change)
1. Gap first occurs on a trade while no orderbook/feature snapshot exists: assert quality continuity, feature continuity, snapshot generation, and bundle readiness separately.
2. Gap occurs on an orderbook event after a valid feature baseline exists: assert feature continuity, snapshot generation, readiness state, and readiness reason.
3. Subsequent contiguous event(s) after a gap: continuity stays latched and readiness must not become READY merely because sequence IDs look contiguous.
4. BLOCKed event after an existing snapshot: the snapshot payload and snapshot generation remain unchanged; quality row/generation diagnostics may advance according to existing contract.
5. HTTP surface parity: compare `/v1/stocks/{symbol}/snapshot`, quality state, and bundle readiness under `RESET_REQUIRED`; establish what a client can observe and whether the contract warns that snapshot availability does not equal readiness.
6. Replay mode after overflow with one or more retained events: no invented continuity restoration; all accepted events maintain diagnostics until an explicit reset/reseed contract exists.
7. Keep existing futures and shared quality behavior unchanged unless a separately reviewed cross-consumer change is approved.

### Gate for implementation
- These tests can be implemented without selecting a new freeze/block policy if they first codify the current observed semantics.
- Any test requiring the trade-gap scenario to force readiness `HOLD` may expose a policy/implementation mismatch. If so, record the mismatch and do not change runtime or shared quality code implicitly.
- Until an explicit decision exists, no automatic reset/reseed API, frozen snapshot behavior, new hard gate, or downstream schema change is authorized by this checkpoint.

### Safety
- No code or runtime behavior was changed in this checkpoint; only this handoff document is updated.
- No PR action, `main` change, Actions run, login/subscription, process restart, order, or execution setting change.
- Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.


## Checkpoint 21 — feature reset propagation audit (2026-10-13)

### Newly verified source-level finding
Reviewed `features/engine.py`, `state/latest_events.py`, `consumer/runtime.py`, and the stock continuity tests.

- `FeatureEngine.ingest()` calls `reset_sequential()` and returns immediately when the incoming event carries `RESET_REQUIRED` or `GAP_DETECTED`. The reset marks the symbol's feature continuity as `RESET_REQUIRED` and clears sequential accumulators / prior top-of-book and futures references.
- `ConsumerRuntime.ingest_event()` calls `LatestEventState.ingest(event)` before `FeatureEngine.ingest(event)`. A gap event is therefore stored as the latest event if its per-event-type lineage sequence passes the monotonic check; feature state is then reset; a snapshot may still be rebuilt using the latest state and published.
- `LatestEventState` monotonic protection is per event type + symbol, not one global stock sequence stream. This is consistent with multiple event types having separate lineage sequences, but should not be confused with the stock Adapter bridge's single cursor sequence.
- For a gap first seen on a trade event, the trade quality row can show `RESET_REQUIRED`; the feature engine also marks continuity `RESET_REQUIRED` via that event. However, the feature snapshot returned by the engine is assembled by `ConsumerRuntime.feature_snapshot()` using the *latest orderbook event* from LatestEventState. Readiness obtains continuity from this returned feature snapshot, whose continuity comes from the shared per-symbol FeatureEngine state. The exact effect should still be asserted in a focused runtime test; no test was executed by the connector.
- A later incoming event with `CONTIGUOUS` may set the feature state back to `CONTIGUOUS` in the current implementation. Because the bridge itself keeps the status latched at `RESET_REQUIRED`, events coming through the bridge should continue carrying RESET_REQUIRED; however, a different producer or a test fixture that sends CONTIGUOUS directly could clear it. The bridge and engine enforce different layers of the rule.

### Risk / non-change
The source makes the key gap visible to the feature engine, but there is no explicit recovery-evidence object or reset/reseed method in this feature path. Avoid implementing automatic recovery or freezing snapshots without a decision and cross-consumer review. The behavior noted here is static source analysis, not runtime proof.

### Proposed additional tests
1. Send a valid stock event followed by a sequence-gap trade with `RESET_REQUIRED`; assert feature sequential state resets and bundle readiness is `HOLD`.
2. Follow with an event falsely labeled `CONTIGUOUS` directly at runtime; document whether the engine clears its latch, and decide whether the bridge-only latch is sufficient for all public callers.
3. Feed two more events after the gap through a bridge mock; verify bridge continuity remains `RESET_REQUIRED` on each normalized event until an explicit recovery contract exists.
4. Validate that a blocked event with `RESET_REQUIRED` does not reset the FeatureEngine, since BLOCK returns before state/feature ingestion; quality diagnostics are still updated. This behavior should be an explicit product choice.
5. Test trade and orderbook events separately because readiness continuity is per-symbol feature state but last-quality rows are kept per event type.

### Scope
This checkpoint is documentation-only. The 41-test result remains the last operator-provided executed suite; no new test run, code edit, PR write, main change, Actions run, process operation, login, subscription, order or execution-setting change was performed.


## Checkpoint 22 — explicit continuity latch semantics and recovery test criteria (2026-10-13)

### Source audit refinement
- `FeatureEngine.ingest()` resets sequential accumulators when the event itself reports `RESET_REQUIRED` or `GAP_DETECTED`, and returns immediately without consuming that event into the sequential feature calculations.
- For any later event that reports `CONTIGUOUS` and passes the feature gate, the current engine sets `SymbolFeatureState.continuity_status = "CONTIGUOUS"`. This is a source-level conditional, not proof that the required missing events were recovered.
- The stock bridge separately keeps `continuity_status = "RESET_REQUIRED"` latched after a gap/overflow, so stock bridge-originated events should continue carrying that status. But the feature engine is also called by the shared ConsumerRuntime and can accept canonical events from other producers/tests. The latch therefore relies partly on producer contract, not solely on the engine.
- When `gate_action == "BLOCK"`, `ConsumerRuntime.ingest_event()` records quality/generation diagnostics and returns before calling LatestEventState or FeatureEngine. A BLOCKed event carrying RESET_REQUIRED does not itself trigger sequential feature reset. This is a potential semantic choice that must be explicitly tested/documented, not silently altered.
- `LatestEventState` compares `store_sequence` independently for each `(event_type, symbol)`; the bridge cursor is a separate adapter-wide stock event sequence. These counters should not be conflated in assertions.

### Recommended test expectations (policy-neutral first)
1. Feature engine direct test: seed trade imbalance and previous top-of-book, ingest a RESET_REQUIRED event, verify sequential accumulators/references reset and continuity is RESET_REQUIRED.
2. Feature engine direct test: after step 1, feed a canonical event marked CONTIGUOUS and assert current behavior. Mark the case as an explicit recovery-policy decision point; do not blindly freeze this behavior unless the contract is approved.
3. Runtime blocked gap: with a valid feature baseline, send a BLOCKed RESET_REQUIRED event. Verify quality row and generation counters, then verify feature state did not reset. Document whether this matches the intended gate semantics.
4. Bridge-origin test: send a sequence gap, then return multiple contiguous Adapter sequences with no overflow. Verify all emitted normalized events retain RESET_REQUIRED and readiness cannot become READY from sequence continuity alone.
5. Snapshot/readiness split: verify snapshot may stay available or update while bundle readiness is HOLD; test that no consumer contract equates HTTP 200 / snapshot presence with readiness.
6. Counter assertions: `generation` counts ingestion attempts that reached the runtime's known-event path, while `snapshot_generation` increases only when a snapshot is built and stored. BLOCK may increment the former but not the latter.

### Implementation gate
- Tests 1, 3, 5, and 6 can characterize current code without changing policy.
- Tests 2 and 4 identify whether an explicit recovery API/state machine is necessary. Do not implement auto-reset/reseed until recovery evidence is defined and reviewed.
- Do not change shared quality policy, Runtime, FeatureEngine, HTTP responses, or snapshot contracts as part of this docs checkpoint.

### Evidence classification
- Static source audit only; this connector did not execute pytest or local tools.
- Last operator-provided test evidence remains the focused ten-file suite: 41 passed, 0 failed, 1 StarletteDeprecationWarning.
- No code edits, PR edits, main branch change, Actions execution, production process operation, login, market subscription, or order/execution change.
- Safety flags required to remain `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 23 — added isolated FeatureEngine continuity characterization tests (2026-10-13)

### Change
- Added `08_Tests/unit/features/test_continuity_reset_contract.py` on the isolated stock-ingestion feature branch.
- The new test file characterizes current behavior only; it makes no runtime or shared-quality changes:
  1. `RESET_REQUIRED` clears sequential trade imbalance and previous top-of-book/OFI baseline.
  2. A later canonical event marked `CONTIGUOUS` currently clears the engine's reset latch; the test explicitly labels this as a policy-review case rather than endorsing it.
  3. A BLOCK event handled by ConsumerRuntime does not reach FeatureEngine; the third case is a narrow engine-state assertion documenting the no-call behavior. Runtime-level BLOCK sequencing remains a separate follow-up test.
- New file commit confirmed remotely: `af549d19b630dca7ef5a850a75bff2464ea4da0d`; file blob verified after creation as `cb115a5dbe984d061161562b06f374e571f43600`.

### Validation status
- GitHub source was re-read after commit and the test file content is present.
- The GitHub connector cannot execute the local pytest suite. These three tests have **not** been run in this environment; do not claim they pass.
- The previously operator-reported ten-file suite (41 passed, 0 failed, 1 StarletteDeprecationWarning) predates this new test file.
- Next local command on Windows after syncing the latest branch:
  `python -m pytest -q "08_Tests\\unit\\features\\test_continuity_reset_contract.py"`
  followed by the previous ten-file focused suite.

### Cautions / next review
- The third test is intentionally a lightweight characterization of the contract that ConsumerRuntime blocks before calling FeatureEngine; add a direct Runtime test to assert it with a BLOCKed `RESET_REQUIRED` event and check quality/generation/snapshot behavior.
- If the current automatic latch-clear behavior is not desired, do not revise the expected test result alone. Define recovery evidence/state-machine semantics first, then change code and tests together.
- No GitHub Actions, PR changes, `main` changes, live process operations, OCX login, market subscription, orders, or execution-setting updates.
- Safety constraints remain `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 24 — operator test evidence and Runtime BLOCK continuity regression (2026-10-13)

### Operator-provided Windows validation evidence
The operator supplied a PowerShell transcript showing:
- `test_openapi_stock_bridge_continuity.py`: **4 passed in 0.10s**.
- Ten-file focused regression suite: **41 passed, 0 failed, 1 non-failing StarletteDeprecationWarning in 0.58s**.
- `test_continuity_reset_contract.py`: **3 passed in 0.04s**.
- Working tree was clean at local HEAD `e4129df4e55fb864f11f08e4c9ee64cbece6653e` before pulling docs/tests commit `29ad991ea812469b3f900f517cd6e886f36f1bf2`.
- After that pull, the local branch advanced to the commit containing the 3 new FeatureEngine tests. The user ran those tests successfully. No later local status/HEAD check was supplied after that final pull/test.

### Additional regression test committed
- Updated `08_Tests/integration/test_stock_runtime_ingestion.py` to let the synthetic stock trade helper carry a chosen continuity status.
- Added `test_blocked_reset_required_trade_updates_diagnostics_not_feature_or_snapshot`.
- The test asserts a BLOCK + RESET_REQUIRED trade updates the quality diagnostic and runtime ingestion generation, while the existing stock snapshot, feature snapshot, and snapshot generation remain unchanged.
- The new integration test commit is `12a320f8f41867966765af51a39d2dd91eb2d743`; the file was re-fetched from GitHub and its contents verified.
- **The new integration test has not yet been run locally**. It is not covered by the operator's 41-test or 3-test results above.

### Immediate local validation command
After pulling the newest branch commit, run:
```powershell
$env:PYTHONPATH = "$PWD\04_Core\src"
python -m pytest -q "08_Tests\integration\test_stock_runtime_ingestion.py"
python -m pytest -q "08_Tests\unit\features\test_continuity_reset_contract.py" "08_Tests\unit\consumer\test_openapi_stock_bridge_continuity.py"
```
Then re-run the focused ten-file suite if the targeted tests pass.

### Scope / safety
- This checkpoint documents operator-supplied test evidence and the new isolated regression test; no test was executed by the GitHub connector.
- No `main` or PR change, no Actions run, no live Adapter/Consumer operation, no OCX login/subscription, no order or execution setting change.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 25 — ConsumerRuntime continuity characterization test (2026-10-13)

### Change committed
- Added `08_Tests/integration/test_runtime_continuity_policy.py` in commit `195b4840e7177805d2246cf51f6bc8277356603e`.
- The two offline synthetic tests characterize, without changing production policy:
  1. ConsumerRuntime accepts a RESET_REQUIRED event under an ACCEPT gate, resets sequential features, and current behavior allows a following CONTIGUOUS event to clear the FeatureEngine continuity latch.
  2. A BLOCK + RESET_REQUIRED event records quality and increments ingestion generation but does not mutate the current stock snapshot, feature snapshot, or snapshot generation.
- Test file was re-fetched from GitHub after commit; SHA: `f8ee17183a6ca167f229b32bdfde0e3532b72f95`.

### Validation status
- The GitHub connector did not execute pytest. The new two-test file is **pending operator local execution**.
- Most recent operator-supplied local results before this commit: stock runtime integration file **3 passed, 1 StarletteDeprecationWarning**; feature continuity + stock bridge continuity files **7 passed**; `git diff --check` clean and worktree clean at `884726a2b638acf0e154fdeca932e60cd65066f3`.
- No local test result for commit `195b4840e7177805d2246cf51f6bc8277356603e` is claimed here.

### Review notes / next actions
- The test locks down current behavior for observation, not a final design endorsement. The system currently has no separate explicit recovery authorization/evidence in FeatureEngine: a subsequent accepted event marked CONTIGUOUS can clear the feature-engine latch even after RESET_REQUIRED. The bridge's own status latch remains RESET_REQUIRED, but direct producers or future callers can submit different continuity metadata.
- Decide a versioned recovery contract before changing implementation. Candidate evidence may include an explicit operator reset/reseed action or verified full-state reconstruction; sequence contiguity alone should not silently be treated as recovery without a reviewed policy.
- Next local gate: fetch latest feature branch, then run the new file and adjacent continuity/regression tests. Keep test-only changes isolated; do not enable production capture or change shared runtime/quality contracts without review.

### Safety
- Feature branch only; no `main`, PR, or workflow changes.
- No GitHub Actions, live Adapter/Consumer process operation, Kiwoom login/subscription, production capture, orders, or execution-setting changes.
- Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.


## Checkpoint 26 — local run gate after runtime characterization (2026-10-13)

### Current remote state
- Latest feature branch commit after this handoff update: `0bfebcb47f21f2782e09ea106f0dc95ec243a9b2`.
- The branch currently compares to `main` as **80 commits ahead, 0 behind** (base observed: `9e54f43635755af4313607a24f01db46265c1901`). This is an isolated comparison result, not a merge recommendation.
- New test file: `08_Tests/integration/test_runtime_continuity_policy.py`; commit `195b4840e7177805d2246cf51f6bc8277356603e`; its presence and content were re-verified remotely.

### Offline review observations
- The latest-event state protects a monotonic sequence independently by event type and symbol.
- The stock snapshot builder permits partial state from either a trade or book event; HTTP snapshot presence therefore does not establish continuity/readiness.
- The adapter stock extractor writes `SourceVerification=VERIFIED_DIRECT_FID_REGISTRY`, while the stock bridge's quality evaluator currently forces `PENDING_DIRECT_RUNTIME`. The bridge path is still held at PARTIAL/DEGRADED; it must not be called direct-runtime verified based on raw extractor metadata.
- The current stock FID audit marks extra trade FIDs 9081, 1030, 1031, and 1314–1316 for confirmation against the installed KOA Studio real-time type registry. Core trade and 10-level orderbook mappings are matched to the official manual, but native values/sign semantics for the new OCX route remain unverified.
- A remaining policy issue is intentionally left unchanged: bridge continuity stays latched at RESET_REQUIRED, but FeatureEngine can clear its own state if a later accepted input is labelled CONTIGUOUS. An approved recovery/reseed contract is needed before changing this behavior.

### Exact local validation command
Run after pulling the branch to `0bfebcb47f21f2782e09ea106f0dc95ec243a9b2` or later:

```powershell
Set-Location "D:\\chatgpr\\AI-Kiwoom-Gateway"
git pull --ff-only origin test/stock-ingestion-runtime-20261013
if ($LASTEXITCODE -ne 0) { throw "Git pull failed." }

$env:PYTHONPATH = "$PWD\\04_Core\\src"
python -m pytest -q "08_Tests\\integration\\test_runtime_continuity_policy.py"
if ($LASTEXITCODE -ne 0) { throw "Runtime continuity policy tests failed." }

python -m pytest -q `
  "08_Tests\\integration\\test_stock_runtime_ingestion.py" `
  "08_Tests\\unit\\features\\test_continuity_reset_contract.py" `
  "08_Tests\\unit\\consumer\\test_openapi_stock_bridge_continuity.py"
if ($LASTEXITCODE -ne 0) { throw "Stock continuity regression suite failed." }

git diff --check
git status --short --branch
git rev-parse HEAD
```

- This is offline synthetic testing. Do not use `--login` or `--stock-symbols`; do not restart the existing Adapter/Consumer.
- The GitHub connector has not run pytest, MSBuild, the Adapter self-test, or any live test for this checkpoint. New tests remain pending local execution.

### Safety and scope
- No source/runtime behavior was changed in Checkpoints 25–26; only one synthetic test file and handoff documentation were added.
- No Actions, PR changes, main update, process restart, production capture, OCX login/subscription, order, or execution-setting modification.
- Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.


## Checkpoint 27 — operator validation result and next-chat handoff (2026-10-13)

### Latest operator-run result
The operator pulled the feature branch to local HEAD `9de61995c38c89b63450aa70fd1ee14aa596d066` and supplied the following Windows PowerShell test transcript:

- `08_Tests/integration/test_runtime_continuity_policy.py`: **2 failed** in 0.25s.
- Both failures happen on the first accepted synthetic `TRADE_PRINT` event inside `build_stock_snapshot()`, at `snapshot_time = max(x["received_at"] ...)`, with `KeyError: 'received_at'`.
- Inspection of the new test's `_trade()` fixture shows it omits both `received_at` and `source_time`, while stock runtime fixtures in `08_Tests/integration/test_stock_runtime_ingestion.py` include these timestamp fields.
- This is currently a test-fixture contract mismatch. It does **not** demonstrate a production runtime/continuity-policy defect, because the tests fail before their continuity assertions execute.
- Adjacent regression suite:
  `test_stock_runtime_ingestion.py`,
  `test_continuity_reset_contract.py`,
  `test_openapi_stock_bridge_continuity.py`: **10 passed, 1 StarletteDeprecationWarning in 0.45s**.
- `git diff --check` was clean; `git status --short --branch` showed a clean worktree tracking `origin/test/stock-ingestion-runtime-20261013`.
- Locally reported HEAD: `9de61995c38c89b63450aa70fd1ee14aa596d066`.

### Immediate next action
1. Update only the synthetic `_trade()` helper in `08_Tests/integration/test_runtime_continuity_policy.py` with valid timestamp values, following the existing stock test fixture contract:
   - `source_time: "2026-09-24T16:52:08+09:00"`
   - `received_at: "2026-09-24T16:52:09+09:00"`
2. Commit this test-only fixture correction to this feature branch; do not modify `ConsumerRuntime`, `build_stock_snapshot()`, the continuity assertions, quality policy, or production settings unless subsequent test evidence reveals an independent defect.
3. Have the operator pull and rerun the new two-test file, then rerun the adjacent 10-test regression command. Record exact output and final HEAD here.
4. Keep the unresolved design question separate: the current FeatureEngine allows a later accepted event labelled `CONTIGUOUS` to clear its latch after `RESET_REQUIRED`. Do not convert this characterization test into a policy fix without an approved recovery/reseed contract.

### New-chat starting context
- Repo: `cje2142/AI-Kiwoom-Gateway`
- Branch: `test/stock-ingestion-runtime-20261013`
- Local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`
- Last operator-reported local HEAD: `9de61995c38c89b63450aa70fd1ee14aa596d066`
- Handoff file: `01_Docs/KIWOOM_GATEWAY_STOCK_INGESTION_HANDOFF_2026-10-13.md`
- New test: `08_Tests/integration/test_runtime_continuity_policy.py`
- Last validation: new test **2 failed due to missing fixture timestamps**; adjacent tests **10 passed**; `git diff --check` clean; local working tree clean.
- The fix should remain a test-only change, then be committed and revalidated.

### Safety invariants carried forward
- Do not use GitHub Actions (usage exhausted).
- Do not change, merge, or force-push `main`; do not edit PR state.
- Do not restart/stop/modify live Adapter/Consumer processes.
- No Kiwoom login, market subscription, production capture, or orders.
- Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.
- Clearly distinguish remote source review from operator-executed local tests; the GitHub connector did not run pytest or Windows builds.


## Checkpoint 28 — continuity test fixture timestamp correction (2026-10-13)

### Source change
- Branch: `test/stock-ingestion-runtime-20261013`.
- Latest inspected pre-change checkpoint: operator-reported local HEAD `9de61995c38c89b63450aa70fd1ee14aa596d066`; the existing continuity test file blob was `f8ee17183a6ca167f229b32bdfde0e3532b72f95`.
- Updated only `_trade()` in `08_Tests/integration/test_runtime_continuity_policy.py` to add `source_time: "2026-09-24T16:52:08+09:00"` and `received_at: "2026-09-24T16:52:09+09:00"`, matching the timestamp contract used by `test_stock_runtime_ingestion.py`.
- Test-only commit created on the feature branch: `f5c3f9f97a25215734afba398e4d7560e95735d5` (`test: add timestamps to continuity trade fixture`). New test-file blob: `c2023da70b23fdb33fbf3607d5148777a82dde0f`.

### Validation status
- GitHub source read/write verified the two timestamp fields are present in `_trade()`.
- Pytest has **not** been run by the GitHub connector. The two-test continuity file and adjacent regression suite remain pending local/offline execution; do not report them as passing based on this source edit.
- Run locally after syncing this feature branch, with the repository source path configured as previously documented:
  ```powershell
  $env:PYTHONPATH = "$PWD\04_Core\src"
  python -m pytest -q "08_Tests\integration\test_runtime_continuity_policy.py"
  if ($LASTEXITCODE -ne 0) { throw "Runtime continuity policy tests failed." }
  python -m pytest -q `
    "08_Tests\integration\test_stock_runtime_ingestion.py" `
    "08_Tests\unit\features\test_continuity_reset_contract.py" `
    "08_Tests\unit\consumer\test_openapi_stock_bridge_continuity.py"
  if ($LASTEXITCODE -ne 0) { throw "Adjacent continuity regression tests failed." }
  git diff --check
  git status --short --branch
  git rev-parse HEAD
  ```
- Also rerun the previously defined focused ten-file regression suite if the targeted commands pass, and append the exact test counts/output and final HEAD here.

### Scope and safety
- No operational continuity policy, ConsumerRuntime, snapshot builder, quality policy, or production setting was changed.
- No GitHub Actions, `main` change/merge, live Adapter/Consumer restart, Kiwoom login/subscription/capture, or order execution was performed.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.



## Checkpoint 29 — operator local validation after fixture correction (2026-10-13)

### Operator-supplied PowerShell results
- `git pull --ff-only origin test/stock-ingestion-runtime-20261013` succeeded and fast-forwarded from `9de6199` to `c2fa18566704d0a6430ae33cbf4426688582c3f7`.
- With session-only `PYTHONPATH="$PWD\04_Core\src"`, `python -m pytest -q "08_Tests\integration\test_runtime_continuity_policy.py"`: **2 passed in 0.05s**.
- Adjacent regression command covering `test_stock_runtime_ingestion.py`, `test_continuity_reset_contract.py`, and `test_openapi_stock_bridge_continuity.py`: **10 passed, 0 failed, 1 StarletteDeprecationWarning in 0.45s**.
- `git diff --check` completed without output/errors.
- `git status --short --branch` reported a clean worktree tracking `origin/test/stock-ingestion-runtime-20261013`.
- Exact local HEAD: `c2fa18566704d0a6430ae33cbf4426688582c3f7`.

### Interpretation / remaining validation
- The fixture correction resolves the previously reported missing-`received_at` failure: both runtime continuity characterization tests now pass locally.
- The adjacent 10-test continuity regression set also passes. The warning is a non-failing Starlette/httpx TestClient deprecation warning.
- The broader previously defined focused ten-file regression suite has **not** been rerun in this checkpoint; do not describe it as verified by these results. Run it before treating this validation cycle as complete if requested/required.
- These are operator-supplied local offline test results; no tests were executed by the GitHub connector.

### Safety / scope
- No operational continuity policy, ConsumerRuntime, snapshot builder, quality policy, or production setting was changed for this fix.
- No GitHub Actions, `main` change/merge, live Adapter/Consumer restart, Kiwoom login/subscription/capture, or order execution occurred.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.

## Checkpoint 30 — empty-overflow and poison-event cursor tests added (2026-10-13)

### Test-only change
- Added two offline synthetic tests to `08_Tests/unit/consumer/test_openapi_stock_bridge_continuity.py`:
  1. `test_overflow_with_empty_poll_latches_reset_without_fabricating_event`: when the Adapter reports overflow but no events remain, the bridge retains `RESET_REQUIRED`, does not move its cursor, does not fabricate a market event, and leaves stock runtime state empty.
  2. `test_poison_event_blocks_cursor_and_later_events_until_explicit_retry`: an unsupported raw real-type blocks at sequence 1; a later response cannot skip it while blocked; after explicit retry release and a valid response, sequences 1 and 2 are ingested.
- Commit: `f4bad1db74dc101309650d064414f42bc10d9ff5` (`test: cover empty overflow and poison event recovery`).
- New test-file blob: `1fe74b2397170127ce5ff49da1c6093509148d9c`.
- The source implementation was not changed. These tests encode the existing fail-closed cursor and overflow diagnostic behavior.

### Validation status and next local gate
- The GitHub connector can read/write source but does not execute pytest. The two new tests are **not yet locally verified**.
- First sync the feature branch and run the continuity tests:
  ```powershell
  Set-Location "D:\\chatgpr\\AI-Kiwoom-Gateway"
  git pull --ff-only origin test/stock-ingestion-runtime-20261013
  if ($LASTEXITCODE -ne 0) { throw "Git pull failed." }
  $env:PYTHONPATH = "$PWD\\04_Core\\src"
  python -m pytest -q "08_Tests\\unit\\consumer\\test_openapi_stock_bridge_continuity.py"
  if ($LASTEXITCODE -ne 0) { throw "Stock bridge continuity tests failed." }
  ```
- If that passes, run the expanded 12-file offline regression set (the previous ten-file set plus the two newer continuity-contract files):
  ```powershell
  python -m pytest -q `
    "08_Tests\\unit\\consumer\\test_openapi_stock_bridge.py" `
    "08_Tests\\unit\\consumer\\test_openapi_stock_bridge_continuity.py" `
    "08_Tests\\unit\\consumer\\test_openapi_futures_bridge.py" `
    "08_Tests\\unit\\normalizer\\test_realtime_0b_normalizer.py" `
    "08_Tests\\unit\\normalizer\\test_realtime_0d_normalizer.py" `
    "08_Tests\\unit\\quality\\test_realtime_quality.py" `
    "08_Tests\\integration\\test_stock_runtime_ingestion.py" `
    "08_Tests\\integration\\test_consumer_api.py" `
    "08_Tests\\unit\\snapshot\\test_builders.py" `
    "08_Tests\\unit\\consumer\\test_runtime.py" `
    "08_Tests\\unit\\features\\test_continuity_reset_contract.py" `
    "08_Tests\\integration\\test_runtime_continuity_policy.py"
  if ($LASTEXITCODE -ne 0) { throw "Expanded continuity regression suite failed." }
  git diff --check
  git status --short --branch
  git rev-parse HEAD
  ```
- Report exact local output and HEAD before claiming the new tests pass. No GitHub Actions were run.

### Remaining design/policy issues (unchanged)
- The FeatureEngine can currently clear its own reset latch on a later accepted event labelled `CONTIGUOUS`; the bridge's own latch remains reset-required. Do not change this behavior without an approved recovery/reseed contract.
- Under current shared quality policy, `DEGRADED` continuity-loss events may still advance snapshots. This remains an explicit policy decision, not changed by these tests.
- Keep startup default `replay_retained_events=False` until replay semantics are separately approved.
- Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`. No Actions, `main` update/merge, PR mutation, live process operation, Kiwoom login/subscription/capture, or orders.

## Checkpoint 31 — operator confirms expanded continuity regression suite (2026-10-13)

### Operator-supplied Windows PowerShell evidence
After `git pull --ff-only origin test/stock-ingestion-runtime-20261013` fast-forwarded local `c2fa185` to `92e28febd35a51eed2f948b5b681d1f2bb238b0d`, the operator ran the following with session-only `PYTHONPATH="$PWD\\04_Core\\src"`:

- `08_Tests/unit/consumer/test_openapi_stock_bridge_continuity.py`: **6 passed in 0.12s**.
- Expanded 12-file focused regression suite (stock bridge, stock bridge continuity, futures bridge, 0B/0D normalizers, realtime quality, stock runtime ingestion, Consumer API, snapshot builders, runtime, FeatureEngine continuity reset contract, and ConsumerRuntime continuity policy): **49 passed, 0 failed, 1 non-failing StarletteDeprecationWarning in 0.61s**.
- `git diff --check`: clean; no output/errors.
- `git status --short --branch`: clean worktree, tracking `origin/test/stock-ingestion-runtime-20261013`.
- Exact local HEAD: `92e28febd35a51eed2f948b5b681d1f2bb238b0d`.

These are operator-executed offline tests; the GitHub connector did not run pytest. The warning is from Starlette's deprecation of using `httpx` with `starlette.testclient.TestClient`; it did not fail the tests.

### Interpretation
- Both newly added tests for empty-overflow latching and poison-event cursor blocking/retry are included in the six passing continuity tests.
- The broader 12-file focused suite is now locally verified at 49 passed. This supersedes the older 41-test evidence for the focused regression group.
- This establishes offline synthetic/source regression coverage only. It does not verify live Adapter/Consumer operation, live Kiwoom data, native FID behavior on an active OCX session, or production readiness.

### Next tasks — offline-first
1. Keep the implementation branch isolated and preserve all safety invariants.
2. Review and decide the continuity recovery contract: FeatureEngine currently can clear its reset latch when a later accepted canonical event is marked `CONTIGUOUS`, even though the stock bridge keeps its own `RESET_REQUIRED` latch. Do not change behavior until explicit recovery/reseed evidence is defined.
3. Decide whether snapshots are intentionally allowed to advance under `DEGRADED` quality after continuity loss. Current tests characterize that behavior; no policy change is implied by the passing tests.
4. Review the Windows Adapter stock FID registry against the installed KOA Studio/official runtime reference before any live validation. The additional FIDs noted in earlier checkpoints remain unverified.
5. Only after the above design/review gates, prepare a separate, explicitly approved operational validation plan. Do not launch live subscriptions or restart the shared Adapter/Consumer as part of this offline checkpoint.

### Safety confirmation
- No GitHub Actions run; no `main` change/merge or PR mutation.
- No Adapter/Consumer process operation, Kiwoom login, market subscription/capture, orders, or execution-setting change.
- Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.



## Checkpoint 32 — continuity policy source review and proposal backup (2026-10-13)

### Source review performed
- Reviewed `consumer/openapi_stock_bridge.py`, `quality/realtime_common.py`, `consumer/runtime.py`, `features/engine.py`, and the existing continuity characterization tests on `test/stock-ingestion-runtime-20261013`.
- Confirmed bridge overflow/gap handling latches `RESET_REQUIRED`; an overflow with no events keeps the latch and does not synthesize an event.
- Confirmed quality evaluation classifies a continuity warning as `DEGRADED` when other requirements pass and direct-runtime verification is pending. `ConsumerRuntime` blocks snapshot advancement only for `BLOCK`, so a `DEGRADED` event can still advance latest state/snapshot generation.
- Confirmed `FeatureEngine` resets sequential state on `RESET_REQUIRED`/`GAP_DETECTED`, but can clear its own latch on a later `CONTIGUOUS` canonical event. The stock bridge currently keeps its reset latch, so ordinary bridge events continue to be marked `RESET_REQUIRED`; standalone FeatureEngine tests are characterization, not evidence of safe bridge recovery.
- Confirmed official-manual FID review is source-level only; extra trade FIDs still need checking against the installed KOA Studio registry. No live callback evidence was generated.

### Documentation backup
- Added `01_Docs/KIWOOM_GATEWAY_STOCK_CONTINUITY_POLICY_PROPOSAL_2026-10-13.md`.
- Commit: `bec321506225b0a7f3e22ac9b769902d29f04c6b` (`docs: propose stock continuity recovery policy`).
- Proposal recommends an explicit, auditable recovery/reseed barrier before clearing sequential-feature reset and separating latest-observation visibility from continuity-safe derived state. These are recommendations only; **no policy was approved and no implementation changed**.
- The proposal defines options, acceptance criteria, offline tests required, and safety boundaries. It preserves the frozen canonical v0.1 contract.

### Current state and validation limits
- Latest operator-provided offline test evidence remains: focused 12-file suite **49 passed, 0 failed, 1 non-failing StarletteDeprecationWarning**, at local code HEAD `92e28febd35a51eed2f948b5b681d1f2bb238b0d`.
- The documentation commit above is newer than that tested local HEAD; it changes documentation only. Pull the feature branch before any subsequent local work.
- GitHub connector reviewed/committed source and documentation only; it did not run pytest or Windows builds. No new test result is claimed for this checkpoint.

### Next steps
1. Review the new proposal and approve/revise Decision A (reset recovery barrier) and Decision B (degraded snapshot semantics). Do not implement either policy until approved.
2. On the Windows PC, inspect the installed KOA Studio real-time field registry for additional trade FIDs `9081`, `1030`, `1031`, `1314`, `1315`, and `1316`; record exact real type/field labels and installed API context without logging in or subscribing.
3. After pulling the branch, rerun the focused 12-file offline test suite if any source code changes are later approved; report exact output, `git diff --check`, clean status, and HEAD.
4. Only after the design decisions and local source/build gates, prepare a separately approved operational validation plan.

### Safety confirmation
- No GitHub Actions, `main` change/merge, or PR mutation.
- No live Adapter/Consumer process operation, Kiwoom login/subscription/capture, or order execution.
- `read_only=true`, `execution_enabled=false`, `orders_authorized=false` remain unchanged.


## Checkpoint 33 — verified 49-test result and local-path access boundary (2026-10-13)

### Latest operator-supplied local validation
- Local repository root is `D:\\chatgpr\\AI-Kiwoom-Gateway`.
- Active branch: `test/stock-ingestion-runtime-20261013`.
- Operator synced with `git pull --ff-only origin test/stock-ingestion-runtime-20261013`; working tree was clean.
- Exact local HEAD: `8bd3c54c3032de345c4fe0eb68da3838d0eab5ed`.
- Expanded 12-file focused offline regression suite: **49 passed, 0 failed, 1 non-failing StarletteDeprecationWarning in 0.61s**.
- `git diff --check`: clean.
- The synced commit from `92e28fe` to `8bd3c54` is documentation-only; no source behavior changed since the preceding 49-pass code test. This still constitutes operator-run offline synthetic regression evidence only, not live OCX/market validation.
- Warning is the existing Starlette/httpx TestClient deprecation warning. No dependency change is requested or implied.

### Mandatory local filesystem boundary — added at operator request
**For all future work on AI-Kiwoom-Gateway, the only authorized local project path is `D:\\chatgpr\\AI-Kiwoom-Gateway`.**
- Read, inspect, create, modify, test, build, or back up project files only within that exact repository root and its descendants.
- Do not read from, write to, search, compare, copy from, or create project artifacts under any other local path without the operator's explicit prior permission.
- Do not use old temporary checkouts, sibling clones, other project directories, `%TEMP%` build roots, or other paths as alternate workspaces unless the operator explicitly authorizes that specific path. This supersedes prior instructions/examples suggesting temporary build output outside the repository; use only an in-repository isolated output directory when the task requires one, and first ensure it cannot overwrite running binaries or tracked source.
- The only exception is unavoidable OS/tool operation that does not inspect or mutate project files outside the authorized root; if a task cannot be done while honoring the path boundary, stop and ask for explicit authorization instead of choosing another path.
- The operator intends to consolidate prior project traces under `D:\\chatgpr\\AI-Kiwoom-Gateway`. Do **not** move, copy, merge, delete, or clean old traces automatically: enumerate and propose a migration plan first, then act only within the authorized root and only with explicit permission for any external source path.
- This boundary governs local filesystem access for this project; it does not by itself authorize runtime changes, production traffic, process control, deployment, or GitHub main/PR mutations.

### Current design / validation status
- Continuity policy proposal remains **design-only and unapproved**. No change has been made to sticky reset behavior or degraded snapshot policy.
- Extra FIDs `9081`, `1030`, `1031`, `1314`, `1315`, and `1316` remain unverified against the installed KOA Studio registry.
- No live stock subscription/capture, Kiwoom login, process restart/stop, order, or execution occurred. Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.

### Next-chat starting point
1. Pull the feature branch only from the authorized local root `D:\\chatgpr\\AI-Kiwoom-Gateway`.
2. Review this checkpoint and `01_Docs/KIWOOM_GATEWAY_STOCK_CONTINUITY_POLICY_PROPOSAL_2026-10-13.md`.
3. Continue with the KOA Studio FID registry inspection without logging in or subscribing.
4. Record any authorized local trace consolidation in a dedicated migration manifest before moving anything. Do not access any other path unless the operator explicitly names/authorizes it.

### Safety invariants
- No GitHub Actions (usage exhausted).
- Do not change, merge, or force-push `main`; do not mutate PR state.
- Do not restart/stop/modify live Adapter/Consumer processes.
- No Kiwoom login, live subscriptions/capture, or order execution.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 34 — KOA Studio FID registry screenshots supplied by operator (2026-10-13)

### Evidence scope
The operator supplied screenshots of the installed KOA StudioSA ver 2.34 realtime list. No login or realtime subscription was initiated for this inspection. Findings below transcribe the visible labels only; they do not claim validation against live callbacks.

| FID | Visible field label | Visible real-time type | Assessment |
|---:|---|---|---|
| 9081 | 거래소구분 | 주식체결 | Visible label confirmed in screenshot |
| 1030 | 매도체결량 | 주식체결 | Visible label confirmed in screenshot |
| 1031 | 매수체결량 | 주식체결 | Visible label confirmed in screenshot |
| 1314 | Extra Item | 주식체결 | Numeric entry/type visible; semantic field label unresolved |
| 1315 | Extra Item | 주식체결 | Numeric entry/type visible; semantic field label unresolved |
| 1316 | Extra Item | 주식체결 | Numeric entry/type visible; semantic field label unresolved |

### Interpretation and follow-up
- Screenshots show all six entries under `Real Type: 주식체결`.
- For FIDs 9081, 1030, and 1031, the displayed Korean field names are recorded verbatim.
- For FIDs 1314, 1315, and 1316, KOA Studio displays the generic label `Extra Item`. Do not infer their meaning from the FID number. Keep semantic mapping unverified until a reliable installed/manual source explicitly maps them.
- These screenshots establish only what the installed KOA Studio UI displayed. They do not establish that these FIDs are emitted in a callback, that a live subscription is active, or that the adapter extracts them correctly.
- No runtime code, FID mapping, canonical event contract, quality weights, or execution settings were changed.

### Safety
No login, realtime registration/subscription, market capture, process control, order, GitHub Actions, main mutation, or PR-state mutation was performed. Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.


## Checkpoint 35 — next work review: continuity behavior and unresolved FIDs (2026-10-13)

### Repository review scope
Read-only GitHub source/test inspection on `test/stock-ingestion-runtime-20261013`. No local files or runtime processes were touched during this review.

Files reviewed:
- `01_Docs/KIWOOM_GATEWAY_STOCK_FID_AUDIT_2026-10-13.md`
- `01_Docs/KIWOOM_GATEWAY_STOCK_BRIDGE_DESIGN_NOTE_2026-10-13.md`
- `05_Adapters/kiwoom_openapi_windows/StockRealtimeSpec.cs`
- `04_Core/src/ai_kiwoom_gateway/consumer/openapi_stock_bridge.py`
- `08_Tests/unit/consumer/test_openapi_stock_bridge_continuity.py`
- `08_Tests/integration/test_runtime_continuity_policy.py`
- `08_Tests/integration/test_stock_runtime_ingestion.py`
- `08_Tests/unit/features/test_continuity_reset_contract.py`

### FID disposition
- KOA StudioSA v2.34 screenshots supplied by the operator show FID 9081 as `거래소구분`, 1030 as `매도체결량`, and 1031 as `매수체결량`, all displayed under `주식체결`.
- FIDs 1314, 1315, and 1316 display only `Extra Item`. Their semantics remain **unverified**. Do not infer, rename, add derived meaning, or remove them solely from their numeric identifiers.
- The official manual section audited in `KIWOOM_GATEWAY_STOCK_FID_AUDIT_2026-10-13.md` did not list the six extra FIDs in its searched `주식체결` list. This is absence from that reference section, not proof they are invalid in the installed registry.
- The Adapter currently includes 1314–1316 in `StockRealtimeSpec.TradeFids`. This audit does not change that source or its runtime behavior. The next approved source change, if later needed, should first clarify whether unresolved FIDs are simply passed through as opaque raw values or are required for normalization/quality/snapshot logic; do not create semantic mappings without reliable evidence.

### Continuity findings from source and tests
1. `OpenApiStockConsumerBridge._poll_once()` latches `RESET_REQUIRED` when overflow is reported or a sequence jump is observed. It does not clear this latch merely because later polls return contiguous sequences.
2. Overflow with an empty event list leaves the cursor unchanged and does not fabricate a synthetic trade/quote event. A dedicated offline test covers this.
3. A malformed/unsupported event blocks the cursor at the prior sequence and blocks later events until explicit retry. A dedicated offline test covers this.
4. In the current behavior, a gap event can be quality-gated as `DEGRADED`, advance the bridge cursor, and update the latest stock snapshot. `test_gap_event_can_advance_snapshot_under_current_degraded_policy` documents this. This is a product-policy risk, not an accidental test failure, and must not be silently changed before policy approval.
5. `FeatureEngine` resets sequential trade/OFI state when it sees `RESET_REQUIRED`, but an ordinary event marked `CONTIGUOUS` can currently clear its reset latch. The bridge currently keeps its own latch set, so normal bridge events should continue carrying `RESET_REQUIRED`; the standalone runtime test intentionally characterizes this boundary.
6. `ConsumerRuntime` blocks snapshot advancement for `BLOCK` but current `DEGRADED` events can still advance published latest-observation snapshots. The policy proposal recommends separating latest observation from continuity-safe sequential features, but it remains **unapproved**.

### Recommended next work (offline only; no code changes approved yet)
- First, synchronize the authorized local checkout safely: only under `D:\\chatgpr\\AI-Kiwoom-Gateway`, inspect branch/status/HEAD, preserve all untracked directories, fetch the work branch, and fast-forward only if there are no local changes and the update is a strict fast-forward. Remote branch HEAD observed in this review: `69e412fea185aeec04589f0836871cee72194c89`; the last operator-reported local HEAD was `8c0c3b21470da1c2e8588e20996917221d434073`.
- After sync, run the existing focused offline tests locally and record exact output. GitHub inspection did **not** run pytest or a Windows build.
- If additional test work is authorized, add characterization tests only (no runtime behavior changes) for: (a) a gap followed by normal event remains reset-required on the bridge; (b) `DEGRADED` latest-observation versus trusted sequential feature semantics are explicit; (c) duplicate/out-of-order sequences do not advance feature state; and (d) overflow followed by empty then populated polls remains reset-required.
- Do not implement a recovery/reseed barrier or change snapshot policy before the policy owner explicitly approves Decision A and Decision B in `KIWOOM_GATEWAY_STOCK_CONTINUITY_POLICY_PROPOSAL_2026-10-13.md`.

### Safety / provenance
- This is remote source review and documentation only. No local pytest, C# build, live OCX call, login, real-time subscription, market capture, process control, order, or GitHub Actions run occurred.
- No source code, field map, frozen canonical v0.1 contract, quality weights, `main`, PR status, or execution configuration was changed.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 36 — operator validation, current readiness, and executable scope (2026-10-13)

### Latest operator-run test evidence
The operator executed the following six-file offline suite from the authorized local root `D:\\chatgpr\\AI-Kiwoom-Gateway`, with session-only `PYTHONPATH="$PWD\\04_Core\\src"`:

```powershell
python -m pytest -q `
  08_Tests/unit/consumer/test_openapi_stock_bridge.py `
  08_Tests/unit/consumer/test_openapi_stock_bridge_continuity.py `
  08_Tests/unit/consumer/test_runtime.py `
  08_Tests/unit/features/test_continuity_reset_contract.py `
  08_Tests/integration/test_runtime_continuity_policy.py `
  08_Tests/integration/test_stock_runtime_ingestion.py
```

Result reported in the operator's PowerShell transcript: **28 passed, 0 failed, 1 StarletteDeprecationWarning in 0.52s**. This is a fresh six-file subset result and does not replace the previously documented 12-file result of 49 passed at code HEAD `92e28febd35a51eed2f948b5b681d1f2bb238b0d`. The current 6-file transcript did not include its own git HEAD/status output, so its exact code revision is not independently pinned here.

### Project status by evidence level
- **Implemented in feature-branch source:** opt-in Windows Adapter stock realtime types/extractor/event store and localhost routes; Consumer stock bridge source for polling, 0B/0D normalization, DQ evaluation, and forwarding through `ConsumerRuntime.ingest_event()`; synthetic tests for stock runtime ingestion and continuity boundaries.
- **Freshly re-verified by operator:** six-file offline suite above, 28 passed.
- **Previously operator-verified broader baseline:** focused 12-file offline suite, 49 passed, 0 failed, one non-failing warning at code HEAD `92e28febd35a51eed2f948b5b681d1f2bb238b0d`; documented as operator-supplied evidence, not GitHub-executed.
- **Previously operator-verified Windows adapter structural gate:** isolated win-x86 publish and `--self-test` reportedly succeeded with `OPENAPI_ADAPTER_SELF_TEST_PASS` at an earlier checkpoint. This self-test checked structural/offline behavior and did not instantiate OCX. It is not a live stock callback proof and has not been re-run as part of the latest six-file Python test.
- **Current local checkout state:** last operator-supplied sync showed local HEAD `b050ec2ed8fad97859bc67140b94e41e3f4b0d9c` equal to `origin/test/stock-ingestion-runtime-20261013`, tracked tree clean, with four untracked directories preserved. The latest six-file test transcript does not state whether the local Git tree or HEAD changed after that sync. Re-check before committing any new local work.
- **GitHub Actions:** not run; quota is exhausted.

### Practical progress estimate (engineering gates, not percentage of all repository code)
This is a qualitative readiness estimate, not a metric generated by a project tracker:
- Offline implementation and synthetic-test slice: **largely implemented and partially re-verified**.
- Offline regression evidence: **strong for the specified slices** (fresh 6-file 28-pass result; prior 12-file 49-pass result).
- Windows x86 structural validation: **previously reported passed**, but must be rechecked on the exact current branch head before treating the current build as verified.
- Live OCX / real stock 0B/0D callback / event-to-running-Consumer validation: **not verified in this checkpoint**.
- Operational deployment/readiness: **not approved/complete**.
No defensible single numeric “whole project completion percentage” can be derived from these targeted tests; the whole Gateway includes additional paths and operational gates not assessed by this stock-ingestion checkpoint.

### Actual executable work scope today
**Safe and supported now, offline-only:**
1. Re-run the full 12-file focused test set documented in Checkpoint 30 after confirming current local HEAD and tree status.
2. Run the previously described isolated Windows x86 publish/self-test only in a dedicated directory *inside* `D:\\chatgpr\\AI-Kiwoom-Gateway`, carefully avoiding any output path that can overwrite the active Adapter. Do not use external temp/sibling/old-clone paths.
3. Continue source-level review and add characterization tests only if authorized; update documentation with exact command, result, git HEAD and status.
4. Review unresolved continuity policy and installed-registry FID labels from the already supplied screenshots/source, without assigning semantics to FIDs 1314–1316.

**Not verified and not authorized by this checkpoint:**
- Starting or enabling live 0B/0D subscription, passing `--login` or `--stock-symbols` to a live Adapter, or making production market requests.
- Restarting/stopping/replacing the current Adapter or Consumer, changing the Consumer entrypoint in the running process, or deployment.
- Any order execution or enabling execution.
- Implementing a continuity recovery/reseed barrier or changing whether `DEGRADED` events advance snapshots before the policy owner approves the continuity proposal.
- Inferring labels/semantics for FIDs 1314, 1315, or 1316; KOA Studio screenshots show only `Extra Item`.
- Merging the accumulated feature branch wholesale into `main`. The feature branch has accumulated many commits; a stock-specific file-by-file delta review against a designated base is required first.

### Recommended next gate sequence
1. From `D:\\chatgpr\\AI-Kiwoom-Gateway`, report `git status --short --branch`, `git rev-parse HEAD`, and `git diff --check`; preserve every untracked directory. Do not inspect/delete/move the four untracked directories without separate authorization.
2. Run the full 12-file test command from Checkpoint 30 and capture exact totals/warning/time.
3. If tests pass, run or reconfirm the Windows x86 structural self-test in a safe in-repository output location, not against the active executable.
4. Ask the policy owner to resolve Decisions A and B in the continuity proposal.
5. Only after explicit, separate authorization and a reviewed deployment plan should live OCX validation be considered.

### Safety and local-path constraints
- The only authorized local path remains `D:\\chatgpr\\AI-Kiwoom-Gateway` and descendants. No other local path, old clone, sibling directory, or temp workspace may be accessed for project work without explicit permission.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- No Actions, `main` update/merge/force-push, PR mutation, production login/subscription/capture, process control, deployment, or order execution was performed in this checkpoint.


## Checkpoint 37 — cross-repository evidence reuse and next large work units (2026-10-13)

### Purpose
Use confirmed evidence patterns from `AI-Trading-Market-Master` and `AI-Futures-Trading-Master` to guide Gateway work. This is an additive checkpoint; it does not replace earlier checkpoints or modify runtime contracts.

### Reference findings
- Market Master `09_Validation/CONSUMER_API_LIVE_DATA_VERIFICATION_2026-10-13.md` explicitly classifies current `/health`, `/v1/capabilities`, `/v1/quality/{asset}/{symbol}`, `/v1/bundle/{asset}/{symbol}`, current Adapter callback/event receipt, and current snapshot freshness as NOT VERIFIED until current read-only responses and event evidence are supplied.
- Market Master `01_Docs/DATA_CONTRACT_v0.1.md` provides a useful data contract checklist: source, asset, symbol, session date, event/received timestamps, freshness age, generation/snapshot generation, readiness, DQ state, continuity state, usage class; missing/stale data must not be silently zero-filled or treated as current.
- Futures Master `07_Runtime/kiwoom_approx_complete_ledger_v0_1.py` offers an integrity pattern: canonical JSON SHA-256 against previously recorded hashes. Important safety caveat: `verify_and_record_complete_days()` can write/extend the ledger, so Gateway adaptation must start with a read-only verifier that never updates the ledger.
- Futures Master checkpoint `0421e12efccc58316f781c8dc984f7e3c4766278` separates operator-reported listener state from actual API/data success, records historical artifact dates and errors, and warns that a research runner may write artifacts; do not run side-effecting jobs merely to diagnose.

### Work unit A — source and checkout baseline (safe now)
1. On the authorized Windows checkout only, inspect branch, status, HEAD, `git diff --check`; preserve all four existing untracked directories without opening/moving/deleting them.
2. If local working tree is unchanged, synchronize feature branch with strict `git pull --ff-only` only after checking the remote ahead/behind state. Do not use any other local path or an old clone.
3. Keep record of exact HEAD at which test results are run. Do not infer code identity from a test transcript that omitted HEAD.

### Work unit B — offline regression gate (safe now)
1. Run the complete focused 12-file suite documented in Checkpoint 30 at the exact synced HEAD.
2. Record exact command, Python/test totals, warnings, duration, HEAD, `git diff --check`, and status.
3. Re-run isolated Windows x86 publish/self-test only if the designated output location is safely within this authorized repository and cannot overwrite the active Adapter. Self-test is structural/offline only; `ocx_instantiated=false` is not live callback proof.
4. Do not trigger GitHub Actions.

### Work unit C — read-only runtime/API evidence (existing processes only)
When the authorized operator supplies or captures current outputs, compare:
- Adapter health/status and bounded event sequence/callback marker;
- Consumer `/health` and `/v1/capabilities`;
- only capability-advertised identifiers for `/v1/quality/{asset}/{symbol}` and `/v1/bundle/{asset}/{symbol}`;
- event time, received time, freshness, generation, snapshot generation, readiness, DQ and continuity states;
- event sequence before/after and whether the matching snapshot actually changed.
A listener or HTTP 200 alone is not end-to-end data-flow evidence. If market session is inactive, report that limitation rather than label missing realtime events as failure. No restart/login/subscription/production capture is authorized by this checkpoint.

### Work unit D — read-only persistence integrity (offline)
- Inspect the existing stored artifacts and existing hash scheme without running the daily research runner or any writer.
- If integrity coverage is needed, add a separate read-only canonical hash comparison that reports only PASS/MISMATCH and does not create, modify, or extend an audit ledger.
- Do not treat raw-byte SHA-256 and canonical-JSON SHA-256 as interchangeable.

### Work unit E — unresolved design and hardware/runtime gate
- Keep the continuity proposal unapproved: Decision A (explicit recovery/reseed barrier) and Decision B (separate latest-observation vs continuity-safe state) require owner decision before implementation.
- Do not change the frozen canonical v0.1 contract, shared DQ weights, snapshot advancement behavior, endpoint enablement, or Consumer entrypoint.
- Do not infer meanings for FIDs 1314–1316 from numeric IDs or the generic "Extra Item" label.
- Live OCX/stock 0B/0D callback and end-to-end running Consumer delivery remain NOT VERIFIED.
- No deployment, process control, Kiwoom login, production subscription/capture, or orders.

### Safety / ownership
- Only authorized local path: `D:\\chatgpr\\AI-Kiwoom-Gateway` and descendants.
- Preserve all previously reported untracked directories; do not inspect/delete/move them without separate permission.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- No main update/merge/force-push; no PR state mutation; no GitHub Actions.
- This checkpoint records a plan and source-review conclusions only. It does not claim a new local test run or live runtime verification.

### Operator action needed
The next required external gate is local: return the checkout status/HEAD/diff-check and run the full 12-file focused offline suite after confirming the branch is synced. If the exact current revision passes, then the isolated Windows x86 structural self-test can be reconfirmed. Actual Consumer API/event-flow proof needs a separate, current read-only operator observation.

## Checkpoint 38 — latest operator regression result and large-work-unit plan (2026-10-13)

### Operator-confirmed local verification
The operator supplied a Windows PowerShell transcript from the authorized local checkout `D:\chatgpr\AI-Kiwoom-Gateway`:

- Strict fast-forward pull updated local branch from `b050ec2` to `852148928b239a24c457f1c4b771b8a39acab32a`.
- The 12-file focused offline regression suite reported **49 passed, 0 failed, 1 non-failing StarletteDeprecationWarning in 0.61s**.
- `git diff --check` completed without errors.
- Final HEAD was `852148928b239a24c457f1c4b771b8a39acab32a`.
- `git status --short --branch` showed the branch tracking its upstream plus four preserved untracked directories: `AI-Kiwoom-Gateway-PR6-Validation-HEAD-20261012/`, `AI-Kiwoom-Gateway-PR6-Validation/`, `AI-Kiwoom-Gateway-local-preserve-20261013/`, and `_backups/`.
- These four directories are preserved as opaque untracked entries. Do not enumerate, read, move, overwrite, or delete them without separate operator authorization.

### Interpretation
- This is fresh operator-run offline regression evidence pinned to commit `852148928b239a24c457f1c4b771b8a39acab32a`.
- The only remote change pulled in that operation was a documentation checkpoint; no product source change was added by that fast-forward.
- The single Starlette/httpx TestClient warning is non-failing.
- No test run from GitHub itself is claimed. No live OCX callback, currently running Adapter/Consumer behavior, live data freshness, or production readiness is established.

### Large work units — agreed execution order (offline-first)
**A. Baseline and regression gate**
1. Before further local work, recheck branch, HEAD, `git status --short --branch`, and `git diff --check` only inside the authorized root.
2. Preserve the four untracked directories. Do not clean the tree or use a different checkout.
3. Run the 12-file focused suite at the exact synced HEAD if code/tests have changed since the latest verified run; avoid needless repetition after documentation-only commits unless exact-head evidence is required.

**B. Continuity contract**
1. Keep `01_Docs/KIWOOM_GATEWAY_STOCK_CONTINUITY_POLICY_PROPOSAL_2026-10-13.md` as proposal-only until the owner approves Decision A and Decision B.
2. Do not silently change shared quality gates, `ConsumerRuntime`, `FeatureEngine`, snapshot generation, or canonical v0.1 data contract.
3. Continue only with characterization/documentation until the recovery/reseed and degraded snapshot policy are explicitly selected.

**C. Read-only API/runtime evidence**
1. Use the existing Adapter and Consumer only; never start, stop, restart, or log in again.
2. Record current sanitized GET-only health/capability/quality/bundle responses, advertised route list, timestamps, event sequence, generation, snapshot generation, readiness, DQ, continuity, and usage class.
3. Do not infer current health/data flow from historical PIDs, old HTTP results, listener state, or a synthetic test. No production capture/subscription is authorized by this checkpoint.

**D. Persistence integrity**
1. If needed, design a separate read-only canonical-hash verifier which compares to an already established manifest and never creates or extends the manifest.
2. Do not execute any research runner or ledger function that can write, add entries, or alter stored artifacts.
3. Keep raw-byte hashes distinct from canonical-JSON hashes.

**E. Adapter structural gate and FID audit**
1. If a rebuild is needed, publish/self-test only to an isolated output directory below the authorized project root; never overwrite or invoke the active Adapter binary.
2. Structural self-test with `ocx_instantiated=false` is not evidence of actual OCX callbacks.
3. FIDs 1314–1316 remain unknown because KOA Studio displayed `Extra Item`; do not assign semantics. No live registration/subscription without explicit separate approval.

**F. Reviewable change boundary**
1. The feature branch currently compares to `main` as 98 commits ahead, 0 behind at the time of this checkpoint.
2. Do not merge the feature branch wholesale. Before any PR or merge discussion, identify a reviewed stock-specific diff against a designated base and separate unrelated accumulated commits.
3. No PR state mutation, `main` update, merge, force-push, or GitHub Actions invocation.

### Cross-repository evidence reuse
- Market Master data contract v0.1 remains frozen and calls for explicit source/asset/symbol/session/timestamps/freshness/generation/readiness/DQ/continuity/usage class; missing/stale data must not be treated as current or zero-filled silently.
- Futures Master canonical SHA-256 ledger pattern is useful only as a reference. Its `verify_and_record_complete_days()` function writes the ledger, so it must not be used for a read-only integrity check.
- Historical status checks and synthetic tests are evidence for their precise scope only, not proof of current live data flow.

### Safety invariants and local scope
- Authorized local project root only: `D:\chatgpr\AI-Kiwoom-Gateway` and descendants. No other local path, old clone, sibling repo, or temporary workspace without explicit permission.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- No GitHub Actions, PR mutation, `main` change/merge, live process control, login, production subscription/capture, deployment, orders, or execution setting change.
- Local tests remain required for any subsequent code/test changes. The latest test command was operator-run; GitHub connector did not execute tests.


## Checkpoint 39 — Adapter stock route 404 after-hours observation (2026-10-13)

### Operator-supplied live GET results
Read-only GET requests were issued by the operator against the already-running Adapter at `http://127.0.0.1:18765`:

- `GET /status`: HTTP 200. Response reports `State=READY`, `OcxCreated=true`, `Connected=true`, `ExecutionEnabled=false`, `ServerType=PRODUCTION`, `FrontFutureCode=A016C000`, `FrontFutureName=F 202612`, `RealtimeRegistered=true`, `SetRealRegReturnCode=0`, `RawRealtimeCallbackCount=0`, `LastRawRealtimeAt=null`, `LastRealtimeAt=null`, `AdapterSequence=0`, `LastError=null`. The reported `UpdatedAt` is `2026-10-13T13:40:58.9256968+00:00`.
- `GET /stocks/realtime/status`: HTTP 404.
- `GET /stocks/realtime/latest`: HTTP 404.
- `GET /stocks/realtime/events?after_sequence=0&limit=1`: HTTP 404.
- The operator explicitly noted that these observations were after market close.

### Source comparison
- The feature-branch `05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs` source at this branch defines all three stock routes and includes them in the HTTP 200 route allowlist.
- `Program.cs` constructs `StockRealtimeEventStore(options.StockSymbols)` and passes it into `LocalStatusServer`.
- Thus the 404 results do not match the route behavior defined by the inspected feature-branch source. This is evidence of a source/runtime discrepancy, but does not by itself identify the exact cause.
- Plausible causes include a running executable built from an older/different source revision, a different process owning port 18765, or a deployment/build location mismatch. These remain hypotheses until the exact process executable path, command line, file metadata/hash, and current branch HEAD are compared.
- `RealtimeRegistered=true` does not alone prove that stock symbols were registered. The reported front contract is futures `A016C000`; callback count zero after market close is not independently a failure verdict.
- No stock event flow, stock symbol registration, or end-to-end Consumer delivery is verified by these results.

### Next minimal read-only gate
1. In the already-authorized local checkout only, capture branch, HEAD, tracked status and `git diff --check`; do not inspect the four protected untracked directories.
2. Use read-only process metadata to identify the PID owning 18765 and its executable path/command line; inspect file version/last-write metadata and SHA-256 for that exact executable only if it is within the authorized project root. Do not read or modify other paths.
3. Compare the running executable provenance with the local branch/source and the previously recorded isolated structural-test artifact, if available within the authorized root. Do not launch a second Adapter.
4. Keep the running Adapter/Consumer untouched. Do not build over the running binary, restart/relogin, pass `--stock-symbols`, issue Kiwoom TRs, or initiate production capture. If the running binary provenance cannot be established safely, stop and request operator review.

### Invariants
- This checkpoint records an operator-supplied observation and read-only GitHub source comparison. The GitHub connector did not inspect the local Windows process or run local tests/builds.
- No source/runtime code changes were made by this checkpoint; no GitHub Actions, PR mutation, `main` update/merge, login, subscription, process control, deployment, order or execution change occurred.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, and the four protected untracked directories.


## Checkpoint 40 — follow-up provenance gate for Adapter 404 mismatch

### Current finding
- Checkpoint 39 records the operator's existing-process GET results showing `/status` HTTP 200 but all three source-defined stock routes returning HTTP 404.
- Read-only inspection of the tracked `LocalStatusServer.cs` at the feature branch confirms the route switch maps `/stocks/realtime/status`, `/stocks/realtime/latest`, and `/stocks/realtime/events` to HTTP 200. `Program.cs` wires the stock event store into that server.
- The GitHub repository branch is `test/stock-ingestion-runtime-20261013`; repository metadata confirms the project is private and the default branch is `main`. No `main` content was modified.
- The source/runtime discrepancy is established; the actual cause is not yet established. GitHub source inspection cannot identify the local Windows process executable or prove its binary build revision.

### Next local read-only evidence requested
Run only within `D:\chatgpr\AI-Kiwoom-Gateway`. Do not access the four protected untracked directories. The commands below read process/listener and Git metadata only; they do not stop/start processes, touch the live executable, or make network requests to Kiwoom.

```powershell
$ErrorActionPreference = "Stop"
Set-Location "D:\chatgpr\AI-Kiwoom-Gateway"

Write-Output "===== GIT BASELINE ====="
git branch --show-current
git rev-parse HEAD
git status --short --branch
git diff --check

Write-Output "===== PORT 18765 OWNER ====="
$Listeners = Get-NetTCPConnection -State Listen -LocalPort 18765 -ErrorAction Stop |
    Select-Object LocalAddress, LocalPort, OwningProcess
$Listeners | Format-Table -AutoSize

$Pids = $Listeners.OwningProcess | Sort-Object -Unique
foreach ($ProcessId in $Pids) {
    $P = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" |
        Select-Object ProcessId, ExecutablePath, CommandLine, CreationDate
    $P | Format-List

    if ($P.ExecutablePath -and
        $P.ExecutablePath.StartsWith("D:\chatgpr\AI-Kiwoom-Gateway\",
          [System.StringComparison]::OrdinalIgnoreCase) -and
        (Test-Path -LiteralPath $P.ExecutablePath -PathType Leaf)) {
        Get-Item -LiteralPath $P.ExecutablePath |
            Select-Object FullName, Length, LastWriteTimeUtc,
              @{Name="FileVersion";Expression={$_.VersionInfo.FileVersion}} |
            Format-List
        Get-FileHash -LiteralPath $P.ExecutablePath -Algorithm SHA256 |
            Format-List
    }
    else {
        Write-Output "Executable is outside the authorized root or path unavailable; no file was inspected."
    }
}
```

### Interpretation and stop rules
- If the port owner executable is outside the authorized root or cannot be identified, stop and report the path/metadata limitation; do not inspect the external file.
- If the executable is inside the root, report only its exact path, creation time, file timestamp/version, and SHA-256. Do not execute it or overwrite it.
- If current Git metadata is not on the expected feature branch or is dirty, stop before any pull/build.
- These checks do not cryptographically map the binary to a Git commit by themselves. They narrow provenance; only a known matching build record/hash can establish identity.
- No code changes, local process control, build, login, stock subscription, market TR/capture, Actions, PR mutation, `main` update/merge, or execution setting change is authorized by this checkpoint.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; preserve the four protected untracked directories.


## Checkpoint 41 — listener owner is PID 4; executable provenance still unresolved (2026-10-13)

### Operator-supplied local baseline
From `D:\chatgpr\AI-Kiwoom-Gateway`:
- Current local branch: `test/stock-ingestion-runtime-20261013`.
- Local HEAD: `1d160db5a49a2b72d80594f64288fca86aa73fbd`.
- `git diff --check` returned no errors.
- `git status --short --branch` showed the tracked checkout with four preserved untracked directories:
  - `AI-Kiwoom-Gateway-PR6-Validation-HEAD-20261012/`
  - `AI-Kiwoom-Gateway-PR6-Validation/`
  - `AI-Kiwoom-Gateway-local-preserve-20261013/`
  - `_backups/`
- The listener returned by `Get-NetTCPConnection -State Listen -LocalPort 18765` was `127.0.0.1:18765`, OwningProcess `4`.
- `Get-CimInstance Win32_Process` for PID 4 returned no `ExecutablePath` or `CommandLine`; creation time was reported as 2026-10-13 09:24:37 local time. The guarded script correctly skipped executable metadata/hash because the path was unavailable.
- No protected untracked directory was opened or modified; no process was controlled.

### Interpretation
- PID 4 is the Windows System process and can appear as the TCP listener owner when HTTP.sys kernel-mode HTTP handling is involved. This result does **not** identify which user-mode Adapter process or URL queue serves port 18765.
- Therefore executable provenance remains unresolved. Do not conclude that PID 4 itself is the Adapter executable, and do not attempt to terminate it.
- The branch-source/runtime route mismatch remains open: feature-branch source defines the three stock routes, while the operator's running server returned HTTP 404 for all three.

### Next minimal read-only check
Use HTTP.sys service-state output to discover which registered URL group/request queue is associated with the local port. This is an OS-level read-only inspection and does not touch project files or change runtime state:

```powershell
$ErrorActionPreference = "Continue"
netsh http show servicestate view=requestq verbose=yes |
    Select-String -Pattern "18765|AI.Kiwoom|WindowsAdapter|Request queue name|Process IDs" -Context 3,5
```

If the filtered output does not identify a matching request queue or user-mode process, stop and return the output rather than broadening to unrelated paths/processes. Do not change HTTP.sys URL reservations, ACLs, services, firewall rules, or listener configuration. Do not restart/relogin the Adapter or Consumer. Keep all checks read-only.

### Branch synchronization note
The local HEAD reported here predates the new documentation-only commits recorded in checkpoints 39–40. Before any future local edit, compare local HEAD to the remote feature branch and use only a strict fast-forward if the tracked worktree is unchanged. Do not pull or merge as part of this evidence check, and preserve the four untracked directories.

### Invariants
No local code or tests were changed/run in this checkpoint. No process control, build, Kiwoom login, stock subscription, TR request, production capture, GitHub Actions, PR mutation, `main` update/merge, or execution-setting change occurred. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 42 — HTTP.sys request queue identifies Adapter executable (2026-10-13)

### Operator-supplied read-only output
The operator ran `netsh http show servicestate view=requestq verbose=yes`, filtered to port 18765 and Adapter-related text, from the authorized project shell. Output identified:
- User-mode process ID: `3052`.
- Executable: `D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`.
- Active URL group registration: `HTTP://127.0.0.1:18765:127.0.0.1/`.
- The output also showed an active server session and registered URL group.

### Interpretation
- This strongly links the HTTP.sys URL registration for port 18765 to the expected Windows Adapter executable located within the authorized project root, resolving the prior ambiguity where the TCP listener appeared as PID 4 (System).
- This does **not** prove that the running executable matches the current feature-branch source revision, nor that the running binary includes/serves the three stock routes. Those routes still returned HTTP 404 in the earlier operator-supplied GET observations despite being present in the inspected feature-branch source.
- Exact executable file metadata, SHA-256, and a trustworthy matching build record have not yet been supplied. Do not infer source/build identity from the path alone.

### Next work unit — read-only binary provenance
1. Within `D:\\chatgpr\\AI-Kiwoom-Gateway` only, use process metadata for PID 3052 to confirm its executable path and command line, and read file metadata/hash for that exact executable path only.
2. Read only tracked Git metadata (branch, HEAD, status, `git diff --check`) in the authorized root. Do not inspect any protected untracked directory.
3. Compare the local HEAD with the remote feature branch before any future local edit; the previously reported local HEAD predates later documentation-only remote commits. Do not pull/build as part of this provenance check. A strict fast-forward may be considered only after confirming tracked worktree state is unchanged and only if needed for a subsequent approved work unit.
4. If no recorded build identity/hash exists, report provenance as narrowed but not proven and stop for operator review. Do not execute or overwrite the live executable, build over the active output, start a second Adapter, or change HTTP.sys configuration.

### Invariants
- This checkpoint is based on operator-supplied OS output plus previously inspected GitHub source. The GitHub connector did not inspect the Windows process or execute local commands.
- No local code/tests, running processes, URL reservations, ACLs, services, firewall rules, Adapter/Consumer settings, or Kiwoom sessions were changed. No GitHub Actions, PR state mutation, main update/merge, deployment, login, subscription, TR/capture, orders, or execution-setting change occurred.
- Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, and the four protected untracked directories.


## Checkpoint 43 — source route contract reviewed; next binary-only inspection (2026-10-13)

### Tracked branch source review
The feature branch source was read through GitHub:
- `05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs` defines the stock status/latest/events routes and gives each HTTP 200 in the explicit route allowlist.
- `05_Adapters/kiwoom_openapi_windows/Program.cs` constructs `StockRealtimeEventStore(options.StockSymbols)` and injects it into `LocalStatusServer`.
- `05_Adapters/kiwoom_openapi_windows/AdapterOptions.cs` defaults `StockSymbols` to an empty array. Stock-symbol registration requires explicit `--stock-symbols` configuration.
- Current GitHub branch source file blob IDs: LocalStatusServer.cs `957a0eee9910f67fd3c403f987939eb02a07603b`; Program.cs `22ffe881aa13980a96851dcec73e73a6fc22b8e3`; AdapterOptions.cs `e8d66eeecb5060d76b7c7b9098152186a1cce1c7`.

### Consequence for investigation
The three HTTP 404 results are not explained by the currently inspected route switch, but the route definitions alone do not prove that the running executable was built from this source or that a stock symbol was configured. Preserve these as two distinct questions:
1. **Route provenance:** does the live binary contain the current branch routes?
2. **Stock registration/data:** was an explicit stock symbol configured, and is any stock data being received?
The first can be narrowed with read-only file/process metadata. The second cannot be answered by path/hash alone and must not trigger a subscription or new production session.

### Next operator command — metadata only, exact PID/path
Run from `D:\\chatgpr\\AI-Kiwoom-Gateway`. This command reads PID 3052 metadata and hashes only the executable at the exact authorized path; it does not execute or modify it. Do not inspect other paths or any protected untracked directory.

```powershell
$ErrorActionPreference = "Stop"
Set-Location "D:\chatgpr\AI-Kiwoom-Gateway"
$ExpectedExe = "D:\chatgpr\AI-Kiwoom-Gateway\05_Adapters\kiwoom_openapi_windows\bin\Release\net6.0-windows\win-x86\AI.Kiwoom.OpenApi.WindowsAdapter.exe"

$P = Get-CimInstance Win32_Process -Filter "ProcessId = 3052" |
    Select-Object ProcessId, ExecutablePath, CommandLine, CreationDate
$P | Format-List

if (-not $P -or -not $P.ExecutablePath) {
    Write-Output "STOP: PID 3052 or its executable path is no longer available."
} elseif (-not [string]::Equals(
    $P.ExecutablePath, $ExpectedExe,
    [System.StringComparison]::OrdinalIgnoreCase)) {
    Write-Output "STOP: PID 3052 executable path does not match the expected in-root path; do not inspect another path."
} else {
    Get-Item -LiteralPath $ExpectedExe |
        Select-Object FullName, Length, LastWriteTimeUtc,
          @{Name="FileVersion";Expression={$_.VersionInfo.FileVersion}},
          @{Name="ProductVersion";Expression={$_.VersionInfo.ProductVersion}} |
        Format-List
    Get-FileHash -LiteralPath $ExpectedExe -Algorithm SHA256 | Format-List
}
```

After returning this output, compare only with an already recorded build artifact/hash if one is available within the authorized root and has already been documented. Do not scan directories or search for binaries. If no matching build identity exists, mark binary-to-source identity as unproven and request operator review. No local tests are required for this documentation-only checkpoint. Do not pull/build, execute the live binary, restart processes, alter URL reservations, log into Kiwoom, enable stock symbols, or capture production data.

### Safety
No local filesystem/process command was executed by the GitHub connector. No local tests/build, runtime changes, GitHub Actions, PR mutation, main update/merge, login/subscription/TR/capture, order or execution change occurred. Preserve the four protected untracked directories and `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 44 — binary provenance output requested; runtime unchanged (2026-10-13)

The operator has been asked to run the metadata-only command in Checkpoint 43 against PID 3052 and the one expected in-root executable path. This is the immediate next gate; do not branch into other filesystem/process searches. Required output is the exact executable path/command line/creation time plus file length, last-write time, file/product version and SHA-256, or the command's explicit stop result.

No corresponding local build record/hash has yet been supplied in this investigation. Therefore, even after the file hash is captured, binary-to-source identity must remain **UNPROVEN** unless it can be compared with an already documented, trustworthy artifact/hash for the same build. A hash by itself identifies file contents but does not identify which Git commit produced them.

After operator output:
- Confirm PID/path remains exactly the expected in-root target.
- Record metadata and hash without scanning directories.
- If no matching build identity exists, stop the provenance investigation and ask the operator to decide whether to authorize a separate isolated build/provenance capture. Do not launch or overwrite the active executable as part of this check.
- Do not enable `--stock-symbols`, restart/relogin, initiate a Production subscription/capture/TR, alter HTTP.sys configuration, run Actions, or change Consumer behavior.
- Because this is documentation-only, no local test rerun is required now.


## Checkpoint 45 — PID 3052 identity confirmed; metadata/hash command needs block execution (2026-10-13)

### Operator-supplied process evidence
From the authorized root `D:\\chatgpr\\AI-Kiwoom-Gateway`, the operator supplied:
- PID: `3052`.
- Executable path: `D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`.
- Command line: executable launched with `--bind 127.0.0.1 --port 18765 --login --research-history-probe`; no `--stock-symbols` argument appears in the reported command line.
- Process creation time: `2026-10-13 22:40:39` local time (PowerShell display: 오후 10:40:39).
- The expected executable path matched the reported process path as displayed; the metadata/hash section did not execute because the multi-line `if / elseif / else` was entered as separate interactive PowerShell submissions. PowerShell treated `elseif` and `else` as standalone commands.

### Interpretation
- The process/path relationship is now confirmed by the operator's process metadata output.
- The absence of `--stock-symbols` in the displayed command line is consistent with the source default of an empty stock-symbol list. Do not infer stock registration from the presence of `RealtimeRegistered=true`, because the reported active contract is futures and the option was not supplied.
- Executable length, last-write time, file/product version, and SHA-256 remain **NOT COLLECTED**. Binary-to-source identity remains **UNPROVEN**.
- The PowerShell errors were command-entry/interactive block syntax errors, not evidence of a project defect. No process/file change is reported.

### Next operator step — execute as one complete block
Paste and execute the whole block below in one submission, not line-by-line. It reads only PID 3052 and the exact expected executable within the authorized root; it does not execute or modify the binary.

```powershell
$ErrorActionPreference = "Stop"
Set-Location "D:\chatgpr\AI-Kiwoom-Gateway"
$ExpectedExe = "D:\chatgpr\AI-Kiwoom-Gateway\05_Adapters\kiwoom_openapi_windows\bin\Release\net6.0-windows\win-x86\AI.Kiwoom.OpenApi.WindowsAdapter.exe"

$P = Get-CimInstance Win32_Process -Filter "ProcessId = 3052" |
    Select-Object ProcessId, ExecutablePath, CommandLine, CreationDate
$P | Format-List

if (-not $P -or -not $P.ExecutablePath) {
    Write-Output "STOP: PID 3052 or executable path unavailable."
}
elseif (-not [string]::Equals(
    $P.ExecutablePath, $ExpectedExe,
    [System.StringComparison]::OrdinalIgnoreCase
)) {
    Write-Output "STOP: PID 3052 path mismatch; do not inspect another path."
}
else {
    Get-Item -LiteralPath $ExpectedExe |
        Select-Object FullName, Length, LastWriteTimeUtc,
            @{Name="FileVersion";Expression={$_.VersionInfo.FileVersion}},
            @{Name="ProductVersion";Expression={$_.VersionInfo.ProductVersion}} |
        Format-List

    Get-FileHash -LiteralPath $ExpectedExe -Algorithm SHA256 |
        Format-List
}
```

### Safety / validation
- No tests are needed for this documentation-only checkpoint.
- Do not scan directories, inspect any of the four protected untracked directories, execute or overwrite the live binary, build, restart/relogin, change HTTP.sys, pass `--stock-symbols`, or initiate Kiwoom TR/subscription/capture.
- No GitHub Actions, PR mutation, main update/merge, or execution-setting change occurred. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 46 — simplify operator command after repeated interactive PowerShell block errors (2026-10-13)

The operator re-ran the process metadata commands, but again submitted the `if`, `elseif`, and `else` portions as separate interactive PowerShell submissions. The process metadata output still confirms PID 3052, the expected in-root Adapter executable path, command line `--bind 127.0.0.1 --port 18765 --login --research-history-probe`, and creation time `2026-10-13 22:40:39` local time. File metadata and SHA-256 remain uncollected.

To avoid repeating the interactive-block parsing issue, next request only separate simple commands, no conditional blocks:
```powershell
$ExpectedExe = "D:\chatgpr\AI-Kiwoom-Gateway\05_Adapters\kiwoom_openapi_windows\bin\Release\net6.0-windows\win-x86\AI.Kiwoom.OpenApi.WindowsAdapter.exe"
(Get-Item -LiteralPath $ExpectedExe).FullName
(Get-Item -LiteralPath $ExpectedExe).Length
(Get-Item -LiteralPath $ExpectedExe).LastWriteTimeUtc
(Get-Item -LiteralPath $ExpectedExe).VersionInfo.FileVersion
(Get-Item -LiteralPath $ExpectedExe).VersionInfo.ProductVersion
Get-FileHash -LiteralPath $ExpectedExe -Algorithm SHA256 | Format-List
```
This reads only the exact expected executable under the authorized root; it does not verify the PID/path equality condition, so the operator should run it only because the immediately preceding output showed PID 3052's executable path matching this path. If PID 3052 changes or the path is no longer the same, stop and do not run it. No directory scan or other path access is allowed.

No tests are needed for this documentation-only checkpoint. No source change, build, process control, login/subscription/capture, Actions, PR mutation, main update/merge, or execution setting change occurred. Preserve all four protected untracked directories and `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 47 — live Adapter executable metadata and SHA-256 captured (2026-10-13)

### Operator-supplied read-only file evidence
The operator ran metadata/hash commands against the exact executable path previously reported by PID 3052:
- Path: `D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`
- Length: `115,712` bytes.
- `LastWriteTimeUtc` displayed by PowerShell: `2026-10-02 03:56:50 UTC` (localized display: 2026-10-02 Friday 03:56:50).
- FileVersion: `1.0.0.0`.
- ProductVersion: `1.0.0`.
- SHA-256: `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`.
- Earlier operator process metadata for PID 3052 showed the same path, command line `--bind 127.0.0.1 --port 18765 --login --research-history-probe`, creation time `2026-10-13 22:40:39` local time, and no `--stock-symbols` argument.

### Interpretation and limits
- The metadata and hash are now captured for the exact in-root executable that the operator associated with PID 3052.
- Its file timestamp predates the October 2026 feature-branch stock-route implementation work recorded in this handoff, so the timestamp is consistent with (but does not prove) a stale executable. The generic file/product version fields do not identify a Git commit.
- No trusted build manifest or previously recorded matching SHA-256 for this exact binary has been supplied in the handoff. Thus **binary-to-source identity remains UNPROVEN**; do not claim that the binary definitely lacks the routes solely from its timestamp.
- The missing `--stock-symbols` argument is consistent with the code's default empty stock-symbol configuration. Do not change the active process or enable subscriptions as a diagnostic workaround.
- Route 404 versus source-defined 200 remains unresolved. A safe next step is to compare this SHA-256 only with an already documented build hash if one exists; no directory scan, binary execution, build, or replacement is authorized as part of this checkpoint. If no recorded matching build hash exists, stop and ask for explicit approval before any isolated build/provenance workflow.

### Safety / validation
This checkpoint records operator-supplied read-only metadata only. No local tests or build were run by the GitHub connector. No source code, executable, running process, HTTP.sys setting, Adapter/Consumer state, or Kiwoom session was changed. No GitHub Actions, PR mutation, main update/merge, login, subscription, TR/capture, order, or execution-setting change occurred. Preserve the four protected untracked directories and `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.


## Checkpoint 48 — resumed source review; next local regression gate (2026-10-13)

### Source-level review completed through GitHub
Reviewed current feature-branch contents for:
- `04_Core/src/ai_kiwoom_gateway/consumer/openapi_stock_bridge.py`
- `08_Tests/unit/consumer/test_openapi_stock_bridge.py`
- `08_Tests/unit/consumer/test_openapi_stock_bridge_continuity.py`
- `01_Docs/KIWOOM_GATEWAY_STOCK_CONTINUITY_POLICY_PROPOSAL_2026-10-13.md`
- `01_Docs/KIWOOM_GATEWAY_STOCK_FID_AUDIT_2026-10-13.md`

Source/tests characterize current behavior for:
- start-at-latest default versus optional replay-from-oldest cursor initialization;
- overflow with an empty event list preserving `RESET_REQUIRED` without fabricating a market event;
- forward sequence gap detection even with no overflow flag;
- malformed/poison event and runtime-ingest exception blocking cursor advancement until explicit operator retry;
- duplicate/out-of-order event rejection; fetch error retaining cursor;
- DEGRADED / RESET_REQUIRED event currently being accepted by runtime and updating the latest snapshot in at least the synthetic gap test.

### Remaining policy-sensitive issue — intentionally not changed
The existing continuity proposal still requires owner approval for:
- Decision A: what explicit evidence clears the reset/reseed latch;
- Decision B: whether degraded latest observations may advance the same snapshot consumed by sequential features or should be separated.
The current implementation keeps the continuity latch and may still advance the latest stock snapshot for an event marked `RESET_REQUIRED` with gate action `DEGRADED`. This is a known policy risk documented by the existing characterization test, not a defect to silently “fix” without approval. The current canonical v0.1 contract and quality weights remain frozen.

### Current local-test requirement
No tests were executed by the GitHub connector. The tracked source and test files above include sequence-gap and continuity behavior whose most recent verification must be confirmed at the exact current local HEAD; the previously supplied 49-pass result is pinned to `852148928b239a24c457f1c4b771b8a39acab32a`, before later bridge source/test updates. Therefore:
1. In `D:\\chatgpr\\AI-Kiwoom-Gateway` only, check branch/HEAD/status/diff-check. Preserve the four known untracked directories without opening them.
2. Confirm local feature branch has the documentation commits and intended code/test changes before running tests. Do not use another checkout or temp directory.
3. Run the exact 12-file focused suite in Checkpoint 30 at the resulting HEAD with session-only `PYTHONPATH=$PWD\\04_Core\\src`; record exact output.
4. Only if Python passes, consider the previously documented isolated Windows x86 publish/self-test, with output under a fresh directory inside the authorized project root and no overwrite of the active Adapter output. The live Adapter remains untouched. If no safe isolated in-root output can be established without colliding with protected/untracked content, pause and ask before creating it.
5. Do not run GitHub Actions. Do not enable `--stock-symbols`, restart/relogin, issue TRs, or capture Production data.

### Adapter hash result carried forward
The operator-supplied live binary hash remains `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`; no matching trusted build hash has been found in this source review. Its file timestamp being earlier than the new routes suggests a possible stale binary, but source-to-binary identity is still UNPROVEN. No additional binary/path search was performed.

### Safety / ownership
This is an additive source-review checkpoint. No source code/test was changed by this checkpoint and no tests/build were run by the connector. No Actions, main update/merge/force-push, PR state mutation, process control, deployment, login, stock subscription, TR/capture, orders, or execution setting change occurred. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false` and the four protected untracked directories.


## Checkpoint 49 — current branch review complete; local verification required before further source work (2026-10-13)

### Current findings
- Current feature-branch bridge/tests explicitly characterize startup cursor behavior, optional retained-event replay, empty-overflow continuity latching, sequence-gap detection, duplicate rejection, poison-event blocking, and fetch/runtime errors.
- The current bridge keeps its own `RESET_REQUIRED` after continuity loss, while shared downstream FeatureEngine/runtime policy can still treat some `DEGRADED` events as accepted and advance the latest stock snapshot. This is documented by the test `test_gap_event_can_advance_snapshot_under_current_degraded_policy`.
- Decisions about recovery/reseed evidence and whether to separate latest observation from continuity-safe feature state are still proposal-only. No implementation change is approved by this review.
- Current process evidence: Adapter PID 3052, in-root executable last written 2026-10-02, SHA-256 `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`, command line without `--stock-symbols`. No recorded build hash matched; live binary-to-source identity and stock route 404 root cause remain UNPROVEN.

### Next local action — operator gate
Before any further code change, run the baseline and regression commands locally only in `D:\\chatgpr\\AI-Kiwoom-Gateway`. The GitHub connector did not execute these commands.

First inspect only tracked Git metadata and root status:
```powershell
Set-Location "D:\chatgpr\AI-Kiwoom-Gateway"
git branch --show-current
git rev-parse HEAD
git status --short --branch
git diff --check
```
Preserve and do not open, enumerate, move or delete these four known untracked directories:
`AI-Kiwoom-Gateway-PR6-Validation-HEAD-20261012/`,
`AI-Kiwoom-Gateway-PR6-Validation/`,
`AI-Kiwoom-Gateway-local-preserve-20261013/`,
`_backups/`.

If branch/tracked working tree is as expected and there are no tracked modifications, synchronize the existing checkout only with strict fast-forward after checking that remote changes will not overwrite local tracked work. Then set the session import path and run the 12-file suite documented in Checkpoint 30, capturing HEAD before/after and exact test totals. Do not use another clone or a temp directory. If any tracked modifications exist, stop and report before pull or test.

After Python passes, a Windows x86 structural publish/self-test is optional but useful only if its output is strictly isolated inside the authorized repository and does not collide with the active Adapter output or any protected/untracked content. Do not rerun or replace the active binary; do not use `--login` or `--stock-symbols`. If an isolated in-root output path cannot safely be created without risk, ask before proceeding.

### No automatic behavior changes
Do not change v0.1 contract, quality weights, continuity latch/reset policy, snapshot advancement, Consumer entrypoint, stock subscription defaults, unknown FID 1314–1316 semantics, or the active processes. No Actions, PR mutation, main update/merge, deployment, login, subscription/TR/production capture or orders. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.

### Validation status
- GitHub documentation backup: completed in this checkpoint.
- GitHub source review: completed for the current bridge, continuity tests, policy proposal, FID audit, and runtime evidence checklist.
- Local tests/build: **not run by this checkpoint**; operator execution is required because results must be tied to the authorized Windows checkout and exact HEAD.
