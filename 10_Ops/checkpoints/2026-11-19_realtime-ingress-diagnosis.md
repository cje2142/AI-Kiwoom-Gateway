# Realtime Ingress Diagnosis Checkpoint — 2026-11-19

## Scope and safety
- Repository: `cje2142/AI-Kiwoom-Gateway`
- This is a documentation-only diagnostic checkpoint.
- No Main changes, PR merges, GitHub Actions, deployments, runtime config changes, OAuth/API calls, DB writes, market-capture activation, process restarts, Writer execution, or real orders were performed.
- Execution remains fail-closed: `execution_enabled=false`; order authorization remains disabled.
- Local operating evidence supplied by the user is distinguished from source-code inspection.

## User-observed runtime evidence (local Adapter)
The user previously queried the local Adapter:
- `GET /health` returned `ok=true`, `State=READY`, `OcxCreated=true`, `Connected=true`, `ExecutionEnabled=false`.
- `GET /stocks/realtime/events?after_sequence=0&limit=3` returned `event_count=0`, null oldest/latest sequence, no events, `overflow_detected=false`.
- `GET /futures/realtime/events?after_sequence=0&limit=3` returned the same empty-queue result.
These observations show Adapter readiness/connectivity, but do not prove realtime registration or incoming callbacks.

## Live repository source findings (main source inspected via GitHub)
Paths:
- `05_Adapters/kiwoom_openapi_windows/OpenApiHostForm.cs`
- `05_Adapters/kiwoom_openapi_windows/AdapterOptions.cs`
- `05_Adapters/kiwoom_openapi_windows/AdapterStatus.cs`
- `05_Adapters/kiwoom_openapi_windows/StockRealtimeEventStore.cs`
- `05_Adapters/kiwoom_openapi_windows/LocalStatusServer.cs`
- `05_Adapters/kiwoom_openapi_windows/Program.cs`

### Stock registration
- `AdapterOptions.StockSymbols` defaults to `Array.Empty<string>()`.
- CLI parser only populates it when `--stock-symbols` is supplied.
- `OpenApiHostForm.OnShown` calls stock `SetRealReg` only when `_options.StockSymbols.Length > 0`.
- Therefore, with no explicit stock symbols supplied at process startup, stock realtime registration is not attempted. This is the source-level explanation for empty stock realtime events under default arguments; actual live process arguments still need confirmation.

### Futures registration
- `frontCode` is obtained from `_api.GetFutureCodeByIndex(0)?.Trim() ?? ""`.
- Futures `SetRealReg` is called only when `frontCode` is nonblank.
- `RealtimeRegistered` becomes true only when `SetRealReg` returns 0.
- The actual runtime front code and return code have not yet been observed from the active process.

### Callback path
- `OnReceiveRealData` is subscribed in the adapter form.
- Handler calls `_state.RecordRawRealtimeCallback(e.sRealType, e.sRealKey)`.
- It then tries stock classification/extraction and publication; otherwise it attempts futures extraction/publication.
- Raw callbacks and successfully extracted/published events are distinct signals. A nonzero raw callback counter with empty event queues would point to classification/extraction/publish behavior rather than lack of callback arrival.
- Source code contains this path; runtime callback activity is not yet proven.

### Status API
The source file `LocalStatusServer.cs` provides read-only GET endpoints:
- `/status`: serialized `AdapterStatus`, including `RealtimeRegistered`, `SetRealRegReturnCode`, `RawRealtimeCallbackCount`, `LastRawRealtimeAt`, `LastRawRealtimeType`, `LastRawRealtimeKey`, `LastRealtimeAt`, `FrontFutureCode`.
- `/futures/front`: front future code/name.
- `/stocks/realtime/status`: stock enabled/registered/registration return code/symbols/event count/latest sequence.
- `/futures/realtime/events` and `/stocks/realtime/events`: event queues.
- `/health` is not sufficient to prove realtime registration or data receipt.
The HTTP server rejects non-GET methods with 405.

## Important limitations
- Source code checked from GitHub main is not proof that the currently running Windows Adapter binary was built from the same source revision.
- The user's local source at `D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\OpenApiHostForm.cs` was reported as dated 2026-10-13 and structurally matched the realtime registration code shown.
- No active process command line/arguments, current `/status`, `/futures/front`, or `/stocks/realtime/status` payloads have been collected in this diagnostic step.
- Exact event source timestamps and authoritative provider-time verification remain NOT PROVEN.

## Current diagnostic assessment
| Item | Status |
|---|---|
| Adapter health / OCX / connection | PASS (user-observed locally) |
| Stock realtime registration default | OFF when `--stock-symbols` omitted (source confirmed) |
| Stock registration runtime state | NOT VERIFIED |
| Futures registration condition | Source confirmed |
| Futures registration runtime success | NOT VERIFIED |
| Raw realtime callback path | Source confirmed |
| Raw realtime callbacks at runtime | NOT VERIFIED |
| Extracted/published stock/futures events | NOT PROVEN; observed queues were empty |
| Consumer live ingest / populated snapshots | NOT PROVEN |
| Authoritative provider source-time | NOT PROVEN |
| Overall Gateway normalization | PARTIAL |

## Next bounded task
Read-only runtime verification against the already-running Adapter only:
1. GET `http://127.0.0.1:18765/status`
2. GET `http://127.0.0.1:18765/futures/front`
3. GET `http://127.0.0.1:18765/stocks/realtime/status`
4. GET existing stock/futures realtime events endpoints.
Compare:
- `RawRealtimeCallbackCount` and last raw callback fields
- `RealtimeRegistered` and `SetRealRegReturnCode`
- `FrontFutureCode`
- stock `enabled`, `registered`, `set_real_reg_return_code`
- queue event counts/sequences.

Do not pass `--stock-symbols`, change configs, restart processes, or call any registration methods during this diagnostic. If callback count is zero and registration is false, the issue is upstream at registration/market callback stage. If callback count is positive but queues are empty, investigate realtime type classification and extractor output next. If queues populate, then validate Consumer bridge ingestion separately.
