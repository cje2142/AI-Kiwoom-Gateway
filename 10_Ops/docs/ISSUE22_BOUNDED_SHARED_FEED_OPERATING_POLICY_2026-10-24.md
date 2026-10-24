# Issue #22 — Bounded Shared Market Feed Operating Policy (2026-10-24)

**Status: DESIGN CANDIDATE ONLY — NOT APPROVED FOR PRODUCTION**

This document records the operator's policy choices for design and isolated synthetic validation. It does not authorize provider requests, recurring polling, credential use, production database access, official configuration changes, or Consumer/Adapter lifecycle actions.

## 1. Operator-selected policy

| Policy area | Selected candidate | Status / interpretation |
|---|---|---|
| Market-data cadence | One capture pass every 10 minutes | Candidate; synthetic/isolated testing only |
| Requests per capture pass | Six market-data endpoint requests | Three approved endpoint types for each of KOSPI and KOSDAQ |
| Market-data request budget | At most 36 attempted market-data requests in any rolling 60-minute window | 6 passes × 6 requests; failed attempts count |
| Maximum run duration | 60 minutes | Hard stop at 60 minutes |
| Maximum passes per run | Six | Eligible capture starts at run start, then +10, +20, +30, +40, and +50 minutes; never schedule a seventh pass at +60 minutes |
| Operating window | Domestic regular equity-market session only | Exact session calendar, holidays, and clock boundaries must be resolved before any scheduler exists |
| OAuth issuance/refresh | Tracked separately from market-data calls | **Numeric OAuth request/token budget is UNSET — production-blocking** |
| Incomplete cycles | Stop after two consecutive incomplete cycles | Incomplete data must never be promoted to a complete snapshot |
| Immediate stop conditions | HTTP 429, authentication failure, or persistent-store / SQLite write-lock failure | Stop without automatic retry; preserve a sanitized failure reason where safely possible |
| Whole-pass retries | Prohibited | Never automatically replay a six-request batch |
| Freshness limit | Maximum received_at age: 300 seconds | Strict fail-closed threshold |
| Monitoring | Operator directly observes the bounded run and its sanitized summary | No unattended scheduler or background runner in this phase |
| Initial validation | Synthetic/isolated only | No Production provider request or live service action |
| Maintenance authorization | Not granted | Any future live maintenance requires a separate explicit approval |

These selections are operating-policy candidates, not an authorization to run them against Production.

## 2. Request-budget arithmetic and boundary rules

A capture pass contains exactly these six market-data request combinations:

- KOSPI: ka90005, ka20001, ka10051
- KOSDAQ: ka90005, ka20001, ka10051

At a 10-minute cadence, the planned rate is six passes per hour:

- 60 minutes / 10 minutes = 6 passes per hour
- 6 passes × 6 requests = 36 market-data request attempts per hour
- A 60-minute run has a hard maximum of six passes / 36 market-data request attempts.

Count every attempted endpoint request, including failed or timed-out attempts. Do not reset the budget after a process restart. Before a request is sent, the implementation must reserve/record budget usage durably and fail closed when it cannot verify remaining allowance. A single-run pass counter alone is insufficient to enforce a rolling-hour limit across restarts or overlapping instances. Only one producer instance may own a feed at a time.

The six-pass/36-request cap covers market-data endpoints only. OAuth token issuance and refresh are a separate request class, as selected by the operator, but no numeric token/request ceiling has been provided. Therefore, the total provider request rate is **not yet fully bounded** and Production remains prohibited until an explicit OAuth budget is approved. Token requests must be counted and logged separately without storing tokens, secrets, authorization headers, or sensitive payloads.

Use sequential, bounded dispatch unless a later-reviewed design demonstrates that concurrency is necessary. A 429 response, authentication failure, or storage/sequence-lock failure stops the run immediately. Do not retry the failed request or the whole pass automatically.

## 3. Freshness/cadence compatibility finding

The selected 10-minute capture cadence and strict 300-second freshness threshold do **not** guarantee that a fresh snapshot will be available continuously.

Nominally, a successful capture will cross the 300-second age threshold about halfway to the next 10-minute pass. Depending on capture duration, endpoint timing, and failures, the stale/unavailable interval may be longer. This is a known availability trade-off, not a reason to relax the freshness gate.

Required behavior:

1. The Consumer must enforce the 300-second received_at age limit.
2. A stale, missing, partial, or integrity-invalid data set must be exposed as unavailable/rejected rather than presented as a complete current snapshot.
3. Never fall back silently to an older row, fabricate a missing endpoint, or mark a partial cycle COMPLETE.
4. A Consumer GET during the stale window is expected to fail the freshness gate; this is not, by itself, evidence that the source has fresh data.
5. If the future requirement changes to continuous <=300-second freshness, cadence/budget must be redesigned and re-approved. A nominal 5-minute cadence would require at least 72 market-data attempts/hour before allowing for endpoint timing, failures, or OAuth calls; it is not authorized by this policy.

## 4. Producer/storage lifecycle contract to design

The implementation proposal must specify and then test:

- One bounded run owner, one active producer instance, and one serialized StorageWriter.
- One persistent, dedicated feed database reused across passes; do not create one database per pass.
- Initialize schema only for a genuinely new database. For an existing database, validate schema compatibility without dropping, rewriting, or silently migrating data.
- A single StoreSequenceAllocator bound to the same store and continued from persisted allocator state; never assume sequence numbering restarts at one.
- Durable session identity and terminal state: CLOSED on clean stop and CRASHED after abnormal termination where it can safely be recorded.
- A durable request-budget ledger shared across restarts; inability to reserve a slot or establish the ledger state must prevent the provider request.
- WAL/transaction visibility tests: the read-only poller must not see uncommitted rows or advance its cursor before commit; committed rows become visible afterwards.
- Explicit cursor/checkpoint semantics for restart. The current synthetic test only checks a caller-supplied cursor; it does not establish durable checkpoint persistence.
- One read-only Consumer poller (mode=ro, query_only=ON) with no source-DB writes and no arbitrary replay of old sessions.
- Per-endpoint outcome records, return-code checks, source timestamps, receipt timestamps, monotonic sequence handling, payload size/hash verification, and freshness enforcement.
- Clean cancellation and bounded shutdown. Do not depend on force-killing a process or manipulating ports/PIDs.
- No credentials or token material in the database, manifest, console output, or logs.

Approved read-only data scope is limited to the six market-data request combinations above. Account, balance, position, order, or execution endpoints are outside scope. Trading execution remains disabled and order authorization remains false.

## 5. Failure policy

| Condition | Required behavior |
|---|---|
| One endpoint returns a non-success result, bad return code, invalid payload, or stale/invalid timestamp | Record a sanitized reason; mark that pass incomplete; do not publish a complete snapshot; do not retry that endpoint automatically |
| Two consecutive incomplete passes | Stop the run and record the terminal reason |
| HTTP 429 / provider rate limit | Stop immediately; no automatic retry or next pass |
| Authentication failure | Stop immediately; do not loop on token acquisition/refresh |
| SQLite busy/locked, sequence allocation failure, or persistence failure | Stop immediately; do not claim the collected data was persisted |
| Budget ledger unavailable, malformed, or inconsistent | Fail closed before issuing another provider request |
| Cancellation or 60-minute deadline | Stop scheduling new work, close/finalize the session if storage is healthy, and report finalization outcome |
| Freshness age exceeds 300 seconds | Consumer rejects/unavailable; never mark stale data as complete/current |
| Process crash | Reconcile session and cursor explicitly on next isolated startup; do not presume durable checkpointing works until implemented and tested |

Logs must contain stable reason codes and bounded metadata only. They must not contain provider payloads, secrets, OAuth tokens, authorization headers, or account information.

## 6. Quality and Consumer acceptance gates

A future implementation can be considered for separate approval only after all applicable isolated checks pass:

- All six market/endpoint combinations are represented and validated.
- Required components and snapshot-level structural checks pass; no blocking quality/action state is hidden.
- return_code != 0, missing lineage, malformed context, stale rows, bad payload sizes, and SHA-256 mismatches fail closed with explicit reason codes.
- A partial pass never promotes a complete snapshot.
- The poller reads only committed rows; sequence ordering is monotonic and does not collide after database reopen.
- The poller cannot write to the source DB; source-row counts and allocator state are unchanged by reads.
- Restart/cursor behavior, session finalization, cancellation, duplicate finalization, WAL locking, missing DB, incompatible schema, and persistence failures have explicit synthetic cases.
- The rolling-hour request ledger is tested across producer restarts and proves that a seventh pass/request beyond the limit is refused.
- The configured freshness gate rejects rows older than 300 seconds.
- The prior shadow-run count of 198 rejected events is not presumed harmless or retrospectively explained by aggregate/process-local counters. Deeper rejection causes must be supported by evidence before any operational acceptance.
- A grouped Windows PowerShell validation bundle passes in a fresh isolated clone/worktree with exact base/head pins, expected file-scope checks, frozen config checks, and no GitHub Actions.

## 7. Runbook and approval checklist (all gates currently closed)

Before any future Production consideration, a separate review must fill in and approve every item below:

- [ ] Numeric OAuth issuance/refresh request budget and behavior when exhausted.
- [ ] Authoritative market-session calendar, holiday behavior, and exact allowed clock window.
- [ ] Implementation of a durable rolling-hour request ledger and single-producer ownership.
- [ ] Persistent DB path, access control, backup/recovery, session reconciliation, and storage-owner definition.
- [ ] Explicit stale-data behavior accepted by the Consumer/API caller.
- [ ] Sanitized diagnostics sufficient to understand rejection reasons, including the historical 198 rejected event candidates.
- [ ] One-pass isolated synthetic test bundle prepared and then run by the operator; record exact refs and output.
- [ ] Separate, explicit authorization for any Production provider request.
- [ ] Separate, explicit maintenance authorization before official configuration changes or any Consumer/Adapter start, stop, or restart.
- [ ] Pre/post evidence, stop procedure, rollback plan, and direct operator monitoring plan.

**No item in this checklist is approved merely by creating this document.** The current phase is GitHub-only design and synthetic planning; no Production operation is authorized.

## 8. Current repository/phase constraints

- GitHub Actions: prohibited for this work.
- main: do not modify, reset, clean, or merge into it.
- Existing PR #29, #30, #31, #41, #42, and #43: keep Draft/open/unmerged unless separately approved.
- Official configuration remains frozen: consumer.market_capture.enabled=false, database path empty, execution_enabled=false, orders_authorized=false.
- Canonical local checkout D:\\chatgpr\\AI-Kiwoom-Gateway remains read-only; local work must be grouped into a single PowerShell validation bundle for a later, separately approved isolated run.
- No Production request, secret access, real capture DB or consumed-marker access, port/PID action, or Consumer/Adapter lifecycle change.
- Keep Issue #22 open until the real Consumer GET path returns fresh, integrity-valid KOSPI and KOSDAQ snapshots with source/age/sequence and route evidence.

## 9. Source records

- Issue #22: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22
- Shared feed contract proposal (PR #29): https://github.com/cje2142/AI-Kiwoom-Gateway/pull/29
- Rejection diagnostics (PR #31): https://github.com/cje2142/AI-Kiwoom-Gateway/pull/31
- WAL/stop tests (PR #41): https://github.com/cje2142/AI-Kiwoom-Gateway/pull/41
- Cursor/schema tests (PR #42): https://github.com/cje2142/AI-Kiwoom-Gateway/pull/42
- Writer-lock/session-finalization tests (PR #43): https://github.com/cje2142/AI-Kiwoom-Gateway/pull/43
- Latest v11 isolated acceptance evidence: Issue #22 comment https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6378655337
