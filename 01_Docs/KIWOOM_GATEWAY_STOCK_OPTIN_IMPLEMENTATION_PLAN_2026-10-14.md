# Stock Realtime Opt-in Implementation Plan (2026-10-14)

## Status

Planning checkpoint only. This is not authorization to alter the running Adapter/Consumer, subscribe any production stock, or restart a service.

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Branch: `test/stock-ingestion-runtime-20261013`
- Current live Adapter (operator-observed): PID 6360; READY/connected; futures realtime callbacks active; `ExecutionEnabled=false`.
- Current live Consumer (operator-observed): PID 21220; READY; `read_only=true`, `execution_enabled=false`.
- Current Adapter args lack `--stock-symbols`. Stock status reports disabled/unregistered, no symbols, no events. Consumer stock quality for 005930 has no events and the bundle route returns 404.
- Consumer runner source creates and schedules both the futures bridge and the stock bridge. Live stock bridge polling remains unverified.
- The route-enabled candidate DLL currently reported operational has SHA-256 `26B768B08109BE02DDFB6CE2B72BEF4DC1CE4503789952975EB03584E526A185`. The specifically named original DLL backup has SHA-256 `4B4C3DE063A14258DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`. Recheck hashes immediately before any future deployment/rollback.

## Facts from source review

1. `AdapterOptions.Parse` implements explicit `--stock-symbols` opt-in, requiring 1–100 unique six-digit numeric stock codes. Default is an empty list.
2. `OpenApiHostForm` registers stock real-time only when this explicit list is non-empty. This is separate from trading permission; execution remains disabled.
3. `10_Ops/scripts/start_gateway.ps1` constructs arguments for bind host/port, optional login and research-history probe. It currently does not pass `--stock-symbols`.
4. `10_Ops/config/ops_config_v0.1.json` has no stock-symbol field today. Current safety invariants include mode `READ_ONLY`, `execution_enabled=false`, and `orders_authorized=false`.
5. `05_Adapters/kiwoom_openapi_windows/README.md` says stock realtime is disabled by default and not yet validated against live OCX; it cautions against Production launch with `--login --stock-symbols` before review and local x86 build/self-test.
6. Offline Consumer integration tests passed 3/3 earlier, but those tests used synthetic events and do not verify live Adapter-to-Consumer flow.

## Proposed next implementation — not yet applied

Only after a separate local diff review, create a narrowly scoped opt-in configuration contract:

- Add one explicit configuration property such as `adapter.stock_symbols`, defaulting to an empty array in the tracked example config.
- Validate that the property is an array of 0–100 unique six-digit numeric strings. Empty means no stock registration and must preserve current launch behavior. Non-empty values are serialized into one `--stock-symbols` value; never infer symbols from a Consumer request, query, portfolio, or default.
- Preserve the existing login gate. Configuring symbols must not implicitly request login. Keep localhost-only bind and all existing execution/order safety assertions unchanged.
- Emit only sanitized startup diagnostics (e.g., stock-opt-in boolean and configured symbol count); do not log credentials or unrelated config.
- Add focused tests for missing field/default empty; empty list omits flag; one valid code; multiple valid unique codes; reject wrong type, invalid width/characters, duplicate symbols, more than 100 symbols; symbols do not implicitly enable login; read-only/order safety invariants stay false. Test Windows argument quoting with commas and spaces.
- Update operator docs with explicit opt-in and a warning that enabling subscriptions is an operational action, not merely a route/API check.
- Do not touch the live Adapter/Consumer launch command or config on the production machine as part of implementation/testing. Do not alter the already observed local uncommitted `10_Ops/scripts/start_gateway.ps1` Python `PYTHONPATH` change. Do not inspect or clean protected untracked validation/backup folders.

## Deployment and test gates

**Gate A — source change review:** confirm exact patch, that empty/default config generates the identical prior Adapter arguments, and all safety checks stay intact.

**Gate B — offline tests only:** run focused PowerShell/config tests plus relevant Python tests. Build the Windows adapter into an isolated publish directory only when approved for local execution; run the structural `--self-test`. Do not invoke GitHub Actions because its quota is exhausted.

**Gate C — deployment preflight:** verify only the named operational/candidate/backup files, recording length and SHA-256. Verify rollback target hash equals the recorded original DLL hash. Prepare a written restore/restart sequence but do not execute it before explicit operational approval.

**Gate D — explicit operator authorization:** confirm the exact symbol list and a controlled window. The currently discussed candidate `005930` is not treated as authorization merely because it was queried by the Consumer API. No live subscription or restart until approval.

**Gate E — operator-run live validation:** after a separately approved deployment/restart, verify in order: (1) Adapter `/status` READY/connected and `ExecutionEnabled=false`; (2) `/stocks/realtime/status` reports enabled/registered and exactly the intended symbols; (3) `/stocks/realtime/events` has a growing stock-specific sequence and trade/order-book events, while checking overflow and source/receive timestamps; (4) Consumer `/health` remains `read_only=true`, `execution_enabled=false`; (5) Consumer `/v1/quality/stock/{symbol}` has event history and reviewed quality/continuity state without misrepresenting pending/degraded data as verified; (6) Consumer bundle becomes available with expected quote fields; (7) `read_only=true`, `execution_enabled=false`, `orders_authorized=false` remain intact. If any gate fails, stop; do not enable orders or silently retry past a blocked event.

A route returning HTTP 200 is not a pass criterion for end-to-end ingestion.

## Explicit non-actions

No product source/config change was applied by this planning checkpoint. No local machine or directory was accessed or modified. No Adapter/Consumer process was restarted; no stock subscription was enabled; no order or execution permission changed; no GitHub Actions run, PR merge, main-branch update, force push, or local-history reconciliation was performed.
