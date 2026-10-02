# Kiwoom BSI Historical Probe v0.1

Purpose: read-only runtime verification of Kiwoom OpenAPI+ historical/order-book reach for AI-Futures-Trading-Master.

TRs:
- OPT50011 선옵호가잔량추이요청
- OPT50029 선물분차트요청

Safety:
- manual OpenAPI+ login only
- no account query
- no order/amend/cancel method
- execution_enabled=false
- separate research project; frozen Gateway consumer contract unchanged

Self test:
dotnet run -- --self-test

Runtime:
dotnet run -- --output <json> --time-unit 1 --time-search HHMMSS

Runtime output records:
- front futures code
- server type
- OPT50011 rows and continuation flag
- OPT50029 5-minute rows and continuation flag
- raw broker strings only

Validation goal:
1. confirm OPT50011 returns FID121/FID125 semantics in production;
2. determine oldest row/time and pagination;
3. determine whether past dates or only same-day time are reachable;
4. measure OPT50029 historical depth separately.

This probe does not claim paper reproduction until date reach is verified.
