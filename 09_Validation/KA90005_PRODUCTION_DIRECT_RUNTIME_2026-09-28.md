# ka90005 Production DIRECT_RUNTIME Validation — 2026-09-28

Status: PASS / EXPLICIT PROMOTION REVIEW COMPLETE

## Scope

Validated endpoint:

- `ka90005` / Program Trading Trend
- Production REST
- KOSPI / KRX
- amount basis / minute interval
- read-only only
- execution/orders disabled

The promotion validates ka90005 field semantics, canonical units, pre-open missing-basis behavior, freshness/progression linkage and DQ eligibility. It does not enable the default endpoint registry or any execution capability.

## Production series

Manifest:

`runtime_data/validation/ka90005_production_series_20260928T001656Z.json`

The series contains six bounded Production captures at approximately 10-second intervals.

- capture_count: 6
- total normalized candidates: 161
- execution_used: false
- audit status: `FRESHNESS_TIMESTAMP_AND_PROGRESSION_OBSERVED`
- progression_observed: true
- source_time_regression: false
- payloads_all_identical: false
- auto promotion: false

The first capture contained 26 rows and the following five captures contained 27 rows each.

## Pre-open basis semantics

Production replay exposed a payload shape not present in the earlier demo freeze.

Before the regular session, 13 rows per 27-row capture used:

```text
basis = ""
kospi200 = "0"
```

Observed source times were in the pre-open range 08:31–08:59 KST. After 09:00, basis was populated normally.

Validated rule:

```text
pre-open empty basis -> canonical null / MISSING
never synthesize a numeric basis
normalization remains structurally valid
```

Across the six Production captures:

- basis-missing rows: 78
- Normalizer version: `ka90005-0.2.1`

## Production full-series replay

All six Production Raw captures were replayed using Normalizer v0.2.1 and DQ with explicitly linked Production freshness evidence.

Result:

- candidate_count: 161
- VERIFIED: 161
- ACCEPT: 161
- unverified unit fields: none
- execution used: false

Per-capture Normalizer semantic hashes:

1. `3f24c2c74e62e1669151174ede6ba83b75cd020225813ed519d5e467db6ef053`
2. `46d15c3c7bf5a41783180d8c4c9cfd9b0f44584f6e489271c0bac09c9325fc55`
3. `12baecff80fa19e855d1653cb592266fb0e3423efbbe8d6a7b32693b8fef1754`
4. `f94ce516f1b6aa315261fe2c7f3ced50c237aea88bcaaf073a922fa8dabbacc0`
5. `a90aa1f66e9dc354789079b5dc26f4696aac0e522d874a61630aa07292641539`
6. `4bba2964e70db5d284ef84b210b3d371559286fe0e670ddbccdc7979411891b1`

Representative Production capture:

- capture_id: `120587e2-c9f7-44e2-8e63-9d4d37a608c7`
- row_count: 27
- Normalizer semantic hash: `46d15c3c7bf5a41783180d8c4c9cfd9b0f44584f6e489271c0bac09c9325fc55`
- DQ semantic hash: `d915f7665f2a831190d6cbd9cac63a27e168484f85f941dfdb3c9504a489bb4b`
- DQ: VERIFIED 27 / ACCEPT 27

## Freshness evidence binding

ka90005 DQ was hardened during this review.

`source_verification=DIRECT_RUNTIME` alone is not sufficient to produce VERIFIED.

The replay must also link a valid Production series manifest that confirms:

- Production environment
- execution_used=false
- audit_exit_code=0
- `FRESHNESS_TIMESTAMP_AND_PROGRESSION_OBSERVED`
- progression observed
- no source-time regression
- payloads not all identical
- the replayed capture is a member of that verified series

Without this evidence, DIRECT_RUNTIME remains PARTIAL / DEGRADED.

This prevents manual source-verification flags from bypassing the actual freshness gate.

## Residual diagnostics

Provider net values remain authoritative and are never recomputed.

Across the six Production captures:

- `SOURCE_NET_RECONCILIATION_RESIDUAL`: 112 diagnostics
- maximum residual: one native unit step
  - amount: 1,000,000 KRW
  - quantity: 1,000 shares

These remain WARNING diagnostics only. Raw provider values are preserved.

## Expected-output freeze

Historical Demo Raw is unchanged.

New freeze:

`09_Validation/frozen/ka90005_demo_2026-09-24_v0.2.1.json`

Frozen regression:

- raw payload hash: unchanged / PASS
- raw semantic hash: unchanged / PASS
- row count: PASS
- Normalizer semantic hash: `aa8d6fe3eea2894bdf07d3562f3b0b02c7d91221bc2350c864cf31b2f01cfcea`
- DQ semantic hash: `bb6304e934f89960cb204e7fc30383bfd3c003d579d70df82e1e70a7b74da1d0`
- all frozen checks: PASS

Historical v0.1, v0.1.1 and v0.2.0 freezes remain preserved.

## Historical rejected sample

The 2026-09-24 Production samples showed source times far in the future relative to receive time and were rejected.

They remain recorded as historical rejected evidence and are not used for promotion.

The valid 2026-09-28 market-time Production series supersedes that sample for current runtime verification.

## Regression

At this checkpoint:

- ka90005 focused Normalizer + DQ tests: 10 PASS
- v0.2.1 frozen expected-output regression: PASS
- full Gateway regression: 175 PASS
- execution/orders: DISABLED / NOT AUTHORIZED

## Promotion decision

Explicit review result:

```text
ka90005 source verification -> DIRECT_RUNTIME
Normalizer -> ka90005-0.2.1
DQ VERIFIED -> allowed only with linked valid Production series freshness evidence
pre-open empty basis -> null/MISSING, no synthesis
provider net fields -> preserved, no recomputation
Execution/Orders -> DISABLED / NOT AUTHORIZED
```

Automatic promotion remains disabled.
