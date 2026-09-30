# Ops Retention Policy + Continuity Prep — PASS / READY

Date: 2026-09-30
Scope: retention deletion policy hardening + isolated Apply validation + reboot/next-day continuity checkpoint preparation
Status: RETENTION POLICY PASS / CONTINUITY PREP READY / REAL REBOOT-NEXT-DAY POST EVIDENCE PENDING

## 1. Retention policy decision

The previous retention implementation treated every file older than seven days
under runtime_data as a potential deletion candidate except a small state-file
exception.

That was too broad because runtime_data/validation contains original Production
evidence used for explicit DIRECT_RUNTIME promotion and replay.

The v0.1 retention policy is now fail-closed and allowlist based.

Automatic deletion eligible roots:

- runtime_data/raw
- runtime_data/ops
- runtime_data/shadow_*

Always protected:

- runtime_data/validation
- runtime_data/ops/pids
- runtime_data/ops/state

Any unknown future top-level runtime_data directory:

- protected by default
- reason: UNAPPROVED_RETENTION_ROOT

This prevents newly added runtime components from becoming deletion targets
without explicit retention-policy review.

## 2. Long-term Production evidence protection

runtime_data/validation currently contains Production evidence referenced by
promotion documentation, including Market Snapshot, Sector Snapshot, OpenAPI+
Futures and related validation artifacts.

Current size is small relative to Ops runtime data.

Decision:

- do not apply the seven-day automatic deletion rule to validation evidence
- retain validation evidence until a separate archival policy exists

## 3. Isolated Apply validation

Added:

- 10_Ops/scripts/Retention.Common.ps1
- 10_Ops/scripts/validate_retention_policy.ps1

Authoritative isolated run:

- run_id: 20260930_140728_retention_policy
- production_data_touched: false
- candidate_count: 3
- protected_count: 4
- removed_count: 3
- verdict: PASS

Eight-day-old test files deleted:

- raw/old_raw.ndjson
- ops/logs/old_ops.log
- shadow_demo/old_shadow.ndjson

Eight-day-old test files preserved:

- validation/production/raw.sqlite3
  - VALIDATION_EVIDENCE_LONG_TERM
- ops/pids/adapter.json
  - OPS_IDENTITY_STATE
- ops/state/monitor_state.json
  - OPS_IDENTITY_STATE
- future_component/old.dat
  - UNAPPROVED_RETENTION_ROOT

One-day-old raw file was also preserved.

The disposable sandbox was removed after validation. Only compact summary
evidence remains under Git-ignored runtime_data/ops.

## 4. Production dry-run

Production cleanup was run in dry-run mode after policy hardening.

Observed:

- Gateway: STOPPED
- retention days: 7
- deletion_enabled: false
- Apply requires STOPPED: true
- approved roots: raw / ops / shadow_*
- protected roots: validation / ops/pids / ops/state
- unknown roots: PROTECT
- current >7-day candidates: 0
- removed_count: 0

No Production runtime file was deleted.

## 5. Actual Apply policy

The implementation is now technically validated for deletion, but the
Production configuration remains:

retention_apply_enabled=false

Reason:

- destructive retention should require explicit operator approval
- there are currently no >7-day Production candidates requiring cleanup
- keeping Apply disabled does not block Gateway operation

No automatic deletion was enabled in this batch.

## 6. Continuity checkpoint

Added:

10_Ops/scripts/continuity_checkpoint.ps1

The checkpoint captures only non-secret operational state:

- OS boot timestamp
- Git HEAD / branch / dirty count
- Gateway STOPPED/READY state
- Adapter/Consumer process state
- localhost port-listen booleans
- read-only/manual-login/execution/order/auto-recovery invariants
- retention policy values
- credential-presence booleans only
- validation/raw file counts

PRE and POST comparison checks include:

- read-only mode preserved
- PC auto-start remains disabled
- manual OpenAPI login preserved
- execution disabled
- orders unauthorized
- auto recovery disabled
- retention days preserved
- credential presence zero
- validation evidence still present
- Gateway remains STOPPED after boot
- ports 18765/18766 not unexpectedly listening

Optional real-event gates:

- -RequireBootChange -> boot_time_changed must be true
- -RequireDateChange -> local_date_changed must be true

Same-boot comparison logic was executed and all base checks passed.

A final clean-HEAD PRE checkpoint is to be captured after this change is
committed. Actual reboot / next-trading-day POST evidence remains pending a real
external event and must not be simulated as if it occurred.

## 7. Regression

Focused retention/continuity + recent Ops regression:

- 18 PASS

Full Gateway regression:

- 240 PASS
- one known Starlette/httpx deprecation warning

Frozen data-contract paths:

- unchanged

## Decision

Retention policy hardening is accepted.

Continuity tooling is READY, but actual reboot / next-trading-day continuity is
not yet claimed as PASS.

Next practical evidence:

1. after a real PC reboot, run POST with -RequireBootChange
2. on a later trading date, run POST with -RequireDateChange as appropriate
3. verify Gateway remains manual-start/manual-login and then perform a normal
   Production READY check
4. keep retention Apply OFF until explicit operator approval


## 8. Real reboot follow-up completed

A real Windows reboot was subsequently executed and validated.

Result:

- POST `-RequireBootChange`: PASS
- actual boot timestamp changed
- Gateway remained STOPPED after boot
- ports 18765/18766 remained closed
- read-only/manual-login policy preserved
- credentials remained absent
- retention Apply remained disabled
- manual Gateway start restored WAITING_FOR_OPENAPI_LOGIN
- manual OpenAPI+ Production login restored READY / PRODUCTION / A016C000 / RealtimeRegistered

Live trade/orderbook callbacks were not observed in the post-login check
(AdapterSequence=0, event_count=0), so callback continuity remains a separate
next-active-market follow-up.

See:

`09_Validation/OPS_REBOOT_CONTINUITY_2026-09-30.md`
