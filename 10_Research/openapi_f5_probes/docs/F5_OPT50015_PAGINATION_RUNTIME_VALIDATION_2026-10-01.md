# F5 opt50015 Pagination Runtime Validation — 2026-10-01

Status: PAGINATION VERIFIED / RESEARCH WINDOW RAW COVERAGE 63/63 / SEMANTICS UNVERIFIED

## Live result

TR:
- opt50015
- symbol: A016C000
- time_unit: 1
- read-only
- execution disabled

Pagination probe v0.2:
- max_pages: 5
- page_count: 5
- page_row_counts: 100 / 100 / 100 / 100 / 100
- total rows: 500
- page continuations: 2 / 2 / 2 / 2 / 2
- hit_page_limit: true
- request_ret: 0

Observed date range:
- latest: 2026-10-01
- oldest in 5-page sample: 2024-09-06
- descending order: PASS
- duplicate dates: 0

## Trading Market Master research window

Target window:
- 2026-07-01 through 2026-10-01
- expected KRX trading days: 63

Observed opt50015 rows inside window:
- 63/63
- unique dates: 63
- OI nonnegative: PASS
- OI change field present: PASS

Therefore raw historical OI coverage is sufficient for the 63-day research window.

## Important boundary

Do NOT promote F5 to production-ready yet.

Still unverified:
- exact meaning of time_unit=1 for this TR
- whether A016C000 is continuous/rolled series or contract-specific history
- rollover treatment around expiry
- whether historical values are back-adjusted or otherwise transformed
- no-leakage semantics for replay use

The long-range series shows behavior consistent with contract/roll transitions, so rollover semantics must be verified before F5 can become decision-eligible.

## Next gate

1. inspect opt50007 and opt50016 over the same dates
2. compare price / OI / basis around known rollover points
3. determine continuous-series semantics
4. materialize F5 into Trading Market Master as research-only
5. rerun replay with F5 present, still diagnostic-only until semantics are verified
