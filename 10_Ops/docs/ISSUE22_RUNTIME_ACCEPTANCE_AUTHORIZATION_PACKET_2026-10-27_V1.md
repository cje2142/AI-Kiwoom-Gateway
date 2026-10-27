# Issue #22 — Runtime Acceptance & Authorization Decision Packet (2026-10-27)
Status: DESIGN ONLY — not authorization to start Consumer or issue HTTP requests.
Issue: #22 (OPEN)
Tracking branch: docs/issue22-stepwise-plan-20261026

## 1. Current evidence and decision
- Latest operator read-only preflight: COMPLETE_READ_ONLY, EXIT_CODE=0.
- Current Consumer endpoint configured in local source: 127.0.0.1:18766; no TCP listener was observed, with zero TCP rows. Decision: SKIP_HTTP_PROBE_NO_LISTENER.
- Do not start/restart Consumer, alter ports/processes/firewall, enable the official capture config, access Production DB contents, or call the provider to make a probe possible.
- The local checkout is branch tooling/safe-offline-local-validation-20261014 at HEAD 090c5c8ac04bc4c7ddb7325d1df31e26abc5338f, with one tracked-change entry and 3,162 untracked entries. Preserve it; do not fetch/reset/checkout/clean.
- Local old app lacks the diagnostics route and runner lacks the market-capture poller; the candidate source pin cc4d749c024caf7a659a876cbb8f28470c81b33b adds those capabilities but its checked-in config leaves capture disabled and DB path empty.

## 2. Historical 404 hypotheses — preserve uncertainty
1. Diagnostics-route 404: strongly consistent with the older local/source route table that lacks /v1/diagnostics/market-ingest. Exact historical process-imported source hash was not captured, so this remains strongly supported, not absolute proof.
2. KOSPI/KOSDAQ snapshot 404: consistent with route semantics returning 404 when the in-memory snapshot is absent, combined with the older runner lacking market-capture ingestion. Exact runtime snapshot state for each historical response is not preserved.
3. Current no-listener state: explains why no current HTTP observation can be made; it does not explain historical HTTP 404s.
4. Historical events_rejected=198: unresolved without retained per-event evidence. Do not attribute it to a specific branch based on aggregate counts.

## 3. Runtime source/config must-pass fields before any future runtime operation
These are review fields, not permission to execute them:
- Candidate source ref: must be pinned to an exact commit; verify app/runner/config at that commit and define an independent way to prove the actual runtime loaded the exact ref.
- Operating mode: READ_ONLY; execution_enabled=false; orders_authorized=false. Do not include credential values or secrets in reports.
- Consumer bind: loopback 127.0.0.1, port 18766; the existing listener must be observed rather than launched as part of a probe.
- Capture input: exact approved Raw SQLite DB path; read-only mode; existence, schema/metadata, approved source pin and last-write/source-time metadata recorded without copying or writing the DB.
- Starting cursor: explicit non-negative store_sequence selected by separate review to prevent implicit historical backfill. Cursor/poller startup cannot be tested until approved.
- Max input age: positive, explicit and compatible with the unchanged 300-second freshness gate.
- Capture config: currently disabled by default. Any future change to enable it is a separate controlled change requiring explicit authorization and review; this packet does not enable it.
- No real data path or starting cursor is currently approved by this packet. Leave unset and runtime BLOCKED until evidence is provided.

## 4. Cadence/freshness gate — no override
- Current maximum freshness: 300 seconds (unchanged, non-waivable under current policy).
- Existing 600-second cadence is incompatible because cadence exceeds maximum freshness. The current gate must remain BLOCKED; a boolean review flag cannot override the numerical conflict.
- A shorter cadence would change request/session/token budget and operational risk. Do not select or implement one without separate reviewed design evidence.
- Required evidence: source timestamp and received_at semantics, the official session/holiday calendar, maximum session duration, cadence and freshness budget, and behavior during market closures/outages.

## 5. Request/token/error/monitoring decision fields
Before any data-collection or runtime operation is approved, the operator/reviewer must decide and record:
- OAuth token issue/refresh budget and the documented rate-limit basis;
- maximum per-session and per-hour requests, retry policy, and stop-on-429/auth failure;
- handling for storage lock, schema mismatch, malformed payload, missing timestamp, duplicate sequence and stale source data;
- stale-data behavior: fail closed, no generation of an apparently fresh snapshot from stale records;
- official trading session/holiday calendar and allowed operating window;
- monitoring owner, log retention location, alerts and handoff/runbook;
- rollback/stop criteria without automated service lifecycle behavior.
No values are approved or inferred by this document.

## 6. Potential read-only observation after separate explicit approval
Only if a fresh preflight observes an existing listener, the operator separately authorizes this observation, and the exact running build/config are acceptable, a one-time probe may be considered under the existing PR #55 packet:
- GET /health
- GET /v1/capabilities
- GET /v1/diagnostics/market-ingest
- GET /v1/markets/KOSPI/snapshot
- GET /v1/markets/KOSDAQ/snapshot
Loopback origin only; exactly one GET per route; 5 seconds per request; 30 seconds total; no redirect, retry, auth/credentials, cookies, provider/OAuth, writes, or process/port/PID/service actions. Allowlisted fields only. HTTP 404 is an observation, not root-cause proof. If no listener is present, skip. Do not start/restart Consumer to enable this probe.
This document is not that explicit authorization. It does not approve the probe or a service startup.

## 7. Evidence needed for integrated recovery
- Exact runtime source identity matches the approved commit.
- Diagnostics endpoint returns valid data from that runtime.
- For KOSPI and KOSDAQ, snapshot presence, completeness and component status are captured.
- Applicable source timestamps and received_at are at or below 300-second freshness; no missing source_time quality remains where required.
- Required raw capture manifest and persisted evidence are present and internally consistent.
- Runtime rejection counters are interpreted for the present run; historical events_rejected=198 stays unexplained absent the original per-event evidence.
- No change to official P1–P10 policy, freshness limit, execution/order safeguards or capture approval boundary.
Until all gates pass, keep Issue #22 OPEN, recovery NOT_PROVEN and decision eligibility BLOCKED.

## 8. Next local batch — not currently executable
Do not run another local command at this stage. After this packet has been reviewed and the required authorizations/input evidence are supplied, gather local tasks into one grouped operator batch in an isolated clone pinned to exact refs. It may include ref/scope checks, targeted offline tests only where refs changed, git diff --check, approved read-only input metadata checks, and a post-run canonical HEAD/status check. Preserve all logs and do not alter the canonical working tree.

## 9. Approval record to fill before runtime work
- Exact source commit: NOT_APPROVED
- Runtime config revision/hash: NOT_APPROVED
- Raw DB path and integrity metadata: NOT_APPROVED
- start_after_sequence: NOT_APPROVED
- max_age_sec and freshness/cadence reconciliation: BLOCKED
- Session calendar/request/OAuth/error policy: NOT_APPROVED
- Service startup authorization: NOT_GRANTED
- Five-GET observation authorization: NOT_GRANTED
- Runtime observation allowed now: NO — no listener observed
- Overall recovery: NOT_PROVEN