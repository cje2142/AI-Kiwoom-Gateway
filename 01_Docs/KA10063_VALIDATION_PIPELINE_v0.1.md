# ka10063 Validation Pipeline v0.1

Status: DIRECT_RUNTIME VALIDATED / EXPECTED-OUTPUT FREEZE READY
Date: 2026-09-28

## Implemented path

```text
ka10063 Raw Capture
-> Normalizer ka10063-0.1.1
-> Data Quality v0.1
-> deterministic replay
-> runtime evidence review
-> expected-output freeze review
-> DIRECT_RUNTIME promotion review PASS
```

## Runtime semantics

- response root: `opmr_invsr_trde`
- amount fields: million KRW -> canonical KRW
- quantity fields: one share -> canonical SHARE
- participant identity: request-context `invsr` only
- response source timestamp: unavailable; canonical source_time remains null/MISSING
- freshness basis: `received_at` only because the response contract has no source timestamp
- current-price native sign: verified as directional prefix from 2026-09-28 production runtime
- canonical current price: `abs(cur_prc)`; native signed value is preserved
- double-minus parsing: field-specific only; never global

## Production runtime evidence

- request profile: ALL market / FOREIGN / KRX / foreign_all=1
- row_count: 800
- capture_id: `1eeff620-7ac1-42a0-8040-47110196018c`
- Normalizer replay: PASS / 800 candidates
- DQ DIRECT_RUNTIME replay: VERIFIED 800 / ACCEPT 800
- unverified fields: none
- full regression: 173 PASS
- evidence: `09_Validation/KA10063_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`

A narrower selector can legitimately return zero rows; DIRECT_RUNTIME promotion covers validated semantics, not a guarantee of row availability for every request combination.

## Safety

Production capture remains read-only. The tool requires
`--ack-read-only-production` and reads credentials only from
`KIWOOM_APP_KEY` / `KIWOOM_APP_SECRET`.

Execution/Orders remain DISABLED / NOT AUTHORIZED. DIRECT_RUNTIME promotion does not enable the default endpoint registry automatically.
