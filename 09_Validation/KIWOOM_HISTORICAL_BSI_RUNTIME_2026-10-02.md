# Kiwoom Historical BSI Runtime Probe — 2026-10-02

Status: CURRENT-DAY ORDERBOOK TREND PASS / STRICT HISTORICAL NEAR-MONTH REPRODUCTION BLOCKED

## Runtime environment

- Adapter: READY
- ServerType: PRODUCTION
- Front future: A016C000 / F 202612
- RealtimeRegistered: true
- ExecutionEnabled: false

Research hook:
- enabled explicitly with --research-history-probe
- localhost GET only
- no account/order methods

## OPT50011 result

Request:
- symbol: A016C000
- time_unit: 1
- time_search: 12:30:00

Result:
- ret = 0
- row_count = 100
- continuation = 2
- returned quote-time range = 12:30:33 ~ 12:30:59
- total ask resting quantity field present (FID121)
- total bid resting quantity field present (FID125)

Second request:
- time_search = 09:05:00

Result:
- row_count = 100
- continuation = 2
- returned quote-time range = 09:05:46 ~ 09:05:59

Interpretation:
- OPT50011 is confirmed usable for same-day intraday historical order-book balance around a requested clock time.
- It directly returns the paper-form BSI inputs.
- Its installed input definition has no trading-date parameter.

## OPT50029 result

Request:
- symbol: A016C000
- time_unit: 5 minutes

First page:
- row_count = 900
- continuation = 2
- newest timestamp = 2026-10-02 13:10
- oldest timestamp on first page = 2026-09-15 14:20
- 12 distinct trading dates represented

Interpretation:
- current-contract minute history is substantial and paginated.
- it is history of the December 2026 contract itself, not a historical near-month continuous series.

## Prior expired-contract evidence

Existing 2026-10-01 Gateway validation tested expired September 2026 contract A0169000:
- opt50015: ret=0, rows=0
- opt50007: ret=0, rows=0
- opt50016: ret=0, rows=0

That established that current OpenAPI+ does not preserve usable expired-contract history through those tested historical TRs.

## Combined conclusion

Kiwoom OpenAPI+ is sufficient for:
- current/live BSI;
- same-day clock-time OPT50011 order-book trend;
- current active contract minute history.

Kiwoom OpenAPI+ is not sufficient, based on current evidence, for:
- reconstructing a 2001-2018 historical near-month/front-contract series across expired contracts;
- strict paper reproduction requiring historical OPEN+5/+10/+15 total bid/ask depth on each historical trading day.

Therefore strict paper reproduction remains blocked on an external/archive historical expired-contract depth source.

No KRX API integration is required for live operation.
An external source is only needed for the historical paper-reproduction dataset.

## Safety after probe

Post-probe Adapter state:
- READY
- Connected=true
- ServerType=PRODUCTION
- RealtimeRegistered=true
- ExecutionEnabled=false
