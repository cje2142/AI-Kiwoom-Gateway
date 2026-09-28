# ka90005 Production Capture Series v0.1

Status: PRODUCTION DIRECT_RUNTIME VALIDATED
Date: 2026-09-28

## Purpose

Collect a short bounded sequence of production read-only ka90005 responses and
run offline freshness/progression plus deterministic Normalizer/DQ validation.

## Safety boundary

- delegates network calls only to `capture_ka90005_production_readonly.py`
- ka90005 only
- production REST domain fixed by the child capture tool
- execution/orders remain disabled
- production secrets are read only from process environment
- count is bounded to 2..20
- interval is bounded to 5..300 seconds
- no automatic DIRECT_RUNTIME promotion

## Valid Production run — 2026-09-28

The validated run used:

```text
date: 20260928
count: 6
interval: 10 sec
market: KOSPI
exchange: KRX
basis: amount
interval type: minute
```

Result:

- six Production captures
- 161 normalized candidates
- freshness status: `FRESHNESS_TIMESTAMP_AND_PROGRESSION_OBSERVED`
- payload/source-time progression observed
- source-time regression: false
- execution_used: false
- Normalizer v0.2.1 full-series replay: PASS
- DQ with linked Production freshness evidence: VERIFIED 161 / ACCEPT 161
- explicit DIRECT_RUNTIME promotion review: PASS
- automatic promotion: false

## Pre-open payload rule

Production data showed that `basis` may be an empty string before the regular
session while `kospi200` remains zero.

Normalizer v0.2.1 preserves this as:

```text
basis = null
normalization.missing_fields includes basis
no synthetic value
```

## Freshness binding

ka90005 DIRECT_RUNTIME DQ cannot reach VERIFIED from a source-verification flag
alone. The replay must link a passing Production series manifest containing the
capture being evaluated.

## Recommended validation run

```powershell
python .\09_Validation\tools\run_ka90005_production_series.py --date YYYYMMDD --count 6 --interval-sec 10 --market KOSPI --exchange KRX --basis amount --interval minute --ack-read-only-production-series
```

The run creates local-only SQLite captures plus a local JSON manifest under
`runtime_data/validation`.

## Evidence

Sanitized validation journal:

`09_Validation/KA90005_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`

Raw Production captures remain local and Git-ignored.
