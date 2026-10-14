# AI-Kiwoom-Gateway Backup / Handoff — 2026-10-14 (Build Failure Checkpoint)

## Scope and repository safety
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Source branch snapshot: `test/stock-ingestion-runtime-20261013`
- Snapshot base observed on GitHub: `472365d611a1a605278b980f24722c16b6f4d87b`
- This checkpoint is created on the separate backup branch `backup/stock-optin-build-failure-20261014`.
- Do not merge this branch, update `main`, force-push, or reconcile remote/local history.
- GitHub Actions quota is exhausted; do not trigger Actions.
- Local working tree was not accessed or modified by this checkpoint.

## Goal
Implement default-off explicit opt-in for Adapter real-time stock symbols through:
1. `10_Ops/config/ops_config_v0.1.json`: `adapter.stock_symbols`, default empty array.
2. `10_Ops/scripts/start_gateway.ps1`: strict validation, and pass `--stock-symbols` only when non-empty.
3. Add tests proving missing/empty default-off behavior, valid symbol serialization, invalid-type/format/duplicate/count rejection, login independence, and safety invariants.
4. Document that the opt-in activates data subscription only and does not authorize trading.

## Local working tree last reported — not a clean/synced state
- Local branch last reported: `test/stock-ingestion-runtime-20261013`
- Local HEAD last reported: `7f06cb324ce380bafabf06acd5d5a69c77827191`
- Remote branch has documentation commits not present in that local HEAD; **do not pull/reset/checkout over local work**.
- Preserve the pre-existing uncommitted Consumer PYTHONPATH change in `10_Ops/scripts/start_gateway.ps1`: session-scoped `PYTHONPATH` prefix for `04_Core\src`, restoring/removing the previous value in `finally`.
- Preserve `10_Ops/scripts/start_gateway.ps1.pre-pythonpath-20261014_122001.bak`.
- Preserve all untracked validation/backup artifacts; no cleanup.
- A new local edit was reported during this work: `10_Ops/config/ops_config_v0.1.json` now has `adapter.stock_symbols: []` (exactly one added line; LF working file).
- The same local launcher file now contains the stock-symbols validation/argument block (about 29 added lines) in addition to the earlier PYTHONPATH modification. These are local-only and have not been committed/pushed by this checkpoint.

## Launcher block last reported locally
After the Adapter bind/port argument array:
```powershell
# Stock realtime subscriptions are explicit opt-in.
$stockSymbolsProperty = $config.adapter.PSObject.Properties["stock_symbols"]
$stockSymbols = @()

if ($null -ne $stockSymbolsProperty) {
    $configuredSymbols = $stockSymbolsProperty.Value
    if ($configuredSymbols -isnot [System.Array]) {
        throw "adapter.stock_symbols must be an array"
    }
    if ($configuredSymbols.Count -gt 100) {
        throw "adapter.stock_symbols cannot contain more than 100 symbols"
    }

    $seenSymbols = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::Ordinal)
    foreach ($symbol in $configuredSymbols) {
        if ($symbol -isnot [string] -or $symbol -cnotmatch '^[0-9]{6}$') {
            throw "Invalid stock symbol; expected exactly six numeric digits"
        }
        if (-not $seenSymbols.Add($symbol)) {
            throw "Duplicate stock symbol: $symbol"
        }
        $stockSymbols += $symbol
    }
}

if ($stockSymbols.Count -gt 0) {
    $args += @("--stock-symbols", ($stockSymbols -join ","))
}
```
Existing login and research-history flag logic is intended to remain unchanged. Preserve the Consumer PYTHONPATH block exactly.

## Safety configuration last checked
- `mode=READ_ONLY`
- `auto_start=false`
- `openapi_login=MANUAL_INTERACTIVE`
- `execution_enabled=false`
- `orders_authorized=false`
- Adapter/Consumer binds remain localhost.
- No symbols are authorized for a live subscription by this backup checkpoint.

## Source review findings
- Adapter `AdapterOptions.Parse` already supports explicit `--stock-symbols` opt-in; accepts 1–100 unique six-digit numeric codes.
- Empty/default list preserves disabled state.
- `OpenApiHostForm` calls `SetRealReg` only for a non-empty symbol list; removal is also conditional.
- `Program.cs` handles `--self-test` before WinForms/OpenAPI initialization.
- Adapter self-test source asserts default-off, parsing, rejection of invalid symbol, registry/extraction/buffer behavior, and safe self-test diagnostics.
- This is static source inspection only, not proof of live stock ingestion.

## Build validation failure — exact results reported by operator
### First normal build
Command: `dotnet build 05_Adapters\kiwoom_openapi_windows -c Release`
- Failed with 9 CS0579 duplicate assembly attribute errors in generated framework and assembly info files under `obj\Release\net6.0-windows\win-x86`.
- Executable was absent; subsequent attempted self-test failed to locate/load an executable. **The self-test did not run.**

### Compile input diagnosis
A diagnostic log was created locally:
`09_Validation\adapter-msbuild-diagnostic-20261014.log`
A diagnostic `CoreCompile` invocation showed a Compile input list containing generated C# files from:
`_validation\adapter-selftest\obj\Release\net6.0-windows\win-x86\`
including `.NETCoreApp,Version=v6.0.AssemblyAttributes.cs`, `KiwoomOpenApiWindowsAdapter.AssemblyInfo.cs`, and `KiwoomOpenApiWindowsAdapter.GlobalUsings.g.cs`.
This establishes that nested validation generated files were included in Compile items and is a plausible cause of the initial duplicate attributes.

### Build with a project-folder exclude
Command tried:
`dotnet build $project -c Release "-p:DefaultItemExcludesInProjectFolder=_validation/**"`
- The duplicate-attribute errors did not appear in that output.
- Build instead failed when copying apphost because destination executable was in use by PID 6360.
- No self-test was run.
- Do not terminate or restart PID 6360.

### Isolated build failure — latest
The isolated build attempted output and intermediate paths under:
`09_Validation\adapter-build-isolated-20261014\obj` and `...\bin`, with:
`-p:BaseIntermediateOutputPath=...`
`-p:MSBuildProjectExtensionsPath=...`
`-p:BaseOutputPath=...`
`-p:DefaultItemExcludesInProjectFolder=**/_validation/**`
- Failed with the same 9 CS0579 duplicate assembly attribute errors, now reporting the isolated output's generated `.NETCoreApp,Version=v6.0.AssemblyAttributes.cs` and `KiwoomOpenApiWindowsAdapter.AssemblyInfo.cs`.
- `--self-test` did not run.
- Possible explanation to check: overriding `BaseIntermediateOutputPath` may remove the default `obj/**` compile exclusion while old generated `obj` files remain beneath the project; confirm the full Compile input list before another build.
- Do not delete any old/new validation files to attempt cleanup.

## Active runtime process — must preserve
Latest local read-only process inspection reported one Adapter process:
- PID 6360
- EXE: `D:\chatgpr\AI-Kiwoom-Gateway\05_Adapters\kiwoom_openapi_windows\bin\Release\net6.0-windows\win-x86\AI.Kiwoom.OpenApi.WindowsAdapter.exe`
- args: `--bind 127.0.0.1 --port 18765 --login --research-history-probe`
- no `--stock-symbols`
- process created 2026-10-14 13:23:21 local.
Do not kill/restart/relaunch it, replace its files, or register symbols.

## Previous live status reported in documentation (must recheck before relying on it)
- Adapter status was READY/connected, futures realtime active; stock realtime disabled/unregistered, empty symbols, zero events.
- Consumer PID previously 21220; health READY and `read_only=true`, `execution_enabled=false`.
- `/v1/quality/stock/005930` had no events/continuity UNKNOWN; `/v1/bundle/stock/005930` returned 404.
- Offline synthetic integration test:
  `PYTHONPATH=04_Core/src python -m pytest -q 08_Tests/integration/test_stock_runtime_ingestion.py --basetemp 09_Validation/consumer-stock-ingestion-offline-20261014`
  yielded 3 passed, 1 Starlette/httpx deprecation warning. This does not validate live OCX ingestion.

## Local next steps (operator-run only)
1. Read-only inspect the complete MSBuild Compile items with the current and nested obj/validation generated files; identify exactly which duplicate generated attribute source paths are included.
2. Do not override `BaseIntermediateOutputPath` again until the source list and default excludes are understood. Prefer a build with default intermediate paths plus a targeted compile exclusion, and use a distinct output path only if that does not pull nested generated C# into the source glob. If building into a fresh isolated output still uses the active EXE or requires stopping the active PID, stop and report rather than disrupting it.
3. If the build succeeds, verify the built EXE path and then run only `--self-test`; confirm it returns before OpenAPI/WinForms initialization. Never pass `--login` or real stock symbols in self-test.
4. Add/execute focused offline tests for JSON default-off and launcher validation. Avoid repeating the already passed offline Consumer test unless related code changes.
5. Review `git diff --check`, the exact two-file diff and safety values. Preserve local PYTHONPATH change and all backups/validation artifacts.
6. No runtime deployment, DLL swap/rollback, Adapter/Consumer restart, live stock subscription, order execution, GitHub Actions, merge, or main update without explicit separate authorization.

## GitHub checkpoint facts
- Issue #9 already exists: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/9
- Implementation plan: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/test/stock-ingestion-runtime-20261013/01_Docs/KIWOOM_GATEWAY_STOCK_OPTIN_IMPLEMENTATION_PLAN_2026-10-14.md
- Handoff document: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/test/stock-ingestion-runtime-20261013/01_Docs/AI_KIWOOM_GATEWAY_HANDOFF_2026-10-14_NEXT_CHAT.md
- No local file was uploaded here; GitHub branch contains a Markdown backup checkpoint only.
