# Issue #22 — Bounded run supervisor policy guard (2026-10-24)

**Status: synthetic policy model only — not a scheduler and not Production authorization.**

## Purpose

The durable ledger and Consumer cursor from PR #46, composed with the existing writer/poller path in PR #47, still do not implement a Producer, scheduler, OAuth flow, or live operating-window guard. This slice makes the chosen time/budget/stop policy explicit and testable without adding any of those live capabilities.

## Frozen candidate limits

- Capture passes are planned at offsets 0, 600, 1200, 1800, 2400, and 3000 seconds.
- A run ends at its 3600-second deadline. No seventh pass is planned at 3600 seconds.
- Each pass has exactly six market-data request targets: KOSPI/KOSDAQ crossed with `ka90005`, `ka20001`, and `ka10051`.
- The six-pass plan is 36 market-data request attempts, and the planner raises if this disagrees with the durable state-store budget constant.
- Freshness maximum remains 300 seconds. The known incompatibility with a ten-minute cadence is not hidden or solved by relaxing freshness.
- Two consecutive incomplete passes stop the modeled run.

## Immediate terminal conditions

The pure state transition maps these outcomes to immediate terminal reasons:
- HTTP 429 → `HTTP_429_STOP`
- Authentication failure → `AUTHENTICATION_FAILURE_STOP`
- SQLite/storage lock failure → `STORAGE_LOCK_FAILURE_STOP`
- Request ledger unavailable → `REQUEST_LEDGER_UNAVAILABLE_STOP`
- Cancellation → `CANCELLED_STOP`
- Run deadline reached → `RUN_DEADLINE_STOP`

There is no retry state and no transition that starts another pass. Once stopped, subsequent outcomes leave the progress record unchanged.

## Production readiness checklist only

`production_gate_blockers` is a pure evidence/checklist function. Missing or unapproved evidence yields stable blocker codes. It never enables or starts a feed. By default it reports blocked because:
- the OAuth numeric budget is unset and unapproved;
- official market calendar and exact operating window are unresolved;
- monitoring ownership is not confirmed;
- a Production writer/scheduler integration has not been implemented and validated;
- the historical 198 rejected-event issue is not explained;
- stale-window behavior acceptance is outstanding;
- the required synthetic acceptance and separate Production/maintenance authorizations are not all present.

Even a zero-blocker checklist result is not a direct operation or service-control command. Any future Production work remains subject to separate explicit authorization.

## Non-goals / safety boundary

This package adds no provider client, HTTP dispatch, OAuth token code, scheduler, background task, config setting, production database access, service lifecycle action, port/PID operation, or GitHub Actions workflow. The run plan is deliberately named `build_synthetic_run_plan` and creates immutable in-memory values only.

This design does not calculate or certify the official Korean market calendar. It does not set an OAuth budget. It does not explain the historical 198 rejected events, prove live Consumer GET recovery, or authorize Production operation.

## Validation

A single isolated operator-run PowerShell bundle should pin the current PR head and PR #47 parent, verify the expected four-file scope and `git diff --check`, then run the four focused test files documented in the grouped local test bundle. Expected count is documented there as an expectation only, not a pass claim. No changes should be made automatically if the bundle fails.


## Strict evidence-type validation — follow-on Draft (2026-10-24)

Review found that Python truthiness could treat malformed values such as the string `"false"` or integer `1` as satisfied approvals. The checklist now accepts each approval/evidence flag only when its runtime type is exactly `bool`; malformed fields emit a stable `*_EVIDENCE_INVALID` blocker and still emit that requirement's ordinary missing/unapproved blocker. A non-`ProductionGateEvidence` input returns `PRODUCTION_GATE_EVIDENCE_INVALID`. Malformed OAuth attempt budgets remain blocked.

This is a fail-closed validation hardening of the pure checklist only. It adds no scheduler, provider I/O, OAuth handling, config changes, live wiring, or Production authorization. A zero-blocker calculation remains only a checklist result and does not grant operational permission.


## Cadence/freshness compatibility is an explicit Production-gate item — follow-on Draft (2026-10-24)

The frozen candidate currently has a 600-second capture cadence and a 300-second maximum freshness age. These values do not by themselves establish that data remains inside the freshness window throughout an interval. The previous generic stale-window acceptance checkbox could be marked true without separately documenting the cadence/freshness decision.

The pure gate exposes `cadence_freshness_policy_resolved`, defaulting to false, but that checkbox is not allowed to override a numerical incompatibility. Whenever `MARKET_DATA_CADENCE_SECONDS > MAX_FRESHNESS_AGE_SECONDS`, the checklist always returns `CADENCE_EXCEEDS_FRESHNESS_LIMIT`; if no explicit review is recorded, it additionally returns `CADENCE_FRESHNESS_POLICY_UNRESOLVED`. Thus a `True` flag alone cannot make the current 600-second versus 300-second policy appear safe. The hard blocker can clear only when the modeled cadence is no greater than the modeled maximum freshness age. This code does **not** change either value, relax freshness, derive an official session calendar, or enable Production.


## Read-only Consumer market-state diagnostics — follow-on Draft (2026-10-24)

The existing `/v1/diagnostics/market-ingest` route reports whether capture ingestion is configured and exposes poller/ingestor counters, but it did not summarize the ConsumerRuntime's actual KOSPI/KOSDAQ snapshot presence. The route now includes an additive `runtime_market_snapshots` object for both markets: snapshot availability/time/completeness/component statuses, a compact allowlist of last-observed event metadata (event type, quality, gate action, timestamps, and store sequence), bundle readiness/generation counters, and a conservative reason code.

Reason codes are deliberately limited to:
- `NO_MARKET_EVENTS_OBSERVED`: runtime diagnostics currently contain no market event records for that market.
- `OBSERVED_EVENTS_WITHOUT_SNAPSHOT`: event records exist but no snapshot is currently available; inspect quality/gate details rather than inferring one cause.
- `SNAPSHOT_AVAILABLE`: an in-memory snapshot is present; its completeness and component statuses remain separately visible.

The diagnostic object exposes no event payloads and performs no DB or provider I/O. It does not change snapshot endpoint status codes, configure the capture DB, or make a missing snapshot complete. Synthetic tests exercise disabled/no-event, blocked-event/no-snapshot, and available-but-partial scenarios.
