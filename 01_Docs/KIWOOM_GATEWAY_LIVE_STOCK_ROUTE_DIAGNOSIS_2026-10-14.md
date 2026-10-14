# AI-Kiwoom-Gateway — Live Stock Route Diagnosis Handoff (2026-10-14)

## Scope and safety
Docs-only checkpoint based on operator-provided PowerShell output. No source files or runtime files were changed by these checks. No Adapter/Consumer restart, stock registration, live order, GitHub Actions run, merge, force-push, or main-branch update was performed.

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Branch: `test/stock-ingestion-runtime-20261013`
- Local HEAD reported by operator: `7f06cb324ce380bafabf06acd5d5a69c77827191`
- Remote branch HEAD observed before this backup: `749aa7dda41d22d1762e63402be69262b056924e`
- Local and remote HEADs differ. Do not pull, reset, checkout, or push until history and local uncommitted changes are deliberately reconciled.
- Authorized local root only: `D:\\chatgpr\\AI-Kiwoom-Gateway`.
- Preserve all local untracked validation/backup paths; do not inspect protected directories, delete artifacts, or overwrite the operational Adapter.
- Maintain read-only safety: `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.

## Confirmed live process
Operator ran a read-only CIM process query.

- PID: `10532`
- Executable: `D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`
- Arguments: `--bind 127.0.0.1 --port 18765 --login --research-history-probe`
- `--stock-symbols` is absent. This means the current process was not given the explicit stock-symbol list; it does not by itself explain HTTP 404 responses.
- Operational EXE: 115,712 bytes; SHA-256 `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`.
- Isolated publish EXE previously had the same SHA-256 and length. This establishes byte identity of those EXE files only, not the source commit or DLL identity.

## Operational managed-file metadata
Read-only hash query returned:

| File | Length | SHA-256 | LastWriteTimeUtc shown |
|---|---:|---|---|
| `AI.Kiwoom.OpenApi.WindowsAdapter.dll` | 66,560 | `4B4C3DE063A14258E85A769A4C05CD142F1595427D3C4734A47E69163430CC27` | 2026-10-10 03:51:56 |
| `AI.Kiwoom.OpenApi.WindowsAdapter.deps.json` | 42,536 | `CF3FF4E71CA3F464B363FCB2740E5B211E7CCA72E9DFB64A777C5290C48AE7F4` | 2026-09-24 11:42:49 |
| `AI.Kiwoom.OpenApi.WindowsAdapter.runtimeconfig.json` | 382 | `A4D5322718EE83E4D6401FB0CC5D8ECFE04335ABBBA1A8412FFD7342460873E0` | 2026-10-02 04:01:29 |

Timestamps alone do not prove a binary mismatch. The operational DLL has not yet been compared with the DLL in the known isolated publish directory.

## Live GET-only endpoint observations
Most recent operator-provided GET results:

- Adapter `GET /status`: HTTP 200, state READY, OCX created, connected, execution disabled. Futures real-time callbacks were active (counter 27,385 in that snapshot); last callback type was futures order-book data. This does not prove stock subscription.
- Adapter `GET /stocks/realtime/status`: HTTP 404.
- Adapter `GET /stocks/realtime/latest`: HTTP 404.
- Adapter `GET /stocks/realtime/events?after_sequence=0&limit=5`: HTTP 404.
- Consumer `GET /health`: HTTP 200, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, `feature_usage_class=RESEARCH`.
- Consumer `GET /v1/quality/stock/005930`: HTTP 200, `events=[]`, `continuity_status=UNKNOWN`, no computed microstructure values.
- Consumer `GET /v1/bundle/stock/005930`: HTTP 404.

## Source evidence from local checkout
Operator used `Select-String` on tracked source files:

- `LocalStatusServer.cs` defines dispatch entries for `/stocks/realtime/status`, `/stocks/realtime/latest`, and `/stocks/realtime/events`, with explicit known-path handling for those routes.
- `AdapterOptions.cs` parses `--stock-symbols`; default list is empty.
- `OpenApiHostForm.cs` calls stock `SetRealReg` only when `_options.StockSymbols.Length > 0`; futures registration is a separate path.
- `Program.cs` constructs `StockRealtimeEventStore(options.StockSymbols)` and passes it to `LocalStatusServer`.
- `git status --short -- <four source files>` returned no changes.
- `git log -5 -- LocalStatusServer.cs` shows `f450bdd feat(adapter): expose localhost stock realtime routes` at `2026-10-13T14:50:54+09:00`.
- Local HEAD reported: `7f06cb324ce380bafabf06acd5d5a69c77827191`.

## Isolated build and self-test already completed
A prior operator-run isolated x86 publish using .NET SDK `6.0.417` succeeded with exit code 0. The isolated executable's `--self-test` passed with exit code 0 and reported:
```text
OPENAPI_ADAPTER_SELF_TEST_PASS
execution_enabled=false
localhost_only=true
entrypoint_sta=true
ocx_instantiated=false
futures_fid_registry=true
realtime_extractor=true
realtime_buffer=true
stock_fid_registry=true
stock_realtime_opt_in=true
stock_event_buffer=true
```
This is a structural self-test only. Actual OCX login, stock subscription, stock callbacks, live stock routes, Consumer ingestion and stock bundle remain unverified.

## Follow-up evidence (2026-10-14, operator-provided)

After the preceding checkpoint, the operator compared the exact operational and isolated managed DLL files and checked their path strings.

| File | Length | SHA-256 |
|---|---:|---|
| Operational DLL (`05_Adapters/.../bin/Release/.../AI.Kiwoom.OpenApi.WindowsAdapter.dll`) | 66,560 | `4B4C3DE063A14258E85A769A4C05CD142F1595427D3C4734A47E69163430CC27` |
| Isolated publish DLL (`09_Validation/adapter-isolated-cs0579-20261014-a/publish/AI.Kiwoom.OpenApi.WindowsAdapter.dll`) | 79,360 | `26B768B08109BE02DDFB6CE2B72BEF4DC1CE4503789952975EB03584E526A185` |

A byte-string scan showed all three route literals (`/stocks/realtime/status`, `/stocks/realtime/latest`, `/stocks/realtime/events`) absent from the operational DLL under both UTF-8 and UTF-16 scanning, while present in the isolated DLL under UTF-16 scanning. This is direct evidence that these managed binaries differ and that the isolated DLL contains the route literals while the operational DLL does not. String presence alone does not prove that a route is registered at runtime.

A read-only process query again identified PID `10532`, created `2026-10-14 12:02:21`, running the operational EXE with `--bind 127.0.0.1 --port 18765 --login --research-history-probe`; `--stock-symbols` remains absent. `Get-Process -Module` did not list `AI.Kiwoom.OpenApi.WindowsAdapter.dll`. This is inconclusive for a managed .NET assembly and does not establish that the DLL is unloaded.

No operational files were modified and no process was restarted. Do not replace the operational DLL or restart the service until the deployment/build source is reconciled.

## Current diagnosis
Two separate issues must not be conflated:

1. **Stock registration is not configured in the running process** because `--stock-symbols` is absent. That is consistent with the empty Consumer stock stream.
2. **HTTP route behavior differs from the checked source**: the source defines stock routes, but the running process returns 404. The EXE hash match does not establish the loaded DLL's source provenance. DLL identity remains the next discriminating check.

No definitive root cause is established yet. Do not restart the running Adapter or add `--stock-symbols` as a diagnostic shortcut.

## Next step — compare the known isolated DLL to the operational DLL
Use only the two explicit file paths below; do not enumerate or inspect any other validation/backup directories. This is a read-only hash check and does not execute either file.

```powershell
$ErrorActionPreference = "Stop"
$Operational = "D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.dll"
$Isolated = "D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\adapter-isolated-cs0579-20261014-a\\publish\\AI.Kiwoom.OpenApi.WindowsAdapter.dll"

foreach ($Path in @($Operational, $Isolated)) {
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) {
        Write-Output "NOT FOUND: $Path"
        continue
    }

    $File = Get-Item -LiteralPath $Path
    [PSCustomObject]@{
        Path = $Path
        Length = $File.Length
        LastWriteTimeUtc = $File.LastWriteTimeUtc
        SHA256 = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash
    } | Format-List
}
```

Interpretation:
- Different DLL hashes prove the managed binaries differ; next compare the isolated DLL against the local source revision and keep live deployment untouched.
- Matching DLL hashes prove file identity only; the HTTP 404 still needs a safe explanation, and the live process still lacks the stock-symbol option.
- Missing isolated DLL means stop and report it; do not search through or enumerate other validation folders.

## Do not do yet
- Do not modify tracked product source or `10_Ops/scripts/start_gateway.ps1`.
- Do not commit local uncommitted edits or try to reconcile local/remote histories without explicit review.
- Do not overwrite the live EXE/DLL, restart Adapter/Consumer, or run with `--login --stock-symbols`.
- Do not use GitHub Actions; quota was previously exhausted.


## Follow-up chronology confirmed by operator (2026-10-14)

- Exact route implementation commit: `f450bdd6dc49c0769014b8d0a0b1970f729af670`, dated `2026-10-13T14:50:54+09:00`; `LocalStatusServer.cs` last changed in that commit.
- The tracked project file `KiwoomOpenApiWindowsAdapter.csproj` last changed at commit `386f3f7` dated `2026-09-24T20:40:25+09:00`; project targets `net6.0-windows`, `win-x86`, self-contained.
- Operator's file timestamps: `LocalStatusServer.cs` 2026-10-13 05:58:31 UTC; operational EXE 2026-10-02 03:56:50 UTC; operational DLL 2026-10-10 03:51:56 UTC; deps file 2026-09-24 11:42:49 UTC.
- The launch script `10_Ops/scripts/start_gateway.ps1` constructs adapter arguments and records the process, but the selected grep output did not show a literal executable path, explicit `--stock-symbols`, or build/publish command. This limited grep is not proof that the script cannot resolve the path indirectly.
- Together with the prior hash and route-string scan, the evidence strongly supports the operational EXE/DLL output being stale relative to the route implementation committed on Oct 13. Do not overwrite runtime files yet; first inspect the launch script's path resolution and define a controlled deployment/rollback plan.
- Local HEAD remains `7f06cb324ce380bafabf06acd5d5a69c77827191`; local modifications and all untracked validation/backup paths remain untouched. No Actions, restart, registration, source change, or deployment was performed.


## Follow-up launcher path resolution (operator-provided, 2026-10-14)

The operator read lines 1-100 of `10_Ops/scripts/start_gateway.ps1`. The launcher obtains `$repo` from `Get-OpsRepoRoot`, loads `$config` via `Get-OpsConfig $repo`, then resolves the executable from `$config.adapter.exe_relative_path` using `Resolve-RepoRelativePath`. It starts the Adapter only if managed-process state is not RUNNING and the configured port is not already occupied. The current process was independently confirmed running, so this launcher path has not been shown to be the source of the existing PID's executable path.

The launch script contains no literal Adapter EXE path in the shown excerpt; therefore next read-only check should inspect only the resolver and config-loading function definitions in `10_Ops/scripts/Ops.Common.ps1`, and the specific `adapter.exe_relative_path` value from the tracked ops config. Do not output credentials/secrets, mutate configuration, or restart the process.

The launch script also includes a session-scoped `PYTHONPATH` adjustment for Consumer startup, restoring the previous environment value in a `finally` block; preserve the existing local modification. Local HEAD and all untracked validation/backup paths remain untouched.


## Follow-up configuration/path result (operator-provided, 2026-10-14)

- `Get-OpsRepoRoot` resolves the repository root from the scripts folder. `Get-OpsConfig` reads `10_Ops/config/ops_config_v0.1.json`. `Resolve-RepoRelativePath` joins `adapter.exe_relative_path` to that root.
- The tracked config at local HEAD sets `adapter.exe_relative_path` to `05_Adapters/kiwoom_openapi_windows/bin/Release/net6.0-windows/win-x86/AI.Kiwoom.OpenApi.WindowsAdapter.exe`, the same operational executable path already reported by PID 10532.
- The launcher starts a new Adapter only if its managed process state is not RUNNING and the port is not already occupied; it does not build or publish the Adapter in the shown start path. This explains how a previously built artifact can remain in service, but does not alone establish when or how the current artifact was built.
- Next local check should read only the current working-tree `adapter.exe_relative_path` value and confirm its resolved path, then inspect any tracked build/publish automation references without running them. Do not display other config values, change config, overwrite binaries, restart services, or touch untracked validation/backup directories.


## Follow-up: configured runtime path and tracked build automation (operator-provided, 2026-10-14)

- Current working-tree `10_Ops/config/ops_config_v0.1.json` resolves `adapter.exe_relative_path` to `D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`; `Test-Path` returned true.
- `git diff -- 10_Ops/config/ops_config_v0.1.json` was empty, so this tracked config has no working-tree diff.
- Tracked `HEAD` grep found `dotnet publish` instructions in the Adapter README and historical handoff documentation, but no separate tracked `.ps1`, `.yml`, `.yaml`, or `.json` build/publish automation reference from the specified search. This bounded search does not prove no other untracked/private build mechanism exists.
- The current launch script does not publish/build the Adapter in its shown startup flow. It resolves and launches the configured existing EXE. Existing process PID 10532 was already running; do not relaunch or restart it as part of this investigation.
- Next discriminating read-only check: compare hashes/lengths of only the known named runtime companion files (EXE, DLL, `.deps.json`, `.runtimeconfig.json`) between the operational output directory and the exact isolated publish directory. Do not enumerate either directory, inspect other untracked paths, copy files, build, or restart.


## Final four-artifact comparison (operator-provided, 2026-10-14)

The operator compared only the four named files in the operational output directory and the known isolated publish directory:

| Artifact | Operational | Isolated | Result |
|---|---|---|---|
| `AI.Kiwoom.OpenApi.WindowsAdapter.exe` | 115,712 bytes; SHA-256 `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A` | same size and SHA-256 | Byte-identical |
| `AI.Kiwoom.OpenApi.WindowsAdapter.dll` | 66,560 bytes; SHA-256 `4B4C3DE063A14258E85A769A4C05CD142F1595427D3C4734A47E69163430CC27` | 79,360 bytes; SHA-256 `26B768B08109BE02DDFB6CE2B72BEF4DC1CE4503789952975EB03584E526A185` | Different; only artifact among these four that differs |
| `AI.Kiwoom.OpenApi.WindowsAdapter.deps.json` | 42,536 bytes; SHA-256 `CF3FF4E71CA3F464B363FCB2740E5B211E7CCA72E9DFB64A777C5290C48AE7F4` | same size and SHA-256 | Byte-identical |
| `AI.Kiwoom.OpenApi.WindowsAdapter.runtimeconfig.json` | 382 bytes; SHA-256 `A4D5322718EE83E4D6401FB0CC5D8ECFE04335ABBBA1A8412FFD7342460873E0` | same size and SHA-256 | Byte-identical |

Combined with the earlier route-literal scan, the evidence now isolates the known artifact mismatch to the main managed Adapter DLL: the operational DLL lacks all three stock route literals, while the isolated DLL contains them. The executable host, dependency manifest and runtime config are byte-identical between the two output directories. This strongly supports the stale main DLL as the cause of the route mismatch, but does not alone establish that replacing the DLL is operationally safe or prove the runtime's loaded image.

**Do not copy the isolated DLL over the live file yet.** PID `10532` is running, and Windows may lock loaded assemblies; replacement would also require a controlled restart to take effect. The next phase must be an explicit deployment-preflight/rollback plan, a backup of the exact operational DLL in an approved location, and approval before any live replacement or restart. Preserve the operational state and all untracked directories; no source/runtime files were changed during this comparison.


## Deployment preflight hashes verified (operator-provided, 2026-10-14)

The read-only three-file preflight completed successfully:

- Operational DLL: 66,560 bytes; SHA-256 `4B4C3DE063A14258E85A769A4C05CD142F1595427D3C4734A47E69163430CC27`.
- Backup DLL: 66,560 bytes; the same SHA-256 as the operational DLL, confirming byte-identical backup.
- Isolated candidate DLL: 79,360 bytes; SHA-256 `26B768B08109BE02DDFB6CE2B72BEF4DC1CE4503789952975EB03584E526A185`.

This confirms the backup and candidate hashes match the previously recorded values. It does not authorize deployment or prove the candidate has been validated against a live OCX/login/stock subscription/Consumer-ingestion flow. The Adapter process remains PID `10532` with `--bind 127.0.0.1 --port 18765 --login --research-history-probe`. No DLL replacement or restart was performed. Await explicit user authorization and a planned maintenance window before any live deployment.


## Post-recovery runtime status (operator-provided, 2026-10-14)

After the failed candidate deployment/restart attempt, the operator confirmed the operational DLL and backup both had the original SHA-256 `4B4C3DE063A14258E85A769A4C05CD142F1595427D3C4734A47E69163430CC27`, and the Adapter process list was empty. The original executable was then started using a corrected argument variable. Its subsequent `/status` response showed `State=READY`, `OcxCreated=true`, `Connected=true`, `ExecutionEnabled=false`, `BindHost=127.0.0.1`, `Port=18765`, `ServerType=PRODUCTION`, `RealtimeRegistered=true`, `SetRealRegReturnCode=0`, `RawRealtimeCallbackCount=619`, last callback type `선물호가잔량`, and `LastError=null`. Consumer `/health` returned `status=READY`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, and `feature_usage_class=RESEARCH`.

The stock-route check was not executed because the PowerShell loop was piped directly to `Out-String`, causing a parser error. Therefore stock route HTTP status and actual stock-event ingestion remain unverified. This record does not claim stock functionality is restored.


## Stock route recheck after rollback (operator-provided, 2026-10-14)

After the first deployment attempt failed at `Start-Process -ArgumentList $Args` (PowerShell automatic variable collision), the exception handler restored the original operational DLL. The operator verified the operational DLL and backup both match the original SHA-256 `4B4C3DE063A14258DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`; the Adapter was then restarted with the original DLL and reported READY/connected with futures callbacks. A subsequent route check returned HTTP 404 for all three endpoints: `/stocks/realtime/status`, `/stocks/realtime/latest`, and `/stocks/realtime/events?after_sequence=0&limit=5`. This is consistent with the original DLL being restored. The candidate DLL has not yet been successfully started or tested at runtime. Do not claim route repair until a corrected deployment attempt verifies HTTP 200 and records the resulting DLL hash, Adapter status and Consumer health.


## Candidate DLL deployed; routes respond; login pending (operator-provided, 2026-10-14)

The operator's latest run installed the isolated candidate DLL with SHA-256 `26B768B08109BE02DDFB6CE2B72BEF4DC1CE4503789952975EB03584E526A185` and started Adapter PID `6360`. All three stock routes returned HTTP 200: `/stocks/realtime/status`, `/stocks/realtime/latest`, and `/stocks/realtime/events?after_sequence=0&limit=5`. Consumer `/health` returned `READY`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, `feature_usage_class=RESEARCH`.

Important: the final Adapter status in that run was still `State=LOGIN_REQUESTED`, `OcxCreated=true`, `Connected=false`, `RealtimeRegistered=false`, `RawRealtimeCallbackCount=0`, `ExecutionEnabled=false`, and `LastError=null`. The UI screenshot shows the Kiwoom login dialog. Thus HTTP route availability is repaired, but login, real-time callback flow, and actual stock data ingestion are not yet verified.

**Guard anomaly:** the transcript shows the old operational DLL hash guard and backup DLL hash guard each emitted a terminating error, yet the operator continued entering later script blocks interactively, and the candidate deployment proceeded. Treat the current operational DLL as the candidate, and do not assume the backup file still contains the original DLL without rechecking its hash. Do not rerun the deployment script. After login completes, inspect `/status`, the three stock route payloads, and Consumer health. Confirm or repair the original backup separately before any future rollback is needed.


## Post-login stock-route payload and Consumer health (operator-provided, 2026-10-14)

After login, Adapter `/status` reported `State=READY`, `OcxCreated=true`, `Connected=true`, `ExecutionEnabled=false`, `ServerType=PRODUCTION`, futures `RealtimeRegistered=true`, callback count `659`, latest callback `선물호가잔량`, and `LastError=null`.

All three stock routes return HTTP 200, but the payloads show that stock real-time registration is **disabled and no stock data has been ingested**:

- `/stocks/realtime/status`: `enabled=false`, `registered=false`, `symbols=[]`, `event_count=0`, `latest_sequence=null`, `execution_enabled=false`.
- `/stocks/realtime/latest`: `trade=null`, `orderbook=null`.
- `/stocks/realtime/events?after_sequence=0&limit=5`: `event_count=0`, `events=[]`, no sequence range, `overflow_detected=false`.
- Consumer `/health`: `status=READY`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, `feature_usage_class=RESEARCH`.

Conclusion: the candidate DLL fixed route availability, and the Adapter login/futures feed are healthy. Actual stock subscription/event flow is not enabled. The current launch arguments still omit `--stock-symbols`; do not enable stock registration blindly. Next safe step is to inspect the existing source/config/Consumer ingestion contract and determine the intended explicit stock opt-in plus verification endpoint. Keep execution disabled and Consumer read-only.



## Offline Consumer stock-ingestion integration test (operator-provided, 2026-10-14)

The operator ran the existing test file `08_Tests/integration/test_stock_runtime_ingestion.py` with `PYTHONPATH=04_Core/src` and a new, previously absent test temporary directory under the approved repository root.

Result:

```text
3 passed, 1 warning in 0.60s
STOCK_INGESTION_TEST_EXIT_CODE=0
```

The three tests cover: building a Consumer stock snapshot from synthetic normalized trade/order-book events; rejecting a blocked trade without overwriting the existing snapshot; and keeping snapshot/features unchanged for a blocked reset-required trade while retaining quality diagnostics. The only warning was a Starlette deprecation warning concerning `httpx` and `starlette.testclient`; it did not fail the tests.

This confirms the Consumer's offline synthetic-event ingestion/snapshot path passes its current tests. It does **not** prove live Adapter callbacks are being delivered to Consumer, that the live stock subscription is enabled, or that a live `005930` snapshot can be built. The previously observed live Adapter status still showed stock registration disabled, empty symbols, and zero stock events; do not infer that this changed from the offline test.

No live services were restarted, no stock registration was enabled, no runtime binary was changed by this test, and no GitHub Actions run was used. The next safe step is a read-only hash check of the operational DLL and its exact named backup, followed by deciding whether a controlled stock-opt-in test is appropriate. Do not replace binaries or change launch arguments without a reviewed plan.


## Operational DLL and backup rechecked; stock opt-in syntax confirmed (operator/source, 2026-10-14)

The operator's latest read-only hash check reports:

- Operational DLL exists and has candidate SHA-256 `26B768B08109BE02DDFB6CE2B72BEF4DC1CE4503789952975EB03584E526A185`.
- Named backup `AI.Kiwoom.OpenApi.WindowsAdapter.dll.pre-route-fix-20261014.bak` exists and retains original SHA-256 `4B4C3DE063A14258DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`.

The current operational binary is the candidate and the original backup remains intact according to these hashes.

Source inspection on the remote branch confirms `AdapterOptions.ParseStockSymbols` accepts 1–100 unique six-digit numeric symbols separated by commas; it rejects duplicates and invalid codes. `OpenApiHostForm.OnShown` calls `SetRealReg` for stock symbols only when `StockSymbols.Length > 0`, using stock screen `9201`, the stock FID list, and registration mode `0`. The source comment explicitly keeps stock real-time disabled unless an explicit symbol list is supplied. The existing invocation has not yet been shown to include `--stock-symbols`.

This confirms the mechanism to opt in, but does not authorize or prove the end-to-end Consumer ingestion route. Before any controlled opt-in test, confirm the intended target symbol(s) with the operator and inspect how the running Consumer obtains Adapter stock events; the Adapter's stock HTTP routes are read-only GET endpoints, and the offline test only exercised synthetic in-process events. Keep order execution disabled and Consumer read-only. No process was restarted and no launch arguments were changed during this inspection.


## Follow-up: startup configuration review and safe next-step (2026-10-14)

Read-only review of the current branch's tracked startup/config/source:

- `10_Ops/scripts/start_gateway.ps1` constructs Adapter arguments from the configured bind host and port and conditionally adds `--login` and `--research-history-probe`. It does **not** add `--stock-symbols`, and the tracked `10_Ops/config/ops_config_v0.1.json` currently has no stock-symbol opt-in field. The launcher starts the existing configured binary; its shown path does not build/publish the Adapter.
- `05_Adapters/kiwoom_openapi_windows/README.md` explicitly describes stock realtime as opt-in, disabled by default, and not yet validated against live OCX. It warns against launching with `--login --stock-symbols` on Production until the operator reviews the branch and local x86 build/self-test passes.
- `09_Validation/tools/run_consumer_api.py` constructs both the futures and stock Consumer bridges, then schedules both at FastAPI startup; the current live process command line shows this runner. Consumer `/health` does not expose bridge diagnostics, so successful bridge polling is still not directly confirmed through the health endpoint.
- Latest live evidence from the operator: Adapter PID `6360`, connected READY; futures callbacks active (`RawRealtimeCallbackCount=111313`, latest raw type `선물이론가`, key `A016C000`); `ExecutionEnabled=false`; launch arguments omit `--stock-symbols`. Stock status remains `enabled=false`, `registered=false`, empty `symbols`, `event_count=0`, and no sequence. Stock events endpoint returns an empty array. Consumer PID `21220` is READY and read-only; quality for `005930` has no events and `continuity_status=UNKNOWN`; its bundle endpoint returns HTTP 404 because no bundle is present.

### Current decision

Do not change live process arguments or restart either service as part of this checkpoint. The most likely immediate cause of the empty stock stream is the explicit stock subscription being disabled by omission of `--stock-symbols`; this is supported by the source's opt-in behavior and current process command line. The stock bridge's startup wiring exists in the checked runner source, but live bridge execution/polling has not been independently verified. No live 005930 ingestion has passed yet.

### Safe next implementation gate

Before altering startup code/config, review and document the exact proposed contract:

1. Keep the default empty stock-symbol list so existing production behavior is unchanged.
2. If a future opt-in config is implemented, require a deliberately populated, validated list of unique six-digit numeric symbols (the Adapter parser already defines the bounds/format), and make the generated command line visibly reflect the explicit opt-in. Never infer a symbol from the current consumer query.
3. Keep stock realtime registration separate from trading permissions; retain `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.
4. Before any live run, confirm the operator-authorized symbol(s), build/publish and run the structural self-test in an isolated output, verify hashes and a reversible backup, then obtain a controlled deployment/restart decision. The candidate DLL currently in the operational output is recorded as SHA-256 `26B768B08109BE02DDFB6CE2B72BEF4DC1CE4503789952975EB03584E526A185`; the named original DLL backup is recorded as SHA-256 `4B4C3DE063A14258DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`. Recheck both before any later replacement/rollback.
5. Define pass criteria: Adapter stock status shows enabled/registered and the intended symbol list; adapter event cursor advances with trade/orderbook events; Consumer quality gets events with an explicitly reviewed continuity status; a Consumer bundle is produced; all read-only/execution flags remain safe. HTTP 200 route checks alone are insufficient.

No source/config files, processes, or runtime binaries were changed as part of this checkpoint. No orders, stock registration, restart, GitHub Actions run, `main` update, merge, or local history reconciliation was performed.
