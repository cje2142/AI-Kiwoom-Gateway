# AI-Kiwoom-Gateway — Adapter Isolated Build & Self-Test Handoff (2026-10-14)

## Purpose
Docs-only progress checkpoint after operator-provided successful isolated Adapter x86 publish and `--self-test`. No product source changes, runtime restart, stock subscription, or orders were performed as part of these verification steps.

## Repository and branch
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Working branch: `test/stock-ingestion-runtime-20261013`
- Remote branch HEAD observed before this docs-only backup: `9668dedf697d8c06a0d2717f31256a1b93b2b9f1`
- The operator-reported local HEAD during initial checks was `7f06cb324ce380bafabf06acd5d5a69c77827191`; local/remote history and status must be reconciled by the operator before any pull/push. Do not change `main`.
- Existing prior handoff: `01_Docs/KIWOOM_GATEWAY_SESSION_HANDOFF_BUILD_BLOCKER_2026-10-14.md`

## Hard rules
- Authorized local root only: `D:\\chatgpr\\AI-Kiwoom-Gateway`.
- Do not open, enumerate, modify, or delete protected/untracked validation and backup folders. Preserve every existing validation output, including the three prior failed retry folders and this new successful isolated output.
- Do not use GitHub Actions (usage quota exhausted).
- No main update, merge, force-push, PR status changes, or PR mutation.
- No live orders. Preserve `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- Do not restart the running Adapter or Consumer or register stock realtime before end-to-end validation.
- Do not modify continuity policy, DQ weights, snapshot progression, canonical event contract, or Consumer entry point.
- Do not commit the local `start_gateway.ps1` edit or its backup without reviewing current local status and diff.

## Operator-verified isolated Adapter build
Operator created a fresh stage under the allowed root:
`09_Validation/adapter-isolated-cs0579-20261014-a/`

Method:
- Extracted only Git-tracked Adapter directory at local HEAD using `git archive`.
- Extracted that archive into an isolated source subtree; pre-existing local untracked `05_Adapters/kiwoom_openapi_windows/_validation/` files were not included.
- Published the copied project using .NET SDK `6.0.417`, configuration `Release`, RID `win-x86`, `--self-contained true`, and an isolated publish output.
- Actual result reported by operator: publish succeeded, `ExitCode=0`, no CS0579 errors in the output.
- This isolated-source method avoided modifying the product project file and did not publish into the live `bin/Release/net6.0-windows/win-x86` directory.

New executable:
`D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\adapter-isolated-cs0579-20261014-a\\publish\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`

Operator-reported metadata:
- Length: `115712` bytes
- LastWriteTimeUtc displayed: `2026-10-14 03:40:18`
- SHA-256: `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`

## Operator-verified self-test
Command executed against the isolated executable only:
`& $Exe --self-test`

Actual output:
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
Actual exit code: `0`.

This verifies the isolated binary's structural self-test only. It does NOT validate actual OCX login/connection, stock subscription, HTTP stock endpoints, callback arrival, Consumer ingestion, quality/continuity, or an end-to-end stock bundle.

## Existing live executable comparison
The expected current live executable path:
`D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`

Operator-reported live EXE metadata:
- Length: `115712` bytes
- LastWriteTimeUtc displayed: `2026-10-02 03:56:50`
- SHA-256: `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`

The isolated EXE SHA-256 exactly matches the existing live EXE SHA-256. This proves byte-for-byte identity of these two files as hashed at the time of checking; it does not independently prove the source commit used to produce either file. Do not replace or restart the live Adapter.

## Current known unresolved items
1. The feature-branch source contains opt-in stock endpoints and stock registration support, but historical GET-only observations on the running Adapter returned HTTP 404 for:
   - `/stocks/realtime/status`
   - `/stocks/realtime/latest`
   - `/stocks/realtime/events?after_sequence=0&limit=5`
   The source/runtime mismatch is unresolved. Do not launch with `--login --stock-symbols` or restart the live process to troubleshoot.
2. Consumer startup previously needed a session-scoped `PYTHONPATH=D:\\chatgpr\\AI-Kiwoom-Gateway\\04_Core\\src` fix. The operator reported a local edit to `10_Ops/scripts/start_gateway.ps1` and untracked backup `10_Ops/scripts/start_gateway.ps1.pre-pythonpath-20261014_122001.bak`. Those local modifications must stay uncommitted until actual `git status --short --branch` and a focused diff are reviewed.
3. The local status observed before the isolated build was:
   - branch `test/stock-ingestion-runtime-20261013`
   - tracked modification `M 10_Ops/scripts/start_gateway.ps1`
   - numerous untracked validation and backup paths. Preserve all of them; do not enumerate the protected directory contents.
4. Earlier offline Python regression result of 49 passed/0 failed was from a prior source HEAD and is separate from the Adapter self-test.

## Next actions — ordered, minimal, safe
1. Ask the operator to re-run `git status --short --branch`, `git rev-parse HEAD`, and `git diff -- 10_Ops/scripts/start_gateway.ps1` from the authorized root. Do not inspect untracked backup directories.
2. Review only that script diff to confirm whether the intended PYTHONPATH change is scoped to the child Consumer process and restores any prior environment; do not change it automatically.
3. Keep the new isolated build artifact and all previous outputs intact. Do not rerun build or self-test without a new reason.
4. Next runtime investigation should be GET-only and target the existing runtime without restarts, login, realtime registration, TR, capture, or orders. Re-confirm Adapter process command line/path/hash only if needed and remain within the allowed root when reading files.
5. Before any future end-to-end stock test, separately establish the running executable/source correspondence and obtain explicit approval for any login/stock registration. Keep the safety fields false/true as required.

## Backup classification
- Isolated Adapter x86 publish: PASS
- Isolated Adapter `--self-test`: PASS
- Actual live OCX / stock realtime: NOT VERIFIED
- Consumer end-to-end stock bundle: NOT VERIFIED
- Runtime/source identity: UNPROVEN
- No production deployment/restart authorized.
