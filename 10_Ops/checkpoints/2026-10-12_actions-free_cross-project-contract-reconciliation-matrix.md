# Actions-Free Cross-Project Contract Reconciliation and Acceptance Matrix
Date: 2026-10-12
Status: REVIEW-ONLY; NO CONTRACT CHOICE OR IMPLEMENTATION APPROVED.

## Verified source revisions reviewed
- AI-Kiwoom-Gateway PR #7 head: `19c6530177f1e51c1b392134c5a250a8115d7d14`
- Gateway proposal blob: `40f4fd8cd8d0fbfb147786b771516f41f7d91276`
- Gateway existing decision draft blob reviewed: `c0391896dd3ddd89d583ee850f21535038e1f3df`
- AI-Futures-Trading-Master PR #23 head: `0232817c7be1857af885b82097de938ee6b7ed5f`
- Futures generation/as-of test-plan blob: `3392fe90ee3f48f98af790b1b094090b1febc84c`
- Futures cross-gate test blob: `36bdee774eda716ecb53805925a75f572246221c`

This is a read-only source and test-definition comparison. No GitHub Actions or local tests were executed; no tests are claimed to pass on these exact heads.

## Key compatibility finding
The Futures test plan initially proposed an accepted-event-only meaning for `generation`, while Gateway PR #7 characterizes v0.1 `generation` as an observable diagnostic/state-change counter that may advance on stale/BLOCK observations and derived refreshes. The Futures plan's own compatibility note says its accepted-only semantics are proposal-only. These meanings must not be implemented under the same v0.1 field.

Interim compatibility recommendation:
- Preserve existing v0.1 `generation` semantics; do not redefine it in place.
- Keep `snapshot_generation` for committed snapshot revisions, including derived sector refreshes.
- If a downstream consumer needs accepted-event counts, propose a separately named/versioned field such as `accepted_event_generation`, after owner review.
- Track latest-observed diagnostic provenance separately from accepted-snapshot provenance.
- Treat `bundle_version` and coherent immutable as-of semantics as proposed, not already implemented.

## Cross-project concepts that must not be conflated
1. Gateway transport/data readiness.
2. Bundle consistency: coherent single version versus explicitly best-effort component versions.
3. Authenticated source provenance/freshness.
4. Consumer-specific input eligibility.
5. Execution/trading authorization.

A positive result in one dimension cannot imply a positive result in the next. Gateway `READY` or `DEGRADED` alone is not proof of atomicity or authenticated freshness. Futures Shadow remains `DATA_BLOCKED` until its independent trust/freshness policy is satisfied. Any Market Master acceptance of `DEGRADED` must remain explicitly degraded and non-authorizing.

## Requirement-to-test matrix (synthetic acceptance cases)
| ID | Setup | Gateway acceptance | Futures consumer acceptance |
|---|---|---|---|
| XCP-01 | Accepted snapshot seq 2; feature/quality advances to seq 3 during bundle assembly | Either all components use one captured bundle version, or response declares best-effort and exposes component versions | Decision-grade consumer rejects mismatch or requires explicit best-effort policy; no implied atomicity |
| XCP-02 | New stale/BLOCK event after accepted snapshot | Latest-observed diagnostics may update per contract; accepted snapshot and snapshot_generation stay unchanged | Cannot infer accepted freshness from diagnostic alone; Shadow remains DATA_BLOCKED |
| XCP-03 | Sector snapshot recomputed from new market reference without new sector event | Provenance records sector input version AND market-reference version; notification is a derived refresh | Consumer can trace derived inputs; cannot count it as a direct new sector observation |
| XCP-04 | Fresh callback + matching identity + signed quality PASS, trust source unverified | Gateway readiness does not authenticate source | Shadow remains DATA_BLOCKED; no order/exec authority |
| XCP-05 | Fresh callback but signed quality FAIL | Preserve independent quality FAIL | Freshness cannot override quality FAIL |
| XCP-06 | Missing/unapproved freshness policy, unknown timestamp semantics, future/naive/stale time | Report insufficient/blocked provenance, no optimistic fallback | Shadow remains DATA_BLOCKED |
| XCP-07 | HTTP bundle and WebSocket notification disagree on version/provenance | Versioned schema and parity contract detect mismatch; subscriber can re-fetch | Consumer rejects mismatch or requests consistent version |
| XCP-08 | Captured bundle V, then mutation/ingest creates V+1 | Option A: old payload remains immutable; Option B: do not claim atomicity and label component versions | Consumer never treats mutable historical payload as a stable audit record |
| XCP-09 | Duplicate/decreasing store sequence or no-op/failed build | No false accepted snapshot publication; counter semantics remain explicit | Freshness/readiness cannot advance from rejected event |
| XCP-10 | Gateway READY or DEGRADED with absent component provenance | Readiness and consistency/freshness statuses remain separate | Consumer policy explicitly decides eligibility; no execution permission follows |

## Open owner decisions before implementation
1. Choose Option A (immutable/versioned coherent bundle) or Option B (component provenance + explicit best-effort contract); keep v0.1 explicitly best-effort meanwhile.
2. Decide whether downstream needs a separate accepted-event counter.
3. Define mandatory component provenance: source identity, source time, receive time, store sequence, component version and derived-input version.
4. Define how Market Master may handle DEGRADED input without describing it as verified/atomic.
5. Preserve Futures independent freshness/trust checks and DATA_BLOCKED state until approved evidence exists.
6. Specify HTTP/WebSocket parity, subscriber gap detection, immutability and version migration.
7. Only after approval, add synthetic tests first, then scoped runtime/API changes in a separate reviewed PR.

## Actions-free workflow and backup notes
- This document is a backup-only design artifact.
- No workflow/test/runtime source changed; no PR head or main branch changed.
- No Actions run or rerun; no local test execution.
- Do not push documentation to workflow-triggering `work/**` branches while Actions quota is exhausted.
- The Market Master bridge workflow has a separate known coverage gap: its current workflow lacks `Research/hts_screenshot_snapshot_bridge_v1.py`, its test file and its report in path filters, and lacks a step running `python Research/test_hts_screenshot_snapshot_bridge_v1.py`. See the Market Master backup matrix for the exact patch list.
- Safety remains `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; no live endpoints/orders, signing, deployment, restart/relogin, host/scheduler/ACL changes, main writes, or merge.
