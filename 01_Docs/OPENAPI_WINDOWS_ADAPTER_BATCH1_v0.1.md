# OpenAPI+ Windows Adapter Batch 1 v0.1

Date: 2026-09-24  
Status: IMPLEMENTED / BUILD + SELF-TEST PENDING

## Purpose

Isolate Kiwoom OpenAPI+ ActiveX/COM requirements inside one Windows x86 process.

```text
Kiwoom OpenAPI+ OCX
        |
C# x86 Windows Adapter
        |
localhost read-only bridge
        |
AI-Kiwoom-Gateway Core
```

## Verified local research baseline

- Windows 11
- .NET SDK 6.0.417
- KHOpenApi.NET 1.5.8
- WinForms OCX creation previously passed
- login previously passed in mock environment
- `GetFutureCodeByIndex(0)` front-contract discovery previously passed
- futures FID research remains registered separately in api_field_map_v0.1.json

The pre-existing research project also builds successfully in Release mode.

## Batch 1 contract

The adapter exposes only:

- health
- adapter status
- current front-futures identity

It does not expose:

- SendOrder
- SendOrderFO
- account list
- account number
- credential material
- strategy decisions

`execution_enabled` is structurally fixed to false.

## Network boundary

v0.1 accepts only:

- 127.0.0.1
- localhost

Remote bind addresses are rejected before server startup.

## Next batch

Use verified `SetRealReg`, `OnReceiveRealData`, and `GetCommRealData` methods to emit futures trade/orderbook Raw events through the local bridge.
