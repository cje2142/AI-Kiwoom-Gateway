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

## 5. Current next step

Review the table and make explicit policy choices. In particular, resolve whether missing source time remains fail-closed and whether the 300-second freshness gate is retained with an appropriately shorter capture cadence, or whether a formally different freshness contract is intended. No values change as a result of this draft.
