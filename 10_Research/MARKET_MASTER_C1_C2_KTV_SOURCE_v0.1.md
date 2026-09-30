# Market Master C1/C2 KTV Source Review v0.1

Date: 2026-09-30
Status: RESEARCH / HIGH-CONFIDENCE UNIT INFERENCE / OFFICIAL UNIT LABEL NOT EXPLICIT

## Goal

Assess whether ka20001 KOSPI aggregate turnover can supply Market Master KTV for:
- C1 Smart Money cash activity multiplier
- C2 Program Flow normalization

## Existing Production evidence

Production Market Snapshot capture on 2026-09-28:
- endpoint: ka20001
- market/index code: KOSPI / 001
- capture received_at: 2026-09-28T03:23:02Z (12:23 KST)
- turnover_native: 13,671,384
- volume_native: 135,981
- read_only: true
- execution_enabled: false

ka90005 and ka10051 in the same Production snapshot are already canonically normalized to KRW for program and participant flows.

## Unit assessment

The current public/CLI field specification names ka20001 trde_prica as 거래대금 but does not explicitly print the unit.

Scale analysis strongly supports MILLION_KRW:
- 13,671,384 x 1,000,000 KRW = 13.671384 trillion KRW at 12:23 KST, a plausible intraday KOSPI turnover magnitude.
- treating the same native value as 100M KRW would imply more than 1,300 trillion KRW intraday, implausible.
- treating it as raw KRW or thousand KRW would be far too small for aggregate KOSPI turnover.

Therefore the candidate canonical conversion is:

turnover_krw = turnover_native * 1,000,000

Current status: HIGH_CONFIDENCE_SEMANTIC_INFERENCE, not yet OFFICIAL_LABEL_VERIFIED.

## C1/C2 implications

If the conversion is accepted after one final authoritative cross-check:
- C1 cash participant flows from ka10051 and KTV from ka20001 are unit-compatible in KRW.
- C1 can use its official cash-axis PARTIAL path while Foreign Futures participant flow remains unavailable.
- C2 ka90005 arbitrage/non-arbitrage values and KTV become unit-compatible in KRW.

Gateway must provide source values and units only. Market Master remains owner of C1/C2 SAI formulas.

## Prohibited substitutions

- do not use futures OI, basis, OFI or trade imbalance as Foreign Futures net flow.
- do not use program total as KTV.
- do not silently mark an inferred unit as official-spec verified.

## Final validation gate

Promote KTV unit to VERIFIED only after at least one of:
1. Kiwoom official field metadata explicitly states the ka20001 turnover unit, or
2. a same-time/same-day authoritative HTS/KRX aggregate turnover value matches native x 1,000,000 within expected timestamp differences.

Until then, the source is suitable for research/integration preparation but numeric C1/C2 production scoring should preserve the unit-verification flag.
