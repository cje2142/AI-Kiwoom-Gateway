# Market Master 3.2 ↔ AI-Kiwoom-Gateway Data Coverage v0.1

Date: 2026-09-30
Status: RESEARCH / OFFICIAL MARKET MASTER RULES UNCHANGED

## 1. Rule boundary

Official Strategy Action Index base weights:

- C1 Smart Money 18%
- C2 Program Flow 12%
- C3 Breadth/Internal 15%
- C4 Leadership/Rotation 10%
- C5 Technical Structure 20%
- C6 Liquidity/Macro 10%
- C7 Volatility/Derivatives 8%
- C8 Global Leading 7%

No Gateway datum may be copied into a semantically different C-component merely to replace missing data. Missing is not Neutral. Same underlying data must not be double-counted.

Global PARTIAL requires:
- C5 usable
- C1 or C2 usable
- C3 or C4 usable
- C6 or C7 or C8 usable
- at least 6/8 components usable
- at least 70% original Base Weight coverage

## 2. Current / potential coverage

| Component | Weight | Official input | Gateway status | Research judgment |
|---|---:|---|---|---|
| C1 | 18% | cash participant flow + KOSPI traded value; futures participant flow | Market cash participant flow available from ka10051. KOSPI turnover exists but needs canonical unit validation for the SAI formula. Futures participant identity remains MISSING; OPT50038 did not provide front-futures participant flow. | HIGH PRIORITY. Validate KTV and activate cash-axis PARTIAL. Do not replace FF with OI/OFI. |
| C2 | 12% | arbitrage + non-arbitrage / KOSPI traded value | ka90005 program flow Production-validated. KTV unit compatibility still must be explicit for exact score normalization. | STRONG / near-ready. |
| C3 | 15% | KOSPI/KOSDAQ breadth | Production-validated Market Snapshot breadth. | STRONG / ready. |
| C4 | 10% | KOSPI comparator + large-cap indices + KOSDAQ/KOSDAQ150 | KOSPI/KOSDAQ available. Generic index/sector daily endpoints exist; required KOSPI100/200/KTOP30/KRX100/KOSDAQ150 code/path coverage is not yet explicitly validated. Sector relative-strength is already available as qualitative E4 context. | MEDIUM-HIGH PRIORITY. Likely Gateway-expandable; validate required index codes. |
| C5 | 20% | KOSPI daily TP + RSI/MACD + session structure | ka20006 provides KOSPI-style index daily OHLC, volume, turnover. Sufficient history can potentially support MA/VWAP/RSI/MACD and session structure after unit/history validation. | HIGHEST PRIORITY expansion. Gateway is well positioned to supply most/all C5 source data. |
| C6 | 10% | USDKRW + KTB3Y/CD91 + customer deposits | Current Gateway contract lacks official market macro/liquidity inputs. ust31301 is an applied FX rate, not automatically the official market USDKRW series. kt00001 is the user's account deposit, NOT market customer deposits. | EXTERNAL DATA. Do not substitute account balance or stock-credit rankings. |
| C7 | 8% | VKOSPI + KOSPI200 futures-vs-spot lead | Futures price/OI/orderbook available; KOSPI200/basis context available via ka90005. Therefore FLEAD source can likely be formed after timestamp/return alignment. VKOSPI is unavailable in tested Kiwoom REST search. Official rule says VOL missing => C7 DATA UNAVAILABLE. | PARTIAL CONTEXT ONLY until VKOSPI source exists. Do not replace VOL with OI/OFI. |
| C8 | 7% | US futures + prior US close + SOX + Asia | Current domestic Gateway contract does not supply official C8 panel. Kiwoom US stock daily endpoints exist, but SPY/QQQ proxies are not numerically equivalent to the official C8 futures/index formula. | LOWEST numeric priority; keep external/HTS/Binance-supporting layer. |

## 3. High-value Gateway expansion order

### Priority A — C5 Technical Structure (20%)
Validate ka20006 KOSPI daily history depth and units, then derive:
- Close / High / Low / Open / daily return
- MA20/50/60/200
- VWAP20/50/60/200 where turnover/volume semantics permit
- RSI9
- MACD / Signal / Oscillator
- Session CLV

This directly targets the largest SAI component and is reusable by Technical/Bottom validation.

### Priority B — C1 cash axis (18%)
Existing ka10051 aggregate market rows provide Individual / Foreign / Institution-total.
Validate/canonicalize KOSPI traded value KTV in matching currency units.
Then official C1 cash-axis FC can be produced as PARTIAL when futures participant flow is missing.

Forbidden substitution:
- Futures OI, basis, OFI or trade imbalance must NOT be relabeled as Foreign Futures net flow FF.
- They may remain independent qualitative/research evidence only.

### Priority C — C4 index leadership (10%)
Validate Gateway source codes/paths for:
- KOSPI100
- KOSPI200
- KTOP30
- KRX100
- KOSDAQ150
KOSPI and KOSDAQ are already available.

If complete, C4 can be calculated from authoritative domestic Gateway data without an external source.

### Priority D — C7 FLEAD context (8%)
Align current-session KOSPI200 spot and futures returns to produce FLEAD.
This improves E7 qualitative evidence immediately, but does not make numeric C7 usable until VKOSPI exists.

## 4. Low-weight substitution analysis

### Allowed / useful
1. **Omit rather than fake low-weight components.**
   Global PARTIAL supports missing components if the formal gate still passes.

2. **Use Gateway high-quality data as independent qualitative confirmation.**
   Example: Futures OI/position-flow state can strengthen derivative/risk interpretation, but cannot be numerically inserted into C7 VOL or C1 FF.

3. **Use sector breadth/flow/relative-strength to strengthen E4 qualitative rotation evidence.**
   C4 numeric formula remains index-return based, but richer Gateway sector data can improve Judgment/Transition confidence without changing C4 weights.

4. **Use Gateway microstructure for Bottom/Transition confirmation.**
   Trade imbalance, OFI, book imbalance, futures OI state are RESEARCH/context evidence and may support validation when independently promoted; they do not replace official SAI inputs.

### Forbidden / misleading
- C8 missing -> copy C1/C3/C5 into C8
- VKOSPI missing -> use futures OI as VOL
- Foreign futures flow missing -> use futures OI/OFI as FF
- Market customer deposits missing -> use personal account deposit
- USDKRW missing -> use brokerage customer applied FX rate without semantic validation
- C6 missing -> reuse C2/C3 turnover/flow and count it again as liquidity
- Use SPY/QQQ ETF returns as official C8 SPX/NASDAQ/futures inputs without an explicit scoring-rule revision

## 5. Efficient minimum usable architecture

A practical target is:

- C1 PARTIAL cash axis — Gateway
- C2 VERIFIED — Gateway
- C3 VERIFIED — Gateway
- C4 usable — Gateway after index-path validation
- C5 usable — Gateway after daily technical pipeline
- C8 usable — existing HTS/external global layer

Original weight coverage:
18 + 12 + 15 + 10 + 20 + 7 = **82%**

Component count:
6/8

Environment requirement:
C8 satisfies C6/C7/C8 requirement.

Therefore, if all listed components satisfy their official component-level gates, this combination can satisfy the Global PARTIAL gate without forcing C6 or C7 into the first implementation phase.

Alternative:
C1+C2+C3+C4+C5+C6 = 85% coverage / 6 components, if external C6 can be made usable.

## 6. Recommendation

Do not spend early development effort trying to numerically replace every low-weight missing series.

Recommended order:
1. C5 Gateway technical source pipeline
2. C1 KTV canonicalization -> cash-axis PARTIAL
3. C4 required index coverage validation
4. C2 KTV exact normalization check
5. Keep C8 from external/HTS as the initial environment axis
6. Add C6 later for macro robustness
7. Add VKOSPI/C7 when an authoritative source is available
8. Treat futures OI/OFI/microstructure as validation/context, not formula substitution

This preserves Market Master 3.2 authority while maximizing the value of already validated Gateway data.

## 2026-09-30 C5 follow-up

Demo-profile ka20006 KOSPI 001 returned 600 unique daily rows in one request, enough for MA200 and MACD history requirements. Structural OHLC/date audits passed. This materially strengthens the C5 Gateway-source feasibility finding, but Production validation is still required before promotion.

VWAP is no longer treated as merely a unit-validation problem: ka20006 aggregate turnover/volume is not semantically equivalent to a KOSPI index VWAP, and no explicit compatible VWAP field was found in the tested Kiwoom spec search. Do not synthesize it. Use the Market Master rule's valid MA-only TP PARTIAL path when appropriate.

## 2026-09-30 C4 follow-up

ka10101 + ka20006 demo structural validation found all official C4 source indices directly available from Kiwoom:
KOSPI 001, KOSPI100 401, KOSPI200 201, KTOP30 730, KRX100 701, KOSDAQ 101, KOSDAQ150 150.

Each ka20006 request returned 600 daily rows. The source set satisfies the Market Master C4 VERIFIED completeness shape (4/4 large-cap and 2/2 growth candidates) at the demo structural level. C4 should therefore be treated as Gateway-source-complete pending bounded Production DIRECT_RUNTIME confirmation, not as an external-data dependency.

## 2026-09-30 C6 source architecture decision

C6 remains outside AI-Kiwoom-Gateway.
Primary source plan is recorded in AI-Market-Master Research/C6_LIQUIDITY_MACRO_EXTERNAL_DATA_PLAN_v0.1.md:
- Bank of Korea ECOS -> USD/KRW, KTB 3Y, CD 91D
- Korea Financial Investment Association FreeSIS -> investor deposits

Gateway must not substitute personal account deposits, brokerage applied FX rates, or unrelated credit statistics for official C6 inputs.

## 2026-09-30 C7 source architecture decision

C7 is HYBRID rather than Gateway-only:
- Gateway -> KOSPI200 spot/futures source data for FLEAD, plus OI/basis/microstructure context
- Market Master external Data Context -> authoritative V-KOSPI 200

Official C7 numeric rule is unchanged. FLEAD alone cannot produce numeric C7 because the rule requires VOL/VKOSPI; futures OI, basis, OFI or book/trade imbalance must not substitute for VOL.

Detailed plan: AI-Market-Master Research/C7_VOLATILITY_DERIVATIVES_DATA_PLAN_v0.1.md

## 2026-09-30 C8 source architecture decision

C8 numeric ownership remains outside AI-Kiwoom-Gateway.
- Primary numeric source: existing HTS global-market panel
- Kiwoom US stock/ETF API: proxy/cross-check context only
- Binance layer: leading/supporting confirmation only

Kiwoom's own documentation states that the US API does not provide the index itself and therefore representative constituents are used for market context. Accordingly SPY/QQQ/SOXL or US stock data must not silently replace official S&P500/Nasdaq/SOX/futures inputs in numeric C8.

Detailed plan: AI-Market-Master Research/C8_GLOBAL_LEADING_DATA_PLAN_v0.1.md
