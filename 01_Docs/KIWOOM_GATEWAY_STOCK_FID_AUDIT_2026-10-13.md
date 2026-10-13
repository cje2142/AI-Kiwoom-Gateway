# Stock Realtime FID Audit — 2026-10-13

## Scope and reference
Audited `05_Adapters/kiwoom_openapi_windows/StockRealtimeSpec.cs` against the official Kiwoom OpenAPI+ developer manual:
- Official PDF: https://download.kiwoom.com/web/openapi/oapimanual.pdf
- Relevant sections: 5.2 “주식체결” and 5.4 “주식호가잔량” (printed manual pages 23–25; PDF source lines around 755–863 in retrieved text).

This audit is source-reference matching only. It does not validate live OCX return values, broker account permissions, or session registration.

## Confirmed core FIDs

### Trade / 주식체결
The manual lists:
- 20: execution time HHMMSS
- 10: current/execution price
- 11: change vs previous close
- 12: rate of change
- 27: best ask
- 28: best bid
- 15: trade volume
- 13: cumulative volume
- 14: cumulative turnover
- 16, 17, 18: open, high, low
- 25: previous-day comparison sign
- 26: volume vs previous day
- 29: trade value change
- 30: volume ratio vs previous day
- 31: turnover rate
- 32: transaction cost
- 228: execution strength
- 311: market cap (100 million KRW units)
- 290: session/market phase
- 691: manual-described accessibility field for early ELW termination/reference value

The Gateway's current `TradeFids` contains documented core fields 20, 10, 11, 12, 15, 13, 14, 16, 17, 18, 25, 27, 28, 228 and 290, plus 9081, 1030, 1031, 1314, 1315, and 1316. The official section examined here did not list 9081, 1030, 1031, or 1314–1316 under “주식체결”. Therefore:
- Keep documented core FIDs.
- Treat 9081 and 1030/1031/1314/1315/1316 as **unverified for this real type in this reference**, not automatically correct or incorrect.
- Do not remove those extra FIDs solely from this audit because an alternate current KOA Studio real-time registry may be authoritative for a specific installed API build. The next PC-only step is to inspect KOA Studio's real-time type field list on the actual installed OpenAPI+ version and record the field labels.

### Orderbook / 주식호가잔량
The manual's 10-level pattern:
- Ask price: FIDs 41–50
- Ask quantity: FIDs 61–70
- Ask quantity change: FIDs 81–90
- Bid price: FIDs 51–60
- Bid quantity: FIDs 71–80
- Bid quantity change: FIDs 91–100
- 21: quote time
- 121/122: total ask quantity / change
- 125/126: total bid quantity / change
- 23/24: expected execution price / quantity
- 128/129: net buy balance / buy ratio
- 138/139: net sell balance / sell ratio
- 13: cumulative volume
These match the code's range formulas. The current code also includes 122, 126, 23, 24, 128, 129, 138, 139, and 13 exactly as represented in the manual. It does not include 123/127 total order counts, 200/201/238 and 291–295 expected-price comparison fields, or LP level quantities 621–640; these are not required by current normalizer field usage, but could be added later if a feature explicitly requires them.

## Important interpretation
FID 9201 is a screen number in this Adapter, not a data FID. It is not included in either registry, which is correct.

## Status
- Core trade / ten-level orderbook field formulas: **matched to the official manual**.
- Extra trade FIDs (9081, 1030, 1031, 1314–1316) are absent from the examined official manual section. However, the repository maps them in `01_Docs/NATIVE_FIELD_MAPPING_v0.1.md`, and `09_Validation/REALTIME_0B0D_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md` records successful historical direct-runtime validation (23 0B events / 10 0D snapshots for 005930, including FID27/FID28 vs level-1 book cross-checks). That historical evidence supports the field mapping, but does not live-validate the new Windows OCX bridge or confirm the current installed KOA Studio build. Inspect the local KOA Studio field registry before claiming the current OCX mapping is verified.
- Live values/sign semantics: **not validated**; the Adapter self-test does not instantiate OCX.
