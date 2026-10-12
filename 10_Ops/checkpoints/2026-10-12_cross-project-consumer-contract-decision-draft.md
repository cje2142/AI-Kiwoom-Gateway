# Cross-Project Consumer Contract Decision Draft — 2026-10-12

**Status: DRAFT / review required. No API or runtime decision is approved by this record.**

## Purpose

Align the Gateway Consumer contract with the downstream adapters in AI-Market-Master 3.2 and AI-Futures-Trading-Master before any implementation. This draft consolidates the source/test characterization on Gateway PR #7 and the downstream adapter review. It is not evidence of a live production incident.

## Verified baseline

- Gateway PR #7 is Draft/Open/Unmerged on branch `test/consumer-generation-asof-contract-2026-10-12`. Head observed before this checkpoint: `542a888f67b500a5a529b170d0ed368b5eaffad4`.
- Current Consumer bundle assembly can mix a cached snapshot from store sequence 2 with features/quality/counters reflecting sequence 3 under deterministic synthetic interleaving. A bundle-wide atomic as-of watermark is not established.
- `generation` is an observable bundle/diagnostic-change counter; stale/BLOCK observations may advance it.
- `snapshot_generation` counts committed snapshot revisions, including derived sector refreshes triggered by a market-reference update. It is not a count of direct accepted events for that asset.
- Latest-observed quality can describe a rejected/stale event while the accepted snapshot remains older.
- Gateway PR #7 exact-head Actions run and combined status for the observed head returned no records through the available connector. Treat exact-head CI as **unverified**, not passed. Existing successful runs on older SHAs do not validate this head.
- The latest proposal records downstream differences: Futures Shadow blocks v0.1 input pending independent realtime freshness/provenance verification; Market Master allows Gateway READY or DEGRADED to reach ENGINE_INPUT_READY, while explicitly not executing the Dashboard/strategy. The reviewed adapters do not validate Gateway generation or component as-of provenance.

## Contract dimensions that must stay separate

| Dimension | Meaning | Must not be inferred from |
|---|---|---|
| Gateway readiness | Gateway's own data-readiness state | Atomicity, authenticated freshness, consumer authorization |
| Bundle consistency | Whether components share one declared version/as-of view | A READY/DEGRADED label alone |
| Source freshness/provenance | Evidence for source identity, timestamps, sequence/version, and freshness policy | Latest-observed quality alone |
| Consumer input eligibility | Consumer-specific gate and policy result | Gateway readiness alone |
| Execution authorization | Explicitly separate operational/trading permission | Any of the above dimensions |

## Counter compatibility rule

Do not redefine `generation` in schema v0.1. Preserve its current observable-change meaning unless a separately reviewed, versioned contract authorizes a migration. If a downstream consumer needs accepted-event accounting, propose a separate field (for example `accepted_event_generation`) with explicit semantics and tests. Keep `snapshot_generation` for committed snapshot revisions, including derived refreshes. Do not treat a derived sector refresh as a new direct sector event.

## Design decision still required

- **Option A — immutable/versioned coherent bundle:** assemble and publish each bundle from one immutable version, including explicit derived-sector input provenance. This is the preferred target if the bundle is used as one coherent decision/replay/audit view, but it is a larger runtime/API change.
- **Option B — component provenance + explicit best-effort semantics:** preserve assembly behavior, expose per-component versions/provenance, and explicitly declare that components may differ. Consider only if every downstream consumer accepts and correctly handles non-atomic results.

Neither option is approved here. Do not implement either until downstream owners review requirements, schema compatibility, and acceptance criteria. Do not claim the current v0.1 bundle is atomic.

## Review questions for downstream owners

1. Does AI-Market-Master intentionally accept DEGRADED data for research/dashboard inputs? If yes, must degraded status and provenance gaps remain explicit at every handoff?
2. Must AI-Futures-Trading-Master continue to block all input until independent realtime freshness/provenance is verified? Current Shadow policy says yes; do not relax it as part of this work.
3. Which consumers require one coherent immutable as-of view, and which can accept component-level best-effort semantics?
4. Which component provenance fields are mandatory (source identity, source time, receive time, store sequence, component version, derived market-reference version)?
5. Is a separate accepted-event counter required, or are current `generation` plus `snapshot_generation` and explicit provenance sufficient?
6. What schema versioning and compatibility migration is required before any public API field/meaning changes?

## Required synthetic acceptance gates before runtime implementation

1. Interleaving: no silently mixed version; either one coherent `bundle_version` or explicit per-component versions and declared best-effort status.
2. Stale/BLOCK: observed quality may change, but accepted snapshot bytes/version and `snapshot_generation` must not advance for the rejected event.
3. Derived sector refresh: record both sector input provenance and the market-reference version used; counters/notification describe a derived snapshot revision, not a new sector event.
4. Readiness/freshness: latest-observed diagnostics cannot alone establish accepted-snapshot freshness or authenticated source provenance.
5. HTTP/WebSocket parity: schema, version, provenance, consistency status, readiness and safety constraints agree.
6. Immutability (Option A): previously captured/published bundle V cannot mutate after V+1.
7. Monotonicity/failure paths: accepted, stale, BLOCK, derived refresh, no-op and failed builds cannot produce ambiguous or falsely committed versions.
8. Cross-project adapter gates: test Gateway READY/DEGRADED, missing provenance, version mismatch and stale accepted snapshot independently for Market Master and Futures Shadow; never convert readiness into execution permission.

## Sequenced work plan

1. Confirm the exact PR #7 head SHA and obtain a real Actions run result tied to it; inspect job/test results. Connector results currently do not establish this.
2. Review the counter and as-of contract with both downstream repositories; record explicit owner decisions rather than reconciling incompatible proposals silently.
3. Add/adjust synthetic acceptance tests in a separate Draft PR after the contract choice is approved.
4. Implement runtime/API changes only in a separately scoped and reviewed PR, with schema versioning, race tests, compatibility plan, and supported Windows-local validation.
5. Re-verify exact-head hosted CI and update the cross-project evidence record.

## Safety invariants

- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Futures Shadow remains `DATA_BLOCKED` until its independent freshness/provenance policy is satisfied.
- Synthetic tests and documentation only in this PR.
- No live Gateway/Adapter calls, live market data, account/position/order endpoints, signing, order placement, deployment, restart/relogin, host/scheduler/ACL changes, main-branch writes, or merge.

## Links

- Gateway PR #7: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/7
- Gateway as-of proposal: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/test/consumer-generation-asof-contract-2026-10-12/10_Ops/design/2026-10-12-consumer-bundle-asof-contract-proposal.md
- Gateway characterization checkpoint: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/test/consumer-generation-asof-contract-2026-10-12/10_Ops/checkpoints/2026-10-12_consumer-generation-asof-characterization.md
- Futures Trading Master PR #23: https://github.com/cje2142/AI-Futures-Trading-Master/pull/23

