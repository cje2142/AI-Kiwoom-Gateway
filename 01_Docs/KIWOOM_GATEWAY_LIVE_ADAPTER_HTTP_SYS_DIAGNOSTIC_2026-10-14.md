# AI-Kiwoom-Gateway — Live Adapter Executable and HTTP.sys Diagnostic (2026-10-14)

## Scope and evidence
This note records operator-provided output from read-only PowerShell commands. No process was stopped, restarted, or modified.

### Running process
- PID: `3052`
- Executable path: `D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`
- SHA-256: `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`
- CIM process query returned the executable path. CreationDate was not visibly populated in the pasted table, so the process start time is not confirmed by this output.

### HTTP.sys and TCP listener
- HTTP.sys request queue is Active.
- Registered URL: `HTTP://127.0.0.1:18765:127.0.0.1/`
- Connected process: PID `3052`, image `AI.Kiwoom.OpenApi.WindowsAdapter.exe` at the path above.
- HTTP.sys URL group status: Active.
- HTTP.sys request arrivals reported: `58671`; rejected requests: `0`.
- `Get-NetTCPConnection` reports TCP listener PID `4` on `127.0.0.1:18765`. This is consistent with HTTP.sys kernel-mode listening and does not contradict the HTTP.sys queue's user-mode process association.
- `netsh http show iplisten` returned an empty list.
- `netsh interface portproxy show all` returned no entries.
- `netsh http show urlacl` produced no match for `18765`; this alone does not establish whether a URL reservation exists under a different representation.

## Endpoint observations
Operator-provided GET-only checks previously reported:
- `GET /status`: HTTP 200.
- `GET /stocks/realtime/status`: HTTP 404.
- `GET /stocks/realtime/latest`: HTTP 404.
- `GET /stocks/realtime/events?after_sequence=0&limit=5`: HTTP 404.

Repository source review previously found these stock realtime paths in `05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs`. The live 404s therefore remain an unresolved runtime/source correspondence issue. The HTTP.sys output identifies the active executable path, but does not prove that the binary was built from the current source revision.

## Assessment
1. The PID 4 listener result is explained by the HTTP.sys request queue being associated with Adapter PID 3052.
2. The HTTP.sys URL group is active and reports no rejected requests in the displayed snapshot.
3. This does not prove all requests succeeded; it does not identify the binary's source commit; and the request-arrival counter is not a successful-response counter.
4. Stale/different binary or route-level runtime discrepancy remains a hypothesis, not a confirmed root cause.

## Next local checks (operator-run, read-only)
Within `D:\\chatgpr\\AI-Kiwoom-Gateway` only:
- Capture exact executable metadata (length, LastWriteTimeUtc, SHA-256) for the running path; do not replace or launch it.
- Read Git status/HEAD and inspect only the authorized source files `05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs` and `Program.cs`, without touching protected directories.
- Search existing tracked build/release notes for a recorded binary hash or build commit. Do not enumerate or alter protected folders or existing validation artifacts.
- Do not rebuild into the existing `bin\\Release\\net6.0-windows\\win-x86` output and do not run the production executable for diagnosis. Any isolated build attempt requires a new output/intermediate directory and an explicit exclusion for the project-local `_validation` subtree to avoid duplicate generated attributes.

## Safety constraints
- Preserve `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.
- Do not stop/restart Adapter or Consumer; do not perform Kiwoom login, live registration, transaction/capture, or orders.
- Do not change `main`, merge, mutate PR state, or run GitHub Actions.
- Only use the authorized local root `D:\\chatgpr\\AI-Kiwoom-Gateway`; do not inspect or alter protected backup directories or any paths outside it.
- This is documentation only; no product source or runtime configuration is changed.
