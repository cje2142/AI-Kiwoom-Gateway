# Architecture v0.1

## 1. Target architecture

```
                     Mobile / Web
                         |
                    Dashboard/API
                         |
        +----------------+----------------+
        |                                 |
 AI Market Master                  AI Trading Master
        |                                 |
        +------------- Data Contract -----+
                          |
                 AI Kiwoom Gateway
        +-----------------+------------------+
        |                                    |
 Cross-platform Core                 Windows Adapter
 REST Collector                       Kiwoom OpenAPI+
 Normalizer                           C# x86 process
 Data Quality Gate                    real-time/TR bridge
 Feature Snapshot                           |
 Local Store                                |
        |                                    |
        +--------------- Kiwoom -------------+
```

## 2. Cross-platform Core

Recommended implementation:
- Python
- FastAPI
- WebSocket for real-time normalized events
- SQLite for metadata/state
- Parquet for local high-volume historical data

Responsibilities:
- Kiwoom REST collection
- schema normalization
- symbol normalization
- timestamps
- Data Quality Gate
- compact snapshot generation
- consumer API
- journal/validation export

## 3. Windows OpenAPI+ Adapter

Purpose:
- isolate OCX/COM dependency
- receive real-time domestic derivatives data and TR responses
- convert broker-native events into the common event envelope

Current verified research basis:
- C# x86 process
- .NET 6 self-contained x86
- KHOpenApi.NET
- OpenAPI+ login/OCX PASS
- KOSPI200 futures quote/trade fields have been tested in the prior research environment

The adapter should not contain trading strategy logic.

## 4. Transport

v0.1 local default:
- OpenAPI+ Adapter -> localhost HTTP/WebSocket -> Core

Rules:
- bind localhost by default
- heartbeat
- monotonic sequence number
- reconnect status
- duplicate-event detection
- source/receive timestamps

Remote use later:
- Tailscale or TLS-authenticated endpoint

## 5. Storage

Local:
- RAW tick/orderbook: Parquet or local rolling files
- state/metadata: SQLite
- normalized compact features/snapshots: SQLite/Parquet

Optional cloud/sync:
- compact snapshots
- trade journal
- validation summary
- backup/archive

Do not send full raw high-frequency order-book streams to ChatGPT or GitHub.

## 6. Consumer boundary

Market Master and Trading Master may request:
- market snapshot
- sector snapshot
- stock snapshot
- futures context
- microstructure snapshot
- data-quality state

They must not depend on Kiwoom-native TR/FID naming.

## 7. Execution boundary

Future order flow:
Trading Master -> Risk Engine -> Execution Engine -> Broker Adapter -> Kiwoom

Hard stop, duplicate-order protection, partial-fill handling, reconnect and emergency stop must run independently of ChatGPT/Web UI.

Execution remains disabled in v0.1.
