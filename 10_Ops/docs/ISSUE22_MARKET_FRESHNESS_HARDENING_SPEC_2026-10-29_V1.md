# Issue #22 — Market Freshness Hardening Specification V1

Date: 2026-10-29 KST  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local checkout to preserve: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22: OPEN  
Status: **STATIC DESIGN SPECIFICATION ONLY — NO SOURCE CHANGE OR EXECUTION AUTHORIZATION**

## 1. Purpose

Define the smallest future engineering scope suggested by the GitHub-only review of the tracked Consumer market-ingestion path. The current project maximum freshness ceiling is 300 seconds and must not be changed. This document does not authorize implementation, local tests, runtime/process inspection, HTTP/API/OAuth, database access, service lifecycle actions, or capture activation.

## 2. Evidence baseline

The following tracking-branch blobs were read for this review:

| Component | Blob SHA | Static evidence |
|---|---|---|
| Runner `09_Validation/tools/run_consumer_api.py` | `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd` | CLI validates max age as positive, but does not cap it at 300 seconds. |
| Market bridge `consumer/market_rest_bridge.py` | `4114662d8a9710a722aff8b6dbc66c7225c17495` | Poller validates finite positive max age, uses a receipt-time-only freshness gate, reads the Raw store in SQLite read-only mode, and requires an explicit starting sequence. |
| Consumer runtime `consumer/runtime.py` | `fcd6b4dd2fbf9c11fd30b98f6bc1efdb8ef6cd2a` | Rejects BLOCK events; accepted market events are cached by component and market. |
| Market snapshot builder `snapshot/market.py` | `b0d32ff64dca7aa66aca9fe8c12aa4baadf5bcc8` | Produces PARTIAL snapshots from one or two components; COMPLETE means all three components are present. Snapshot time is the latest component event clock, preferring source_time over received_at. |
| Consumer API `consumer/app.py` | `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1` | Snapshot endpoint returns 404 if no cached snapshot exists; endpoint does not check snapshot age. |
| Readiness `consumer/readiness.py` | `b8c5ae1a3b712a12662222c09bab36013456d247` | Readiness checks snapshot presence, event gates, component status and continuity, but not elapsed snapshot age. |
| Market REST quality `quality/market_rest.py` | `18051d29586a68bbe7380b829b8226d0340c5d47` | For ka20001/ka10051, source_time is explicitly missing and quality basis is RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP; SPEC_VERIFIED yields PARTIAL/DEGRADED. |
| Program-flow quality `quality/ka90005.py` | `7ee97b25689da74e95626f7b8960ea459ee3390d` | PENDING_DIRECT_RUNTIME cannot become VERIFIED; production freshness requires separate freshness/progression evidence. |
| Existing bridge tests | `8d3c439f9de1127955f414d45e1692b759182d60` | Tests explicitly allow missing source_time, accept PARTIAL snapshots, and do not test >300-second rejection or cached-snapshot expiry. |
| Existing snapshot tests | `0507757b4ca6837a749c17d5939b1b33100a6c0e` | Tests cover partial snapshots and timezone-aware timestamp comparison, not age-based expiry. |

These references identify tracked code only. They do not prove that the live Consumer loaded these exact blobs, that the optional poller is configured, or that the current 404 was caused by this design.

## 3. Findings

### F1 — Missing hard cap at 300 seconds

The CLI and poller reject non-positive/invalid max-age values but accept any finite positive value. The reviewed code does not itself enforce `max_age_seconds <= 300`. A larger value such as 600 seconds is therefore not rejected by these code paths, despite the project invariant.

**Required behavior:** reject any configured maximum above 300 seconds at both the CLI boundary and poller constructor. Keep the duplicate checks as defense in depth.

### F2 — Receipt age is not equivalent to source-data age

The default market-ingestion freshness gate checks only `received_at`. For ka20001 and ka10051, source_time may be absent by contract. Receipt-time freshness alone cannot establish how old the underlying market observation was before capture.

**Required behavior:** expose source timestamp availability/quality per endpoint. Do not label receipt-age checks as proof of source-data age. For endpoints without a trustworthy source timestamp, require a separately reviewed fallback policy and keep quality explicitly degraded unless that policy supplies adequate evidence.

### F3 — Cached snapshot has no 300-second expiry at read time

The runtime stores snapshots in memory; `market_snapshot()`, the API route, and readiness evaluation do not independently check elapsed age. If input stops after a snapshot is built, the cached snapshot may remain retrievable after 300 seconds.

**Required behavior:** compute/validate age at serving and readiness boundaries using an explicit, timezone-aware timestamp policy. A snapshot older than 300 seconds, future-dated beyond an explicitly allowed clock-skew policy, or lacking an adequate freshness basis must fail closed for decision use and be reported as stale. Do not silently refresh timestamps merely because the API is queried.

### F4 — Partial snapshot behavior is intentional but must remain explicit

The builder creates a PARTIAL snapshot when at least one component is available. COMPLETE requires all three components. Do not change this contract accidentally while fixing freshness. Readiness/diagnostics must continue to expose missing/degraded components and must never present PARTIAL as COMPLETE.

### F5 — A 404 remains an absence symptom, not a root-cause diagnosis

The API returns 404 when no in-memory snapshot exists. The source design is consistent with a missing/unconfigured/non-running market-capture ingestion path, or with all candidate events being rejected/blocked, but static code does not identify which condition occurred in the observed live process.

## 4. Proposed minimum engineering scope — not yet authorized

1. Add one named immutable maximum constant/policy of 300 seconds and enforce it in both runner argument validation and poller constructor.
2. Define a single shared age-evaluation helper with timezone-aware parsing, explicit future-clock handling, and testable injected clock where appropriate.
3. Enforce snapshot freshness when serving snapshot/bundle/readiness data. Expired cached state must not remain decision-eligible; expose explicit stale reasons in diagnostics/readiness.
4. Preserve per-component timestamps and timestamp-quality metadata. Use source_time only when its semantics are verified; otherwise label the basis as receipt-only and retain degraded status.
5. Keep partial/complete semantics unchanged and ensure a fresh partial snapshot remains clearly PARTIAL/DEGRADED.
6. Avoid unrelated refactors, API shape changes, event contract changes, data backfills, new capture paths, or automatic production requests in this scope.

## 5. Required offline test matrix

| ID | Test | Expected result |
|---|---|---|
| T1 | CLI max-age values 300, 301, 600 | 300 accepted subject to other args; 301 and 600 rejected. |
| T2 | Direct poller constructor max age 300, 301, 600 | 300 accepted; 301 and 600 rejected. |
| T3 | Event age at 299.999s / 300s / >300s | Boundary follows one documented inclusive/exclusive rule; >300 fails closed. |
| T4 | Missing, invalid, naive, and timezone-aware source_time | Deterministic documented quality/fallback outcome; no false VERIFIED status. |
| T5 | Future-dated source_time/received_at | Fail closed or explicit documented clock-skew handling; never silently treated as fresh. |
| T6 | Cached snapshot becomes >300s old without new events | Snapshot/readiness becomes stale or unavailable; no stale decision-eligible output. |
| T7 | One/two/three component events | PARTIAL for one/two; COMPLETE only for all three, with per-component quality preserved. |
| T8 | Readiness after expiry | HOLD or equivalent fail-closed state with an explicit stale reason. |
| T9 | Snapshot and bundle endpoints after expiry | No stale snapshot is returned as current/decision-eligible; response contract is explicitly tested. |
| T10 | Timezone offset comparison | Compare instants, not lexicographic ISO strings. |
| T11 | Existing read-only and execution flags | `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, capture disabled remain unchanged. |
| T12 | No provider/network/database writes in tests | Use synthetic fixtures/fakes; no live endpoint, DB content, or production service. |

## 6. Timing policy dependency

The historic 600-second cadence conflicts with the 300-second maximum. A 240-second cadence has been proposed historically but is not approved. This specification does not select either. Before rollout, quantify source production interval, capture lag, poll interval, normalization/ingestion latency, clock skew, and any provider/request budget against the 300-second ceiling. The end-to-end budget must leave margin below the ceiling and must be supported by evidence.

## 7. Acceptance gates

- [ ] Explicit approval for source-code/design changes on a named branch.
- [ ] Exact candidate base/head SHA and frozen-contract impact reviewed.
- [ ] Targeted offline tests pass at the exact candidate revision.
- [ ] No live provider requests, DB content operations, service lifecycle actions, or capture activation in offline validation.
- [ ] Independent review of source-time policy, age boundaries, and fail-closed semantics.
- [ ] Separate runtime/source identity and configuration evidence before any live claims.
- [ ] Separate explicit authorization for any future local grouped validation or HTTP observation.
- [ ] No PR merge, retarget, `main` mutation, or Issue closure unless separately approved.

## 8. Current gate status

- Static design specification: **COMPLETE**.
- Source implementation: **NOT STARTED**.
- Source/runtime identity: **BLOCKED / UNKNOWN**.
- I-11: **B — DEFER SOURCE ACCESS**.
- Live KOSPI/KOSDAQ event acceptance, snapshot freshness, and 404 root cause/recovery: **NOT PROVEN**.
- Local grouped validation and HTTP observation: **NOT AUTHORIZED**.
- Issue #22 remains **OPEN**.

No source/config files were changed, no PR was created or modified, no tests were run, and no local/runtime/HTTP/API/OAuth/database/service operations occurred.


## Candidate-pinned revalidation addendum (2026-10-29 KST)

This addendum supersedes any implication that the exact PR #56 candidate has no 300-second guard at both boundaries. The original table above records blobs from the tracking documentation branch, which differ from the source blobs at the PR #56 code candidate. Revalidation was performed against exact candidate HEAD `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192`; no files were edited and no tests were run.

| Candidate component | Candidate blob SHA | Verified finding |
|---|---|---|
| Runner `09_Validation/tools/run_consumer_api.py` | `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd` | At lines 63–66, CLI validation checks only whether max age is absent or <=0. No finite-number check and no <=300 upper-bound check. Since argparse accepts floating-point strings such as NaN/Infinity, validate finite, positive, and <=300 at the CLI boundary. |
| Poller `consumer/market_rest_bridge.py` | `5510201e83815672999e4f905dcc7bc91c3840ee` | Constructor already rejects non-finite/non-positive values and values above `MAX_MARKET_CAPTURE_AGE_SECONDS` (lines 308–311). Preserve this defense-in-depth check; do not duplicate or regress it. |
| Runtime `consumer/runtime.py` | `3a465708e51d8586d307a6a15bedbc652188a9db` | `market_snapshot()` returns cached data if present and does not apply age expiry. |
| API `consumer/app.py` | `445e3a8497667eb5e1ef4d1f90170f500f452930` | `/v1/markets/{market}/snapshot` returns 404 when `consumer.market_snapshot(market)` is None. This makes 404 an absence symptom. |
| Readiness `consumer/readiness.py` | `b8c5ae1a3b712a12662222c09bab36013456d247` | Readiness examines missing/blocked/degraded components but does not independently expire a stale snapshot by elapsed age. |
| Market builder `snapshot/market.py` | `b0d32ff64dca7aa66aca9fe8c12aa4baadf5bcc8` | Snapshot time is the latest component clock; completeness remains PARTIAL for one/two components and COMPLETE only for all three. |
| Bridge tests `test_market_rest_bridge.py` | `66c1cdcc847cf4deca670e45b6e399bf50051de4` | The current file has no explicit regression case for 300/301/600-second max-age boundary values. Existing diagnostic and missing-source-time tests do not cover this contract. |

### Corrected finding F1
For the exact PR #56 candidate, the 300-second hard cap is present in the poller constructor but missing at the CLI boundary. Keep the poller check and add CLI validation using the shared policy constant; add focused tests proving 300 is accepted and 301/600/NaN/Infinity are rejected at argument parsing as well as at constructor level.

### Additional static root-cause candidate for the 404
At the candidate runner, the market poller is created and started only when `--market-capture-db` is provided (lines 92–106 and 108–114 of the pinned runner). The futures and stock bridges start unconditionally; they are not market snapshot sources. The API returns 404 when the runtime has no market snapshot (app.py lines 83–89). Issue #22's recorded configuration baseline says the official market-capture configuration was disabled and no DB path was configured. Together these records support a strong **static root-cause candidate**: the market ingestion poller was not configured/started, so no market events were available to build KOSPI/KOSDAQ snapshots.

This is not proof of the exact live process state at the historical 404 time; loaded runtime identity and actual effective config remain unproven. Do not claim confirmed live root cause without time-aligned evidence.

### Revised implementation priority
1. The likely 404 fix is to restore/configure an approved market-event source for the actual Consumer run. The real existing Raw DB path, cursor, and safe runtime configuration are not currently recorded; do not invent a path or enable capture.
2. Independently fix CLI max-age validation and add the missing boundary tests.
3. Enforce stale-snapshot expiry at API and readiness boundaries using an explicitly reviewed timestamp policy; preserve the 300-second ceiling and PARTIAL/COMPLETE semantics.
