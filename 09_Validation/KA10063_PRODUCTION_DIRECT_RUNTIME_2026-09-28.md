# ka10063 Production DIRECT_RUNTIME Validation — 2026-09-28

Status: PASS / EXPLICIT PROMOTION REVIEW COMPLETE

## Scope

Validated endpoint:

- `ka10063` / Intraday Investor Trading
- Production REST
- read-only only
- execution/order capability remained disabled

Validated request profile:

- market: ALL (`000`)
- investor: FOREIGN (`6`)
- exchange: KRX (`1`)
- foreign_all: `1`
- simultaneous_net_buy: `0`

This promotion validates ka10063 field/normalizer/DQ semantics. It does not claim that every selector combination must return non-zero rows.

## Raw capture

- capture_id: `1eeff620-7ac1-42a0-8040-47110196018c`
- row_count: `800`
- return_code: `0`
- payload_sha256: `3629a2a4afdcd34e6aa4781b5c695971eae4287a5c31257f623eae7af37e2d58`
- local Raw store: ignored `runtime_data/validation`; not committed to Git
- execution_enabled: `false`

A narrower KOSPI/FOREIGN/KRX request previously returned zero rows. The broader ALL/FOREIGN/KRX request produced the runtime sample used here.

## Double-sign validation

Observed `--N` counts in 800 production rows:

- netprps_qty: 325
- prev_pot_netprps_qty: 392
- sell_qty: 739
- sell_amt: 577
- netprps_irds: 245
- netprps_amt: 237
- prev_netprps_amt: 278
- netprps_amt_irds: 160

The rule remains field-specific; no global double-minus repair is authorized.

Cross-field reconciliation after interpreting `--N -> -N`:

- quantity level `net = buy + signed_sell`: 800/800 exact
- quantity change `net_change = buy_change - sell_change`: 800/800 exact
- quantity `current - previous = change`: 800/800 exact
- amount level: 800/800 within +/-1 native million-KRW unit; 641/800 exact
- amount change: 800/800 within +/-1 native million-KRW unit; 724/800 exact
- amount `current - previous = change`: 800/800 within +/-1 native million-KRW unit; 651/800 exact

The +/-1 native amount residual is consistent with million-KRW rounding.

## Current-price sign semantics

Production rows:

- positive `cur_prc`: 553
- negative `cur_prc`: 213
- unsigned/zero-direction: 34
- `cur_prc` sign vs `pred_pre` sign: 800/800 consistent
- `pre_sig` vs direction: consistent with rise/fall/unchanged classes
- change-percent reconstruction using `abs(cur_prc)`: 800/800 within 0.01 percentage point
- maximum absolute change-percent error: 0.005 percentage point

Validated canonical rule:

```text
current_price_native_signed_krw = native cur_prc preserved
current_price_krw = abs(cur_prc)
price_sign_semantics = VERIFIED_DIRECTIONAL_PREFIX_ABSOLUTE_PRICE_20260928
```

This is a ka10063-specific rule, not a global price `abs()` rule.

## Replay

Normalizer:

- version: `ka10063-0.1.1`
- candidate_count: `800`
- candidate IDs unique: true
- semantic_hash: `114e4863bef40664e174076016e6d8bd514a2833dbd358f80e7edb4cc008f20c`
- status: `NORMALIZER_REPLAY_PASS`

Data Quality with `source_verification=DIRECT_RUNTIME`:

- VERIFIED: 800
- ACCEPT: 800
- unverified_fields: none
- semantic_hash: `f45cd9d18489e42f373f84d6760f57e2e120f02589b2b740c47bc75cdef78e09`
- status: `DATA_QUALITY_REPLAY_PASS`
- auto-promotion: false

## Regression

- ka10063 focused Normalizer + DQ tests: 12 PASS
- full Gateway regression after semantic update: 173 PASS
- `git diff --check`: PASS

## Promotion decision

Explicit review result:

```text
ka10063 source verification -> DIRECT_RUNTIME
Normalizer -> ka10063-0.1.1
DQ VERIFIED allowed for valid ka10063 runtime candidates
Execution/Orders -> DISABLED / NOT AUTHORIZED
```

The promotion does not enable broker execution and does not enable the default REST endpoint registry automatically.
