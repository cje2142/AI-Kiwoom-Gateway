# AI-Kiwoom-Gateway — Session Handoff and Build Failure Findings (2026-10-14)

## Purpose
Docs-only handoff for the next chat. Records operator-provided PowerShell output and the current validation blocker. No product source fix is applied by this note.

## Repository and branch
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Working branch: `test/stock-ingestion-runtime-20261013`
- Do not merge this branch wholesale: it was previously reported as 113 commits ahead of `main`, 0 behind. `main` must not be changed.
- Previously recorded docs-only commits on this branch:
  - `7f06cb324ce380bafabf06acd5d5a69c77827191` — `01_Docs/KIWOOM_GATEWAY_GITHUB_REVIEW_BACKUP_2026-10-14.md`
  - `22a71695104935bafa64aa37c5ad7bfe02e7fbe1` — `01_Docs/KIWOOM_GATEWAY_LIVE_GET_DIAGNOSTICS_2026-10-14.md`
  - `f3e7c4e52e8593298609645cb78a644d9cab6b1c` — `01_Docs/KIWOOM_GATEWAY_PID4_DIAGNOSTIC_2026-10-14.md`
  - `b50e4917722890ae13c174d224f9327ef81b9e01` — `01_Docs/KIWOOM_GATEWAY_LIVE_ADAPTER_HTTP_SYS_DIAGNOSTIC_2026-10-14.md`
- This note is intended to be an additional docs-only commit on the same feature branch. Confirm the resulting commit SHA from GitHub after creation.

## Hard local-access and preservation rules
- Only authorized local root: `D:\\chatgpr\\AI-Kiwoom-Gateway` and descendants.
- Do not inspect, enumerate, copy, alter, or delete any path outside that root without explicit permission.
- Preserve these untracked/protected directories without opening or enumerating them:
  - `AI-Kiwoom-Gateway-PR6-Validation-HEAD-20261012/`
  - `AI-Kiwoom-Gateway-PR6-Validation/`
  - `AI-Kiwoom-Gateway-local-preserve-20261013/`
  - `_backups/`
- Preserve all other untracked validation directories as well; do not delete them.
- No GitHub Actions: usage quota was exhausted. Do not launch/re-run workflows.
- No force-push, no change to `main`, no merge, and no PR state changes.
- No live orders. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- User prefers operator-run PowerShell commands and will return output; do not use remote/local desktop tools.

## Consumer launch fix: operator-verified
- Consumer previously failed with `ModuleNotFoundError: No module named 'ai_kiwoom_gateway.consumer.openapi_stock_bridge'`.
- The module exists under `04_Core\\src\\ai_kiwoom_gateway\\consumer\\openapi_stock_bridge.py`; import succeeds when `PYTHONPATH=D:\\chatgpr\\AI-Kiwoom-Gateway\\04_Core\\src`.
- Operator backed up `10_Ops/scripts/start_gateway.ps1` to `10_Ops/scripts/start_gateway.ps1.pre-pythonpath-20261014_122001.bak` and edited the Consumer launch block to temporarily set/restore `PYTHONPATH`.
- PowerShell parser check returned `PARSE_OK`; `git diff --check` showed only an LF-to-CRLF warning.
- Direct invocation was blocked by PowerShell execution policy. Running `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\\10_Ops\\scripts\\start_gateway.ps1"` succeeded without changing persistent policy:
  - Overall `READY`
  - Adapter process `RUNNING`
  - OpenAPI Connected `True`
  - Consumer process `RUNNING`
  - Consumer health `READY_NO_DATA`
  - ExecutionEnabled `false`
- Managed Consumer PID reported as 21220, port 18766 owner 21220. Health response retains read-only safety fields.
- Do not commit the local PowerShell script edit or its backup without reviewing the current diff/status first.

## Adapter stock realtime status
- Source contains `--stock-symbols` parsing in `AdapterOptions.cs`, stock event store setup in `Program.cs`, stock realtime registration in `OpenApiHostForm.cs`, and routes in `LocalStatusServer.cs`.
- `ops_config_v0.1.json` has no stock-symbols setting. Current running Adapter command line previously observed:
  `AI.Kiwoom.OpenApi.WindowsAdapter.exe --bind 127.0.0.1 --port 18765 --login --research-history-probe`
  It does not include `--stock-symbols`, so stock subscription is not configured in that running process.
- Live GET checks: `/status` returns 200, but `/stocks/realtime/status`, `/stocks/realtime/latest`, and `/stocks/realtime/events?after_sequence=0&limit=5` return 404.
- Live `/status` had shown `State=READY`, `OcxCreated=true`, `Connected=true`, `ExecutionEnabled=false`, `RealtimeRegistered=true`, with callbacks reported as futures quote data. `RealtimeRegistered=true` does not prove stock registration.
- HTTP.sys diagnostics associated the active queue with the Adapter executable under the existing `bin\\Release\\net6.0-windows\\win-x86` path; TCP listener PID 4 is consistent with HTTP.sys. This does not prove the binary matches current source.
- README explicitly says stock realtime is opt-in, unvalidated against a live OCX session, and not to launch `--login --stock-symbols` on Production until reviewed and local x86 build plus `--self-test` pass.
- Do not restart/relaunch the live Adapter with stock symbols yet.

## Adapter isolated build blocker — current findings
- Project: `05_Adapters/kiwoom_openapi_windows/KiwoomOpenApiWindowsAdapter.csproj`
- Targets `net6.0-windows`, RID `win-x86`, self-contained x86.
- `Program.cs --self-test` is designed to exit before application initialization, server/form creation, or OCX instantiation. It still must only be run after a valid isolated x86 publish.
- Existing `bin/Release/net6.0-windows/win-x86` is the live executable output and must not be overwritten.
- Publish attempts into isolated locations failed with duplicate generated attributes `CS0579` (including `TargetFrameworkAttribute`, `AssemblyCompanyAttribute`, `AssemblyVersionAttribute`, `TargetPlatformAttribute`).
- Latest operator-provided evidence:
  - Generated C# files exist under `05_Adapters/kiwoom_openapi_windows/_validation/adapter-selftest/obj/Release/net6.0-windows/win-x86`.
  - The project file search for `EnableDefaultCompileItems|DefaultItemExcludes|Compile Include|Compile Remove|AssemblyInfo` returned no matching settings.
  - Build log `09_Validation/adapter-selftest-safe-20261014-retry3/publish-output.log` shows duplicate attributes from both the project-local `_validation/.../obj` tree and the new external validation `obj` tree.
- Root-cause conclusion supported by the output: SDK default compile glob is including generated `.cs` files from the project-local `_validation` subtree as source, while the current isolated build also generates its own assembly attribute files. This causes duplicate generated attributes. The source project itself has not yet been fixed.
- Do not repeat the same build command or delete old validation outputs.
- Next safe step: inspect project/build item behavior without editing the product project, then design a fresh temporary MSBuild project/config that explicitly excludes project-local `_validation` generated source files and keeps output/intermediate paths isolated. Consider WinForms designer/resource items and SDK default item behavior before attempting another publish. Do not run `--self-test` unless publish succeeds and the exact output executable is verified.
- Never build into or overwrite the existing `bin\\Release\\net6.0-windows\\win-x86` directory.

## Test evidence
- Earlier focused Python regression suite: 49 passed, 0 failed, 1 StarletteDeprecationWarning in 0.61s, at local HEAD `39ca811...` (later changes described as docs-only).
- This does not validate the Adapter x86 build or live stock realtime.
- Current Adapter publish is **failed**; no new self-test executable was produced, so `--self-test` has **not** passed.
- Do not claim local build or tests passed without new operator-provided output.

## Known local working-tree state (operator-reported; re-check before changes)
- Branch: `test/stock-ingestion-runtime-20261013`
- Previously reported status included:
  `M 10_Ops/scripts/start_gateway.ps1`
  `?? 10_Ops/scripts/start_gateway.ps1.pre-pythonpath-20261014_122001.bak`
  `?? 05_Adapters/kiwoom_openapi_windows/_validation/`
  `?? AI-Kiwoom-Gateway-PR6-Validation-HEAD-20261012/`
  `?? AI-Kiwoom-Gateway-PR6-Validation/`
  `?? AI-Kiwoom-Gateway-local-preserve-20261013/`
  `?? _backups/`
  `?? _validation/`
- These are prior observations, not a current status snapshot. Re-run `git status --short --branch` in the authorized root before any local change. Preserve all untracked paths.

## Resume checklist for next chat
1. Read this note and the four linked docs-only diagnostic notes before requesting repeated diagnostics.
2. Ask the operator for current `git status --short --branch` and project properties if needed; don't inspect protected folders.
3. Keep the Consumer PYTHONPATH change uncommitted until reviewed and local status/diff are confirmed.
4. Continue investigating an isolated Adapter x86 build that excludes project-local `_validation` generated C# files without modifying the product project or live output.
5. Only after a successful publish, verify the exact new executable path/hash and run its `--self-test`; do not launch login or stock registration.
6. Do not change canonical event v0.1, continuity policy, DQ weights, snapshot advancement, Consumer entrypoint, or production runtime behavior without explicit policy-owner approval.
