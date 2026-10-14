# AI-Kiwoom-Gateway Handoff — 2026-10-14

## Purpose / next step
Continue implementation of explicitly opt-in, default-off stock realtime registration in the Ops launcher. The immediate goal is config validation and command-line argument construction only. Do not activate stock registration or restart live services during implementation.

## Authorized local scope
- Only use local project path: `D:\\chatgpr\\AI-Kiwoom-Gateway`.
- Local branch last reported: `test/stock-ingestion-runtime-20261013`.
- Local HEAD last reported: `7f06cb324ce380bafabf06acd5d5a69c77827191`.
- Remote branch has documentation commits newer than local. Do not pull, reset, checkout over work, or attempt automatic local/remote history reconciliation.
- GitHub Actions quota is exhausted; do not run Actions or trigger workflows.

## Current local changes — preserve
Local status last reported:
```
 M 10_Ops/scripts/start_gateway.ps1
```
The uncommitted change in `start_gateway.ps1` adds a session-scoped `PYTHONPATH` prefix for `04_Core\src` when starting the Consumer, restores/removes the prior environment value in a `finally` block, and uses `Start-Process` with the Consumer args. Preserve exactly; do not revert or wholesale overwrite the file.

Existing backup to preserve:
`10_Ops/scripts/start_gateway.ps1.pre-pythonpath-20261014_122001.bak`

Do not delete or modify protected untracked validation/backup data. Last reported list:
- `05_Adapters/kiwoom_openapi_windows/_validation/`
- `09_Validation/adapter-isolated-cs0579-20261014-a/`
- `09_Validation/adapter-selftest-safe-20261014-retry1/`
- `09_Validation/adapter-selftest-safe-20261014-retry2/`
- `09_Validation/adapter-selftest-safe-20261014-retry3/`
- `10_Ops/scripts/start_gateway.ps1.pre-pythonpath-20261014_122001.bak`
- `AI-Kiwoom-Gateway-PR6-Validation-HEAD-20261012/`
- `AI-Kiwoom-Gateway-PR6-Validation/`
- `AI-Kiwoom-Gateway-local-preserve-20261013/`
- `_backups/`
- `_validation/`

## Configuration / launcher findings from user-supplied PowerShell output
File: `10_Ops/config/ops_config_v0.1.json`
- `mode=READ_ONLY`, `auto_start=false`, `openapi_login=MANUAL_INTERACTIVE`.
- `safety.execution_enabled=false`, `safety.orders_authorized=false`.
- `adapter` currently has `enabled=true`, `bind_host=127.0.0.1`, `port=18765`, `request_login_on_start=true`, `research_history_probe_enabled=true`, and the Adapter EXE relative path.
- No `adapter.stock_symbols` entry yet.
- Consumer binds to `127.0.0.1:18766`.

File: `10_Ops/scripts/start_gateway.ps1`
- Starts with `param([switch]$NoLoginRequest, [switch]$ResearchHistoryProbe)`.
- Calls `Get-OpsConfig`, initializes runtime, then `Assert-OpsSafety` before process checks/launch.
- Adapter args are currently `--bind`, host, `--port`, port. Adds `--login` conditionally and `--research-history-probe` conditionally.
- The existing Consumer `PYTHONPATH` fix is around lines 139–155 in the latest output and must be retained.
- Avoid naming any local argument-list variable `$Args` because PowerShell has an automatic `$args` variable; current script already uses lowercase `$args`.

File: `10_Ops/scripts/Ops.Common.ps1`
- `Get-OpsConfig` reads JSON via `ConvertFrom-Json`.
- `Assert-OpsSafety` requires READ_ONLY, auto_start false, MANUAL_INTERACTIVE OpenAPI login, execution_enabled false and orders_authorized false; validates Adapter/Consumer local binds and additional Gateway/storage safety invariants.
- Preserve all these safety invariants.

File: `08_Tests/unit/config/test_loader.py`
- Tests the Python Gateway config loader (`load_gateway_config`) and is not demonstrated to test Ops PowerShell JSON config or launcher argument handling.
- Need inspect existing Ops tests and choose the proper location for new focused tests, or add a suitable offline PowerShell test/script if that fits the repository patterns.

## Implementation goal
Add `adapter.stock_symbols` defaulting to an empty list in Ops JSON config. In `start_gateway.ps1`:
- If absent or empty, do not pass `--stock-symbols`; behavior remains default-off.
- When provided, accept only 1–100 unique strings that are each exactly six numeric digits.
- Reject invalid type, malformed symbol, duplicates, or >100 values before starting the Adapter.
- Pass `--stock-symbols` with the validated values only when non-empty.
- Keep login and research-history flag behavior unchanged.
- Keep `execution_enabled=false` and `orders_authorized=false`.
- Add focused tests for default-off, valid symbols, invalid symbols, duplicates/limit, and serialization/launcher behavior.
- Perform offline validation/tests and local x86 build/self-test only as appropriate.
- Do not deploy/restart the live Adapter or Consumer, do not register any live stock symbols, and do not authorize orders.

## Live runtime evidence (from previous checks; recheck before relying on it)
Adapter on localhost:18765:
- Operational PID previously observed: 6360; launch args included `--bind 127.0.0.1 --port 18765 --login --research-history-probe`, with no `--stock-symbols`.
- Adapter status previously READY, connected, execution disabled; futures realtime activity present.
- Stock realtime status previously `enabled=false`, `registered=false`, symbols empty, event count 0.
- Stock events endpoint returned empty.
- Operational Adapter DLL candidate hash previously observed:
  `26B768B08109BE02DDFB6CE2B72BEF4DC1CE4503789952975EB03584E526A185`
- Named original DLL backup hash previously observed:
  `4B4C3DE063A14258DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`
  Recheck hashes before any future replacement/rollback. No DLL swap or rollback is authorized by this handoff.

Consumer on localhost:18766:
- PID previously observed: 21220; command used `09_Validation/tools/run_consumer_api.py --bind 127.0.0.1 --port 18766`.
- Health previously READY, `read_only=true`, `execution_enabled=false`, raw market stream not exposed.
- `/v1/quality/stock/005930` had no stock events/continuity UNKNOWN; `/v1/bundle/stock/005930` returned 404.
- Offline integration test previously run:
  `PYTHONPATH=04_Core/src python -m pytest -q 08_Tests/integration/test_stock_runtime_ingestion.py --basetemp 09_Validation/consumer-stock-ingestion-offline-20261014`
  Result: 3 passed, 1 Starlette/httpx deprecation warning (synthetic/offline test only, not evidence of live ingestion).

## Existing GitHub documentation / issue (already created; don't duplicate)
Repository: `cje2142/AI-Kiwoom-Gateway`
Branch: `test/stock-ingestion-runtime-20261013`
- Live stock route diagnosis:
  `01_Docs/KIWOOM_GATEWAY_LIVE_STOCK_ROUTE_DIAGNOSIS_2026-10-14.md`
  Commit previously reported: `6f1b05c6bc7380c864e1050ba6610e1e89e0d3f8`
  https://github.com/cje2142/AI-Kiwoom-Gateway/blob/test/stock-ingestion-runtime-20261013/01_Docs/KIWOOM_GATEWAY_LIVE_STOCK_ROUTE_DIAGNOSIS_2026-10-14.md
- Stock opt-in implementation plan:
  `01_Docs/KIWOOM_GATEWAY_STOCK_OPTIN_IMPLEMENTATION_PLAN_2026-10-14.md`
  Commit previously reported: `a282e2f087b454cae66fcb29fc2897c776fe25ba`
  https://github.com/cje2142/AI-Kiwoom-Gateway/blob/test/stock-ingestion-runtime-20261013/01_Docs/KIWOOM_GATEWAY_STOCK_OPTIN_IMPLEMENTATION_PLAN_2026-10-14.md
- Issue #9: “Implement explicit, default-off stock realtime opt-in in Ops launcher”
  https://github.com/cje2142/AI-Kiwoom-Gateway/issues/9
  Do not create a duplicate issue.

## Operating constraints
- Work only in the authorized local project folder; do not access other local paths without permission.
- Preserve all local changes and untracked validation/backup artifacts. Never delete them.
- Do not change `main`, merge PRs, change PR state, force-push, or auto-reconcile local and remote history.
- Do not restart or relaunch the live Adapter/Consumer; do not register stock symbols without separate reviewed authorization.
- Keep the system read-only: `execution_enabled=false`, `orders_authorized=false`.
- Report what was actually performed and tested; distinguish remote GitHub operations from local edits/tests.