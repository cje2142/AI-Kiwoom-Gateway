# Market Master C5 Source Contract — Research v0.1

Date: 2026-09-30
Status: RESEARCH-ONLY / NO CHANGE TO FROZEN GATEWAY CONTRACT OR MARKET MASTER FORMULA

## Goal

Assess whether AI-Kiwoom-Gateway can supply the authoritative source data required by Market Master 3.2 SAI-C5 Technical Structure (20%).

C5 remains owned by the Market Master SCORING_RULE. Gateway may supply validated source data/features but must not own strategy scoring.

## Official C5 axes

- Trend Position TP = 55%
- Momentum MOM = 25%
- Session Structure SES = 20%

Required families:
- MA20/50/60/200
- VWAP20/50/60/200
- RSI9
- MACD / Signal / Oscillator
- daily KOSPI High/Low/Close and return

## Candidate Gateway source

Kiwoom REST ka20006 / sector-daily chart.

Validated CLI spec exposes:
- index code
- date
- current/close
- open
- high
- low
- volume
- turnover

Known semantic caution from CLI/spec:
- index OHLC uses provider x100 integer convention
- volume has been observed as thousand-share scale despite a conflicting spec label
- turnover unit is not yet approved for C5 VWAP use

KOSPI aggregate index code candidate: 001.
Production collection/history-depth for C5 is not yet claimed by this research contract.

## Source-to-C5 mapping

| C5 input | ka20006 capability | Current status |
|---|---|---|
| Close / OHLC | direct | SOURCE CANDIDATE |
| daily return | derive from consecutive validated closes | SOURCE CANDIDATE |
| MA20/50/60/200 | derive from validated close history | READY AFTER HISTORY VALIDATION |
| RSI9 | derive from validated close history | READY AFTER HISTORY VALIDATION |
| MACD 12/26/9 | derive from validated close history | READY AFTER HISTORY VALIDATION |
| CLV | derive from High/Low/Close | READY AFTER OHLC VALIDATION |
| Session DAY | derive from KOSPI daily return | READY AFTER CLOSE VALIDATION |
| VWAP20/50/60/200 | turnover / volume | PENDING UNIT SEMANTICS |

## Why VWAP remains pending

A numeric VWAP derived from mismatched volume/turnover units may appear plausible while being wrong by a constant scale. Therefore VWAP must remain DATA UNAVAILABLE until:
1. ka20006 turnover unit is directly verified,
2. volume scale is directly verified for aggregate index path,
3. price reconstruction from turnover/volume is semantically meaningful for this index source,
4. the result is cross-checked against an independent trusted reference where available.

No guessed scale factor is allowed.

## Research calculator

10_Research/market_master_c5_research.py implements deterministic research-only:
- SMA
- Wilder RSI
- EMA/MACD
- CLV
- daily return

It intentionally does NOT calculate VWAP.
These functions are not yet public Consumer Bundle fields and do not alter Gateway v0.1.

## Important C5 implication

Even with VWAP unavailable, Market Master C5 Trend Position may become PARTIAL only if the authoritative SCORING_RULE's minimum anchor requirements are met. Four MA anchors alone provide exactly 4 valid TP anchors, which is the rule's usable PARTIAL threshold, provided all MA source/history validation passes.

Therefore a validated ka20006 history path could potentially make:
- TP = usable PARTIAL via MA20/50/60/200
- MOM = full via RSI9 + MACD
- SES = full via OHLC + daily return

This could produce a numeric C5 PARTIAL without inventing VWAP, subject to Market Master rule evaluation and closing-confirmed data.

## Next validation gates

1. Confirm 001 ka20006 aggregate KOSPI Production response.
2. Confirm returned row depth >= 200 trading sessions or define bounded pagination/history collection.
3. Validate date ordering and duplicate/missing-session behavior.
4. Validate OHLC x100 conversion on aggregate KOSPI.
5. Validate volume scale and turnover scale separately.
6. Replay deterministic MA/RSI/MACD/CLV from frozen Raw capture.
7. Compare calculated indicators with an independent HTS display/sample when available.
8. Only after evidence, consider publishing versioned technical-source features to the Master consumer contract.

## Safety

- No SAI score is calculated in Gateway.
- No trading action is generated.
- No missing VWAP is replaced with an unrelated feature.
- No intraday value may be labeled closing-confirmed.
- Frozen v0.1 public contract remains unchanged.

## 2026-09-30 Demo structural evidence

A read-only demo-profile ka20006 request for KOSPI aggregate code 001 returned 600 daily rows in a single page:
- newest date: 20260930
- oldest date: 20240411
- unique dates: 600 / duplicates: 0
- date order: strictly descending
- OHLC consistency failures after x100 conversion: 0 / 600

Research calculations on the returned history completed successfully for MA20/50/60/200, RSI9, MACD and current-session CLV/daily return.

This is structural/demo evidence only. It does not replace Production DIRECT_RUNTIME validation.

### VWAP decision

Kiwoom CLI spec search found no explicit VWAP / volume-weighted-average-price field for the current domestic index path.

For the latest demo row, raw turnover / raw market volume produced a ratio of about 71.60 while the KOSPI index was 6838.04. More importantly, aggregate market traded value divided by aggregate constituent share volume is economically a market average share-price-like quantity, not a volume-weighted KOSPI index level.

Therefore ka20006 turnover/volume MUST NOT be used to synthesize Market Master VWAP anchors. C5 may use validated MA anchors as the rule-defined partial TP path, while VWAP remains DATA UNAVAILABLE until an authoritative compatible source exists.

### Updated C5 readiness

- history depth: DEMO STRUCTURAL PASS (600 sessions)
- date ordering / duplicate check: PASS
- OHLC structural check: PASS
- MA source path: DEMO STRUCTURAL PASS / PRODUCTION PENDING
- RSI/MACD source path: DEMO STRUCTURAL PASS / PRODUCTION PENDING
- Session Structure source path: DEMO STRUCTURAL PASS / PRODUCTION PENDING
- VWAP source path: NOT AVAILABLE FROM ka20006 / DO NOT SYNTHESIZE

Next gate is one bounded Production read-only ka20006 call using the non-persisted real REST credential session, followed by the same audit.
