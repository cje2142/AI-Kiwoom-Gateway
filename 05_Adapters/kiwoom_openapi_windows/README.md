# Kiwoom OpenAPI+ Windows Adapter

Status: Batch 1-3 PASS / structural self-test verified / actual market-time OCX runtime pending.

This process isolates the Windows/OCX dependency from the cross-platform Gateway Core.

## Runtime boundary

- .NET 6 Windows
- x86 process
- KHOpenApi.NET 1.5.8
- localhost HTTP only
- read-only endpoints only
- execution/orders are not exposed
- no strategy logic

## Local read-only endpoints

- `GET /health`
- `GET /status`
- `GET /futures/front`
- `GET /futures/realtime/latest`
- `GET /futures/realtime/events?after_sequence=N&limit=500`

The default bind address is `127.0.0.1:18765`. Non-local bind addresses are rejected in v0.1.

## Startup modes

Safe structural self-test; OCX is not instantiated. The supported deployment is self-contained win-x86, so a separate x86 .NET 6 runtime is not required:

```powershell
dotnet publish -c Release -r win-x86 --self-contained true
.\bin\Release\net6.0-windows\win-x86\publish\AI.Kiwoom.OpenApi.WindowsAdapter.exe --self-test
```

Start the adapter without requesting login:

```powershell
dotnet run -c Release
```

Explicitly request Kiwoom login:

```powershell
dotnet run -c Release -- --login
```

Login discovers the KOSPI200 futures front contract with `GetFutureCodeByIndex(0)`.
No account number is exposed by the localhost API.

## Current implementation

- futures realtime registration with `SetRealReg`: implemented
- `OnReceiveRealData` FID extraction: implemented
- trade/orderbook event stream: implemented
- bounded 4096-event FIFO sequence buffer: implemented
- overflow detection and RESET_REQUIRED continuity boundary: implemented
- localhost Python Raw bridge integration: implemented
- execution/order methods: not exposed
- actual current market-time OCX runtime validation: pending


## Futures realtime

After explicit login and front-contract discovery, the adapter registers the verified
KOSPI200 futures FID union with `SetRealReg`.

Supported native event types:

- `선물시세` -> `FUTURES_TRADE_RAW`
- `선물호가잔량` -> `FUTURES_ORDERBOOK_RAW`

FID values are returned exactly as broker strings. No abs(), unit conversion, OFI,
CVD, participant inference, or strategy logic occurs in the Windows Adapter.

## Opt-in stock realtime (new, unvalidated locally)

Stock realtime subscription is disabled by default. The existing shared OCX session can register stock symbols only when an explicit `--stock-symbols` list is supplied at startup. The option accepts 1-100 comma-separated six-digit numeric stock codes. It does not itself request login; live registration requires the existing explicit `--login` mode.

New read-only localhost routes:
- `GET /stocks/realtime/status`
- `GET /stocks/realtime/latest`
- `GET /stocks/realtime/events?after_sequence=N&limit=500`

The stock stream has its own bounded event queue and sequence cursor, separate from the futures queue. This is necessary so stock callbacks do not create false gaps in the existing futures stream. Raw FID strings are retained without sign or unit normalization, and event records mark `execution_enabled=false`.

**Do not launch with `--login --stock-symbols` on Production until the operator has reviewed the branch and locally passed the x86 build and `--self-test`.** This feature has not yet been validated against a live OCX session. No stock symbols are subscribed by default.


## Adapter source identity and restart boundary

For Storage ingestion, start the Adapter with an operator-managed installation UUID:

```powershell
dotnet run -c Release -- --source-installation-id <installation-guid>
```

Add `--login` only when separately authorized to request the interactive Kiwoom login. The installation GUID is stable for that managed installation and must be stored by the operator outside the repository. A reinstallation that represents a new source installation requires a new UUID.

Each Adapter process start generates a new `StreamEpochId`. The exact `SourceIdentity` is:

```
<SourceInstallationId>/<StreamEpochId>
```

Read it from `GET http://127.0.0.1:18765/status`. The same identity is returned as `source_identity` by the futures events endpoint and is copied onto every futures event. Core refuses missing or mismatched identities, and Raw records retain the identity.

**Every Adapter process restart creates a new stream identity.** Do not reuse the previous `openapi_source_identity` or checkpoint. The new epoch remains blocked until the owner verifies the source and completes the controlled Gate B bootstrap for the new checkpoint key. The Adapter's 4096-event queue and sequence counter remain in-memory; this change does not make them durable and does not authenticate the OCX vendor binary.
