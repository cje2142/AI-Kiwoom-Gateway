# ka90005 Production Capture Series v0.1

Status: IMPLEMENTED / WAITING FOR VALID MARKET-TIME RUN  
Date: 2026-09-24

## Purpose

Collect a short bounded sequence of production read-only ka90005 responses and
immediately run the offline freshness/continuity audit.

## Safety boundary

- delegates network calls only to `capture_ka90005_production_readonly.py`
- ka90005 only
- production REST domain fixed by the child capture tool
- execution/orders remain disabled
- production secrets are read only from process environment
- count is bounded to 2..20
- interval is bounded to 5..300 seconds
- no automatic DIRECT_RUNTIME promotion

## Recommended validation run

During a normal KRX regular session, use:

```powershell
python .\09_Validation\tools\run_ka90005_production_series.py --date YYYYMMDD --count 6 --interval-sec 10 --market KOSPI --exchange KRX --basis amount --interval minute --ack-read-only-production-series
```

The run creates local-only SQLite captures plus a local JSON manifest under
`runtime_data/validation`.

## Passing evidence is not automatic promotion

Even when timestamp sanity and progression are observed, the runner always
leaves `direct_runtime_auto_promotion=false`. Promotion requires explicit
review of freshness, continuity, source semantics, and regression evidence.
