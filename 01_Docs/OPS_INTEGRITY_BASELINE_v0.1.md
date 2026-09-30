# Ops Integrity Baseline v0.1

Date: 2026-09-30
Status: BASELINE READY / VALIDATOR PASS

## Purpose

Detect local operational drift that Git cleanliness alone may not cover,
including the built OpenAPI+ Adapter executable.

Baseline:

10_Ops/config/ops_integrity_baseline_v0.1.json

Validator:

10_Ops/scripts/validate_ops_integrity.ps1

## Scope

The baseline currently covers 14 critical operational files:

- core Ops configuration
- Remote Transport policy
- Retention / Archive policy
- Ops.Common
- start / stop / status scripts
- monitor
- Stable Operations Readiness
- operation checklist
- Daily Open / Daily Close reports
- local built OpenAPI+ Adapter executable
- Consumer runner

SHA256 and byte size are both checked.

## Fail-closed behavior

Any of the following produces REVIEW_REQUIRED:

- missing file
- SHA256 mismatch
- file-size mismatch

The validator never repairs or replaces a file automatically.

## Privacy

The validator output does not expose expected or actual hash values.

It reports only:

- path
- kind
- existence
- expected / actual byte size
- size_match
- hash_match

No credentials, account identifiers or market payloads are involved.

## Stable Readiness integration

Stable Operations Readiness now requires:

ops_integrity_pass=true

Therefore a critical local runtime drift prevents Core Stable Operations from
being approved, and consequently prevents Daily Open preflight approval.

## Baseline maintenance

The baseline must only be updated when a critical runtime file is intentionally
changed and that change has passed:

1. code review / intended change verification
2. focused regression
3. full regression
4. security audit
5. new baseline hash capture
6. clean-HEAD Stable Operations Readiness

Do not update the baseline merely to silence a mismatch.
