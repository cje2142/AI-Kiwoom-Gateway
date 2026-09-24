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
