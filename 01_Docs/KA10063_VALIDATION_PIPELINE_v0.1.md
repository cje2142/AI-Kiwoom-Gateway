# ka10063 Validation Pipeline v0.1

Status: IMPLEMENTED / RUNTIME SAMPLE PENDING  
Date: 2026-09-24

## Implemented path

```text
ka10063 Raw Capture
-> Normalizer ka10063-0.1.0
-> Data Quality v0.1
-> deterministic replay
-> runtime evidence review
-> expected-output freeze
-> DIRECT_RUNTIME promotion review
```

## Runtime semantics already fixed from official specification

- response root: `opmr_invsr_trde`
- amount fields: million KRW -> canonical KRW
- quantity fields: one share -> canonical SHARE
- participant identity: request-context `invsr` only
- response source timestamp: unavailable; canonical source_time remains null/MISSING
- freshness basis: received_at
- current-price sign semantics: pending direct runtime validation

## Safety

Demo and production capture tools both keep execution disabled. Production requires
`--ack-read-only-production` and reads credentials only from
`KIWOOM_APP_KEY` / `KIWOOM_APP_SECRET`.
