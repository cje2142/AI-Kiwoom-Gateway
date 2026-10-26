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

Every row remains **PENDING OWNER/OPERATOR DECISION**. The suggested defaults below are fail-closed recommendations, not approved configuration.

| Decision | Current evidence / conflict | Fail-closed proposal for review | Alternative requiring explicit approval | Status |
|---|---|---|---|---|
| Missing provider `source_time` | Six of six raw capture rows have source time missing/unverified. | Keep freshness/market decision `UNVERIFIED` or `BLOCKED`; do not synthesize source time from request, receive, capture-complete, or audit timestamps. | Accept a documented provider field mapping only after schema evidence and offline tests prove semantics. | PENDING |
| Freshness clock | Receive/capture timestamps measure when the gateway observed the payload, not necessarily when the market observation was valid. | For market-freshness decisions, require a trustworthy source timestamp; keep missing/invalid/future-out-of-tolerance timestamps blocked. Record receive time separately for transport diagnostics. | A separately named receive-age/transport-liveness metric may be introduced, but it must not be relabeled as market freshness. | PENDING |
| 300-second gate vs 600-second cadence | A 600-second capture interval cannot guarantee continuous satisfaction of a 300-second max-age gate. Latest observed age is far above the gate. | Preserve the 300-second gate. Do not call an observation fresh merely because a capture completed successfully. Keep the freshness audit failing until fresh evidence meets the approved rule. | Owner may approve a faster cadence or a formally revised freshness policy; either choice requires an explicit recorded decision and impact assessment before changing settings. | PENDING |
| Market hours, holidays, and out-of-session data | Session state and holiday-calendar behavior have not been demonstrated by the grouped audit. | Distinguish market-session state from data-quality state. A closed market must not silently turn stale or unverified data into fresh data for executable decisions. | Permit a labeled last-known snapshot for non-executable display only under an explicitly approved rule. | PENDING |
| Clock / timestamp normalization | Timestamp timezone, clock skew tolerance, and future-time behavior require a defined contract. | Normalize comparable timestamps to a documented timezone; fail closed for missing, malformed, incomparable, or beyond-approved-skew future times. Do not invent a numeric skew tolerance here. | Approve a numeric tolerance after documenting clock source and measurement evidence. | PENDING |
| Database identity and path | Runtime evidence must be bound to the intended database file, not only a familiar path string. | Require a resolved absolute path and evidence tying the report to the same database instance/file; stop on path/identity mismatch. No DB file may be replaced or reset as part of this work. | Any alternate DB location requires explicit path and evidence policy approval. | PENDING |
| Cursor/checkpoint and restart | Durable start cursor, transaction boundary, and duplicate replay semantics require verification. | Advance a durable cursor/checkpoint only after validated events are committed successfully; preserve the last good checkpoint on failure; document idempotent replay behavior before enabling polling. | Any weaker or lossy restart contract requires explicit approval. | PENDING |
| Request and OAuth budgets | The authorized one-time bounded capture is already consumed; numeric ongoing budgets and stop rules are not approved. | No further provider/OAuth calls until a separate approval specifies endpoint allowlist, maximum endpoint/token counts, time window, output path, deadline, and stop rules. | A future bounded runtime observation can be approved with exact limits and a disposable, unique output location. | PENDING |
| Error stop rules | HTTP 429/auth failures, storage lock, invalid payload, missing source time, deadline, and unexpected endpoint/result shape require deterministic handling. | Stop the current bounded run on unapproved/unexpected conditions; do not silently widen scope or retry provider calls without an approved retry budget. Preserve evidence and report the exact stop cause. | Retry/backoff behavior may be approved only with numeric ceilings and tests. | PENDING |
| Recovery declaration | Current recovery state is `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED`. Offline checks do not prove live readiness. | Preserve the current recovery state. Do not infer operational recovery from normalization, SQLite quick-check, or API health alone. | Recovery may be considered only after a separately approved verification satisfies all source-time, freshness, session, persistence, and stop-rule gates. | PENDING |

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

**Status: all rows PENDING. This table is a blank decision record, not an approval.** Do not change official settings or infer operator consent from this proposal.

| ID | Decision to record | Recommended default for review | Decision | Rationale / evidence | Owner / approval time |
|---|---|---|---|---|---|
| P1 | Provider `source_time` missing/invalid | Keep `UNVERIFIED/BLOCKED`; never synthesize from receive/capture/request time | PENDING | Six of six captured rows missing/unverified source time | PENDING |
| P2 | Freshness age basis | Use validated provider source time for market freshness; track receive age separately | PENDING | Latest audit is transport-age evidence only; not source-time proof | PENDING |
| P3 | 300-second freshness gate | Preserve existing 300-second gate | PENDING | Gate has not passed in latest grouped audit | PENDING |
| P4 | Capture cadence vs freshness | Keep current value unchanged until request/token/cycle budgets are evidenced; do not claim 600-second cadence guarantees 300-second freshness | PENDING | Current 600-second cadence is incompatible with a guaranteed max age of 300 seconds | PENDING |
| P5 | Market session / holiday / last-known display | Separate session state from data-quality state; do not allow stale data to pass executable gate | PENDING | Official calendar, operating window and stale-window acceptance unresolved | PENDING |
| P6 | Timestamp timezone / clock / future-time tolerance | Fail closed until mapping, timezone and tolerance are supported by evidence | PENDING | No approved numeric skew tolerance | PENDING |
| P7 | Database identity and path | Require resolved path and evidence of exact DB identity; do not replace/reset DB | PENDING | Production-readiness evidence must bind to the intended source DB | PENDING |
| P8 | Cursor/checkpoint/restart/replay | Require durable monotonic checkpoint; document at-least-once replay and transaction semantics | PENDING | Candidate implementation is synthetic/offline; restart edge cases require validation | PENDING |
| P9 | Request/OAuth budget and stop rules | No Production/OAuth calls until exact endpoint, total request/token, time/deadline, retry and stop rules are explicitly approved | PENDING | Prior one-time bounded capture already consumed; ongoing budgets unapproved | PENDING |
| P10 | Recovery declaration | Keep `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED` until separately approved evidence passes all gates | PENDING | No fresh source-time and freshness pass; offline tests do not prove live recovery | PENDING |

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


## 8. Review worksheet — operator decision not yet supplied

This worksheet is intentionally blank. It records the review choices to be made by the policy owner; the recommendations above must not be interpreted as accepted decisions.

| ID | Topic | Recommendation to review | Decision (ACCEPT / REJECT / DEFER) | Rationale / evidence | Owner | Approval timestamp |
|---|---|---|---|---|---|---|
| P1 | Missing/unverified provider `source_time` | Keep `UNVERIFIED/BLOCKED`; no inferred timestamp substitution | **PENDING** | Not supplied | Not supplied | Not supplied |
| P2 | Market freshness clock | Use validated source time for market freshness; keep receive age separate | **PENDING** | Not supplied | Not supplied | Not supplied |
| P3 | 300s freshness vs 600s cadence | Keep 300s gate; do not call 600s cadence fresh; calculate viable cadence from documented request/token budgets before approval | **PENDING** | Not supplied | Not supplied | Not supplied |
| P4 | Session/holiday / last-known data | Keep session state separate from data quality; no silent pass for executable use | **PENDING** | Not supplied | Not supplied | Not supplied |
| P5 | Timezone / clock skew / future timestamps | Define from evidence; fail closed until validated; no invented tolerance | **PENDING** | Not supplied | Not supplied | Not supplied |
| P6 | DB identity / source path | Require exact source DB identity and a separate checkpoint DB | **PENDING** | Not supplied | Not supplied | Not supplied |
| P7 | Durable cursor / replay | Validate at-least-once semantics and crash boundaries; do not claim exactly-once | **PENDING** | Not supplied | Not supplied | Not supplied |
| P8 | Request / OAuth budgets | No new Production/OAuth calls; require explicit bounded authorization and numeric ceilings | **PENDING** | Not supplied | Not supplied | Not supplied |
| P9 | Error handling / stop rules | Fail closed for 429, auth, lock, malformed data, deadline and unexpected routes; no unapproved retries | **PENDING** | Not supplied | Not supplied | Not supplied |
| P10 | Recovery declaration | Keep `NOT_DECLARED_OPERATOR_REVIEW_REQUIRED` until all approved gates pass | **PENDING** | Not supplied | Not supplied | Not supplied |

### Decision rule
No row becomes approved merely because it has a recommendation, test, historical result, PR, or this document. A decision is valid only when the policy owner records an explicit choice, rationale/evidence, responsible owner, and timestamp. Until then: no implementation, no runtime re-validation, no config changes, no Production/OAuth calls, and no recovery declaration.
