# AI-Kiwoom-Gateway
## Replay Validation Protocol v0.1

Status: DESIGNED  
Date: 2026-09-24

## 1. Purpose

Define the repeatable validation path used to promote a source mapping toward DIRECT_RUNTIME.

## 2. Validation Flow

```text
Live Capture
-> Raw integrity check
-> Native key/FID comparison
-> unit/sign/timestamp verification
-> Normalizer replay
-> Data Quality replay
-> expected output freeze
-> regression replay
-> sanitized compact sample bundle
-> DIRECT_RUNTIME promotion review
```

## 3. Endpoint Independence

Validate separately:

- ka90005
- ka10063
- 0B
- 0D

Passing one endpoint does not promote another.

## 4. Minimum Checks

- actual native key/FID exists
- unit is confirmed
- sign semantics are confirmed
- timestamp semantics are confirmed
- missing vs zero behavior is confirmed
- Raw payload hash passes
- same Raw + pinned versions yields same semantic output
- known DATA_GAP remains visible
- no secret is present in the sample bundle

## 5. Replay Clock

Use VIRTUAL clock. Wall clock may measure processing performance only and must not determine historical freshness.

## 6. Regression Equality

Compare stable semantics:

- candidate_id
- canonical payload
- source identity
- source time
- lineage including store_sequence
- normalization result
- Data Quality result

Exclude volatile runtime fields such as replay_id, processing duration, publisher sequence and normalized_at.

## 7. Semantic Hash

A semantic hash may be built from sorted canonical JSON with stable numeric serialization and volatile fields removed.

## 8. GitHub Sample Policy

Only small, representative, sanitized and immutable validation samples may be committed. Full high-frequency 0B/0D streams remain local.
