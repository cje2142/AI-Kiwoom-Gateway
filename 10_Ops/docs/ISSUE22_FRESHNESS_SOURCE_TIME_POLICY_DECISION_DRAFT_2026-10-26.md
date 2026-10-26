# Issue #22 — Freshness / Source-Time / Cadence Policy Decision Draft
Date: 2026-10-26 KST
Repository: `cje2142/AI-Kiwoom-Gateway`
Issue: [#22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
Status: **DRAFT — NOT APPROVED — DESIGN ONLY**

## 1. Purpose and decision boundary

This draft consolidates policy decisions that must be made before implementation or another runtime observation. It does not modify production settings, the 300-second freshness gate, code, database state, capture cadence, request limits, execution permissions, or recovery status.

Current operational state remains:
- Freshness gate: 300 seconds.
- Latest grouped audit: `OFFLINE_POLICY_AUDIT_FAIL` / `FAIL_OR_UNAVAILABLE`.
- Six persisted market/endpoint rows; payload SHA/size/JSON failures = 0; HTTP 200 and provider return code 0 for those six captured calls.
- All six rows have missing or unverified provider `source_time`.
- Maximum observed age based on receive/capture timestamps: 28,091.84 seconds.
- Captured cadence under discussion: 600 seconds.
- Recovery: `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`.
- One explicitly authorized bounded Production capture has already been used. No further Production API/OAuth calls are authorized by this draft.

The successful storage/transport checks do not establish source-time validity or freshness at a future decision point.

## 2. Decision table

**Decision status:** P1 is **ACCEPTED (option A)** at `2026-10-27T08:12:57+09:00`; P2 is **ACCEPTED (option A)** at `2026-10-27T08:15:24+09:00`; P3 is **ACCEPTED (option A)** at `2026-10-27T08:17:53+09:00`; P4 (capture cadence vs freshness in the original P1–P10 worksheet) is **ACCEPTED (option A)** at `2026-10-27T08:19:57+09:00`; P5 (market session/holiday/data-quality separation) is **ACCEPTED (option A)** at `2026-10-27T08:23:27+09:00`; P6 (timestamp timezone/clock/future-time handling) is **ACCEPTED (option A)** at `2026-10-27T08:27:29+09:00`; P7 (database identity/path) is **ACCEPTED (option A)** at `2026-10-27T08:29:43+09:00`; P8 (durable cursor/checkpoint/restart/replay) is **ACCEPTED (option A)** at `2026-10-27T08:31:40+09:00`; P9 (request/OAuth budgets and deterministic stop/retry rules) is **ACCEPTED (option A)** at `2026-10-27T08:34:20+09:00`; P10 (keep recovery undeclared until all gates pass) is **ACCEPTED — recommended option A** at `2026-10-27T08:36:59+09:00`. All ten policy interviews are recorded as accepted recommendations; these are policy decisions only and do not authorize a runtime call or change any configuration/database/runtime behavior. Legacy aliases map session/holiday to canonical P5, timezone/clock to P6, database identity/path to P7, cursor/replay to P8, request/OAuth budget plus error/stop/retry rows to canonical P9, and recovery declaration to canonical P10.

| Decision | Current evidence / conflict | Fail-closed proposal for review | Alternative requiring explicit approval | Status |
|---|---|---|---|---|
| Missing provider `source_time` | Six of six raw capture rows have source time missing/unverified. | Keep freshness/market decision `UNVERIFIED` or `BLOCKED`; do not synthesize source time from request, receive, capture-complete, or audit timestamps. | Accept a documented provider field mapping only after schema evidence and offline tests prove semantics. | ACCEPT — option A; fail closed on missing/unverified source time (`2026-10-27T08:12:57+09:00`) |
| Freshness clock | Receive/capture timestamps measure when the gateway observed the payload, not necessarily when the market observation was valid. | For market-freshness decisions, require a trustworthy source timestamp; keep missing/invalid/future-out-of-tolerance timestamps blocked. Record receive time separately for transport diagnostics. | A separately named receive-age/transport-liveness metric may be introduced, but it must not be relabeled as market freshness. | ACCEPT — option A; market freshness uses validated provider `source_time`; receive/capture age remains a separate transport diagnostic (`2026-10-27T08:15:24+09:00`) |
| 300-second gate vs 600-second cadence | A 600-second capture interval cannot guarantee continuous satisfaction of a 300-second max-age gate. Latest observed age is far above the gate. | Preserve the 300-second gate. Do not call an observation fresh merely because a capture completed successfully. Keep the freshness audit failing until fresh evidence meets the approved rule. | Owner may approve a faster cadence or a formally revised freshness policy; either choice requires an explicit recorded decision and impact assessment before changing settings. | ACCEPT — option A; preserve the existing 300-second gate, evaluate cadence separately after documenting request/token budgets and processing delay (`2026-10-27T08:17:53+09:00`) |
| Market hours, holidays, and out-of-session data | Session state and holiday-calendar behavior have not been demonstrated by the grouped audit. | Distinguish market-session state from data-quality state. A closed market must not silently turn stale or unverified data into fresh data for executable decisions. | Permit a labeled last-known snapshot for non-executable display only under an explicitly approved rule. | ACCEPT — option A; separate market session/calendar state from data quality; stale/unverified data cannot pass executable decisions (`2026-10-27T08:23:27+09:00`) |
| Clock / timestamp normalization | Timestamp timezone, clock skew tolerance, and future-time behavior require a defined contract. | Normalize comparable timestamps to a documented timezone; fail closed for missing, malformed, incomparable, or beyond-approved-skew future times. Do not invent a numeric skew tolerance here. | Approve a numeric tolerance after documenting clock source and measurement evidence. | ACCEPT — option A; fail closed until provider mapping, timezone normalization, clock source and measured/approved skew tolerance are evidenced; do not invent a numeric tolerance (`2026-10-27T08:27:29+09:00`) |
| Database identity and path | Runtime evidence must be bound to the intended database file, not only a familiar path string. | Require a resolved absolute path and evidence tying the report to the same database instance/file; stop on path/identity mismatch. No DB file may be replaced or reset as part of this work. | Any alternate DB location requires explicit path and evidence policy approval. | ACCEPT — option A; require resolved absolute path and evidence tying the audit/report to the exact intended DB file/instance; stop on mismatch; never replace/reset the existing DB (`2026-10-27T08:29:43+09:00`) |
| Cursor/checkpoint and restart | Durable start cursor, transaction boundary, and duplicate replay semantics require verification. | Advance a durable cursor/checkpoint only after validated events are committed successfully; preserve the last good checkpoint on failure; document idempotent replay behavior before enabling polling. | Any weaker or lossy restart contract requires explicit approval. | ACCEPT — option A; advance the durable monotonic checkpoint only after validated events commit; preserve the last good checkpoint on failure; verify at-least-once replay and crash boundaries; do not claim exactly-once without proof (`2026-10-27T08:31:40+09:00`) |
| Request and OAuth budgets | The authorized one-time bounded capture is already consumed; numeric ongoing budgets and stop rules are not approved. | No further provider/OAuth calls until a separate approval specifies endpoint allowlist, maximum endpoint/token counts, time window, output path, deadline, and stop rules. | A future bounded runtime observation can be approved with exact limits and a disposable, unique output location. | ACCEPT — option A; no Production/provider/OAuth call until exact endpoint allowlist, per-run/window request and token ceilings, deadline, retry policy, output path and stop conditions have separate explicit approval (`2026-10-27T08:34:20+09:00`) |
| Error stop rules | HTTP 429/auth failures, storage lock, invalid payload, missing source time, deadline, and unexpected endpoint/result shape require deterministic handling. | Stop the current bounded run on unapproved/unexpected conditions; do not silently widen scope or retry provider calls without an approved retry budget. Preserve evidence and report the exact stop cause. | Retry/backoff behavior may be approved only with numeric ceilings and tests. | PENDING |
| Recovery declaration | Current recovery state is `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`. Offline checks do not prove live readiness. | Preserve the current recovery state. Do not infer operational recovery from normalization, SQLite quick-check, or API health alone. | Recovery may be considered only after a separately approved verification satisfies all source-time, freshness, session, persistence, and stop-rule gates. | ACCEPT — recommended option A; keep `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED` until separately authorized fresh evidence passes all gates; offline/synthetic PASS is not live recovery proof (`2026-10-27T08:36:59+09:00`) |

## 3. Explicit non-decisions

This draft does **not**:
- Change the 300-second freshness gate or 600-second cadence.
- Set a new polling frequency, clock-skew tolerance, retry count, request/token budget, or retention period.
- Fill, derive, or backfill provider `source_time`.
- Start/restart Consumer or Poller processes.
- Perform Production API/OAuth calls.
- Modify databases, existing captures, audit reports, canonical checkout, `main`, or PR merge state.
- Enable execution, authorize orders, declare recovery, or close Issue #22.

## 4. Required approval record

Before implementation, an operator/policy owner must record one explicit decision for every table row:
1. Approved choice or “remain blocked / no change”.
2. Rationale and supporting evidence.
3. Any numeric parameters, with units and responsible owner.
4. Failure / stop behavior.
5. Test and evidence required to verify the decision.
6. Approval identity and timestamp.

Until that approval record exists, implementation work and runtime re-validation remain blocked. Code and tests should be reviewed offline only; no GitHub Actions are to be invoked.

## 5. Recommended direction (proposal only; not approved configuration)

The recommended path is **fail-closed, preserve current gates, and resolve evidence/policy gaps before implementation**:

1. **Provider source time:** Keep market-freshness and decision eligibility `UNVERIFIED/BLOCKED` when source time is missing, malformed, incomparable, or not demonstrably mapped to the provider's actual observation time. Never backfill it from request, receive, capture-complete, or audit time.
2. **Freshness gate:** Keep the existing 300-second gate unchanged. Calculate market-data age from a validated provider source timestamp at the actual decision time. Report receive/capture age separately as a transport/ingestion diagnostic; do not use it as a substitute for market freshness.
3. **Cadence conflict:** Treat the current 600-second cadence as **incompatible with a guaranteed 300-second maximum age**. Do not label the current feed fresh or enable market decisions on this evidence. Do not set a new cadence until the provider's per-endpoint limits, total cycle cost, OAuth budget, retries, and processing overhead are documented. Then propose a cadence with operational margin below the 300-second gate for an explicit owner decision.
4. **Market sessions:** Keep session/calendar state separate from data quality. Outside-session or holiday snapshots may be shown as clearly labelled last-known data only if approved for non-executable display; they must not silently pass the executable freshness gate.
5. **Timestamps and clocks:** Define the source field mapping, timezone, normalization, clock source, future-time handling, and tolerance from evidence. Until that contract is verified, fail closed; do not invent a skew threshold.
6. **Persistence and restart:** Verify database identity/path and design durable cursor/checkpoint, transaction, duplicate/replay and crash-recovery semantics offline before permitting a poller to run. Do not reset, replace, or migrate the existing database as part of this investigation.
7. **Budgets and stop rules:** Keep Production/OAuth calls prohibited. Any later bounded runtime request must have a separate, explicit approval that names endpoint allowlist, count/time limits, token budget, output path, retry policy, and deterministic stop rules.
8. **Recovery:** Keep `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`. Only new, explicitly authorized evidence passing source-time, freshness, session, persistence, and stop-rule gates can support a later recovery review.

### Proposed next-work sequence

- **A. Review approval packet (GitHub-only):** Policy owner records accept/reject/defer for each recommendation, rationale, evidence requirement, responsible owner, and any required numeric parameter. Until then, all rows remain pending.
- **B. Offline implementation mapping (after policy review):** On the pinned source commit and existing PR candidates, map every accepted policy to existing code/tests and identify the smallest actual gap. Do not create a new feature PR just to continue activity.
- **C. One grouped local validation (only if the offline review requires it):** Deliver one PowerShell block containing all needed read-only preflight and offline tests. Preserve the current checkout and all 3,162 untracked files; use a unique output directory and capture each command's exit code. Do not issue repeated small local command batches.
- **D. Runtime check (separate authorization only):** No Production API/OAuth calls or Consumer/Poller lifecycle actions until the operator separately approves the exact bounded scope.

These are recommendations for review, **not a policy-owner approval**. No setting, code, database, process, permission, recovery status, or Issue state changes because of this section.


## Policy owner decision worksheet — P1–P10 (2026-10-26 KST)

**Original P1–P10 decision worksheet status: P1–P10 ACCEPT (options A / recommendation accepted).** P4 means capture cadence, P5 means session/holiday/data-quality separation, P6 means timestamp/timezone/clock handling, P7 means database identity/path, P8 means durable cursor/checkpoint/replay, P9 means request/OAuth budgets plus stop/retry rules, and P10 means recovery remains undeclared until all gates pass. The alternate condensed table retains legacy numbering: P4 session/holiday maps to canonical P5, P5 timezone maps to canonical P6, P6 database identity/path maps to canonical P7, P7 durable cursor/replay maps to canonical P8, both P8 budget / P9 stop-rule rows map to canonical P9, and recovery maps to canonical P10. Official settings, DB files, and runtime state remain unchanged; operational recovery is still not declared.

| ID | Decision to record | Recommended default for review | Decision | Rationale / evidence | Owner / approval time |
|---|---|---|---|---|---|
| P1 | Provider `source_time` missing/invalid | Keep `UNVERIFIED/BLOCKED`; never synthesize from receive/capture/request time | ACCEPT | Operator selected option A: fail closed; never replace missing source time with request/receive/capture/audit time. Evidence: six of six captured rows missing/unverified source time. | Project operator — explicit interview decision, 2026-10-27T08:12:57+09:00 |
| P2 | Freshness age basis | Use validated provider source time for market freshness; track receive age separately | ACCEPT | Interview choice A: use validated provider `source_time` for market freshness; keep receive/capture age separate and never use it as a substitute. Evidence: latest audit establishes transport age only. | Project operator — explicit interview decision, 2026-10-27T08:15:24+09:00 |
| P3 | 300-second freshness gate | Preserve existing 300-second gate | ACCEPT | Interview choice A: keep the 300-second limit unchanged; if freshness cannot be proven, continue blocking rather than weakening the gate to fit the 600-second cadence. | Project operator — explicit interview decision, 2026-10-27T08:17:53+09:00 |
| P4 | Capture cadence vs freshness | Keep current value unchanged until request/token/cycle budgets are evidenced; do not claim 600-second cadence guarantees 300-second freshness | ACCEPT | Interview choice A: keep current cadence and request limits unchanged for now; do not claim the 600-second cadence guarantees the 300-second gate. Analyze alternatives only after endpoint limits, OAuth/token budget, cycle cost and processing delay are evidenced. | Project operator — explicit interview decision, 2026-10-27T08:19:57+09:00 |
| P5 | Market session / holiday / last-known display | Separate session state from data-quality state; do not allow stale data to pass executable gate | ACCEPT | Interview choice A: maintain separate session/calendar and data-quality states; closed-session status cannot convert stale or unverified data into fresh data for executable decisions. | Project operator — explicit interview decision, 2026-10-27T08:23:27+09:00 |
| P6 | Timestamp timezone / clock / future-time tolerance | Fail closed until mapping, timezone and tolerance are supported by evidence | ACCEPT | Interview choice A: keep freshness/decision eligibility blocked until provider source-time mapping, timezone normalization, clock source and an evidence-based approved skew tolerance are documented. Do not invent a numeric tolerance or silently adjust future timestamps. | Project operator — explicit interview decision, 2026-10-27T08:27:29+09:00 |
| P7 | Database identity and path | Require resolved path and evidence of exact DB identity; do not replace/reset DB | ACCEPT | Interview choice A: require a resolved absolute path and evidence that the audit/report uses the exact intended DB file/instance; stop if identity/path mismatches. Do not replace, reset, migrate, or overwrite the existing DB as part of this investigation. | Project operator — explicit interview decision, 2026-10-27T08:29:43+09:00 |
| P8 | Cursor/checkpoint/restart/replay | Require durable monotonic checkpoint; document at-least-once replay and transaction semantics | ACCEPT | Interview choice A: advance a durable monotonic checkpoint only after validated events commit; preserve the last good checkpoint on failure; test restart/crash and duplicate replay behavior. Treat delivery as at-least-once unless exactly-once semantics are independently proven. | Project operator — explicit interview decision, 2026-10-27T08:31:40+09:00 |
| P9 | Request/OAuth budget and stop rules | No Production/OAuth calls until exact endpoint, total request/token, time/deadline, retry and stop rules are explicitly approved | ACCEPT | Interview choice A: keep provider/Production/OAuth calls prohibited until explicit approval defines endpoint allowlist, per-run and per-window request/token caps, total deadline, retry/backoff policy, unique output path, and deterministic stop conditions. This policy acceptance is not itself runtime-call authorization. | Project operator — explicit interview decision, 2026-10-27T08:34:20+09:00 |
| P10 | Recovery declaration | Keep `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED` until separately approved evidence passes all gates | ACCEPT | User requested to proceed with the recommendation: keep recovery `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED` until separately authorized, fresh evidence passes all approved source-time, freshness, session/calendar, persistence/checkpoint, and stop-rule gates. Offline/synthetic tests, normalization, SQLite quick-check, or API health alone are insufficient. This records the recovery-declaration policy; it does not declare recovery. | Project operator — recommendation accepted, 2026-10-27T08:36:59+09:00 |

### Decision submission format

For each P1–P10, the policy owner should record:
- `ACCEPT`, `REJECT`, or `DEFER` (a rejected recommendation must include the approved alternative; `DEFER` keeps the relevant control fail-closed).
- Evidence and rationale.
- Responsible owner.
- Any numeric parameter and its unit, including its source/rate-limit basis.
- Approval timestamp.

No row should be marked accepted solely because this worksheet or the synthetic PR tests exist. Until the decision record is complete, implementation and runtime re-validation remain blocked.


## 6. Required approval record

Before implementation, an operator/policy owner must record one explicit decision for every table row:
1. Approved choice, rejected choice, or “remain blocked / no change”.
2. Rationale and supporting evidence.
3. Any numeric parameters, with units and responsible owner.
4. Failure / stop behavior.
5. Test and evidence required to verify the decision.
6. Approval identity and timestamp.

Until that approval record exists, implementation work and runtime re-validation remain blocked. Code and tests should be reviewed offline only; no GitHub Actions are to be invoked.

## 7. Current status and next step

- Policy recommendations: **DRAFTED — OWNER REVIEW PENDING**.
- Approved policy/configuration changes: **NONE**.
- Next step: review and record explicit decisions for the policy table; only then do an offline code/test mapping against the pinned source.
- Local work: none required for this policy review. If local validation becomes necessary, all required read-only checks and offline tests will be provided together in one PowerShell block.
- No values change as a result of this draft.


## 8. Operator-review worksheet — per-row decision status

This alternate condensed table retains legacy numbering and is not the authoritative interview numbering. The capture-cadence P4 decision remains as recorded in the original P1–P10 worksheet. The session/holiday row P4 aliases canonical P5; timezone/clock row P5 aliases canonical P6; database identity/source-path row P6 aliases canonical P7; durable cursor/replay row P7 aliases canonical P8. The condensed request/OAuth budget row P8 and error/stop/retry row P9 are both aliases for canonical P9. Their ACCEPT statuses reflect only the explicit P9 policy choice: no provider/Production/OAuth calls until exact scope, numeric budgets, deadline, retry policy, output path and stop conditions have separate approval. The recovery row labelled P10 is canonical P10 and is ACCEPTED as a rule to keep `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED` until separately authorized fresh evidence passes all gates; it does not say that recovery has occurred.

| ID | Topic | Recommended default for review | Decision (ACCEPT / REJECT / DEFER) | Rationale / evidence | Owner | Approval timestamp |
|---|---|---|---|---|---|---|
| P1 | Missing/unverified provider `source_time` | Keep `UNVERIFIED/BLOCKED`; never substitute request/receive/capture/audit times | **ACCEPT** | Operator selected option A: keep market freshness/decision eligibility `UNVERIFIED/BLOCKED`; never substitute request/receive/capture/audit time. Evidence: six of six stored rows missing/unverified source time. | Project operator — explicit interview decision | 2026-10-27T08:12:57+09:00 |
| P2 | Market-freshness clock | Use validated provider source time for market freshness; track receive age separately | **ACCEPT** | Interview choice A: market freshness/decision eligibility requires validated provider `source_time`; receive/capture age is transport-only evidence and cannot substitute. Latest audit establishes receive/capture age only. | Project operator — explicit interview decision | 2026-10-27T08:15:24+09:00 |
| P3 | Freshness gate and cadence | Preserve 300-second gate; do not claim 600-second cadence guarantees freshness; calculate alternatives only after documented budgets | **ACCEPT** | Interview choice A: retain the 300-second gate; current 600-second cadence is not proof of freshness. Any cadence proposal needs documented request/token budgets and processing delay and a separate decision. | Project operator — explicit interview decision | 2026-10-27T08:17:53+09:00 |
| P4 | Session/holiday/last-known data | Separate session state from data quality; no silent pass for executable decisions | **ACCEPT — topic decision recorded as canonical P5** | This legacy row duplicates canonical P5. Interview choice A applies to separating session/calendar state from data quality and preventing stale/unverified data from passing executable decisions. It does not approve a stale-data display feature or settle the specific calendar/window implementation. | Project operator — explicit P5 decision | 2026-10-27T08:23:27+09:00 |
| P5 | Timezone/clock/future timestamps | Define mapping and tolerance from evidence; fail closed meanwhile | **ACCEPT — topic decision recorded as canonical P6** | This legacy row duplicates canonical P6. Interview choice A applies only to fail-closed timestamp mapping/timezone/clock/tolerance handling; it does not approve any numeric tolerance or change timestamp values. | Project operator — explicit P6 decision | 2026-10-27T08:27:29+09:00 |
| P6 | DB identity/source path | Require exact source DB identity and a separate checkpoint DB | **ACCEPT — topic decision recorded as canonical P7** | This legacy row duplicates canonical P7 database identity/path handling. Interview choice A requires exact DB identity evidence and fail-closed behavior on mismatch; it does not approve creating or changing a checkpoint DB path. | Project operator — explicit P7 decision | 2026-10-27T08:29:43+09:00 |
| P7 | Durable cursor/replay | Validate at-least-once semantics and crash boundaries; do not claim exactly-once | **ACCEPT — topic decision recorded as canonical P8** | This legacy row duplicates canonical P8 cursor/checkpoint/restart policy. Interview choice A requires durable monotonic checkpoint updates after successful commit, preservation of the last good checkpoint on failure, and at-least-once replay/crash-boundary validation; it does not claim exactly-once. | Project operator — explicit P8 decision | 2026-10-27T08:31:40+09:00 |
| P8 | Request/OAuth budgets | No new Production/OAuth calls without a separate approval naming exact numeric limits and endpoint scope | **ACCEPT — topic decision recorded as canonical P9** | This legacy row duplicates the budget half of canonical P9. Interview choice A keeps all provider/Production/OAuth calls prohibited until exact endpoint and numeric budget limits are separately approved; it does not authorize calls now. | Project operator — explicit P9 decision | 2026-10-27T08:34:20+09:00 |
| P9 | Error/stop/retry rules | Fail closed for 429, auth, lock, malformed data, deadline, and unexpected response; no unapproved retries | **ACCEPT — topic decision recorded as canonical P9** | This legacy row duplicates the stop/retry half of canonical P9. Define deterministic stop behavior and bounded retry policy before any separately authorized run; until then, fail closed on 429, auth, storage lock, malformed/unexpected response, and deadline. | Project operator — explicit P9 decision | 2026-10-27T08:34:20+09:00 |
| P10 | Recovery declaration | Keep `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED` until all approved gates pass | **ACCEPT — recommendation accepted** | Keep recovery undeclared until separately authorized fresh evidence passes every approved gate; offline/synthetic PASS does not prove live recovery. This is a policy decision, not a recovery declaration. | Project operator — recommendation accepted | 2026-10-27T08:36:59+09:00 |

### Decision submission format
For every row, the policy owner must provide:
- Decision: `ACCEPT`, `REJECT` (with replacement decision), or `DEFER`.
- Rationale and evidence.
- Responsible owner.
- Any numeric parameters and units, with source/rate-limit basis.
- Approval timestamp.

An omitted item stays `PENDING`. A `DEFER` leaves the relevant control fail-closed. No rows may be marked approved merely because this worksheet was written or the engineering workflow is continuing. Until the decision record is supplied, implementation, local tests, runtime re-validation, configuration change, Production/OAuth calls, and recovery declaration remain blocked.
