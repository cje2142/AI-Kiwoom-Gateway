# Consumer Bundle As-of Contract Proposal — 2026-10-12

**Status:** Review-only proposal; no runtime decision or implementation authorized  
**Gateway branch:** `test/consumer-generation-asof-contract-2026-10-12`  
**Current characterized head before this proposal:** `d986785905a8a4803bebb35059facc378e6a1fd5`  
**Related work:** Gateway PR #6 (stale subscriber notifications), PR #7 (generation/as-of characterization), Futures-Trading-Master PR #23 (cross-project evidence backup)

## 1. Executive recommendation

Treat a coherent as-of bundle as the target contract for any consumer that may use the bundle as an input to trading research or strategy gating. Preserve the existing `bundle_schema_version=0.1` behavior as explicitly best-effort until a versioned replacement is designed and reviewed. Do not silently retrofit atomicity claims into the existing response.

Preferred direction for a future versioned contract:

- **Target:** Option A, immutable/versioned bundle view, where snapshot, feature values, quality/provenance and readiness are captured from one published state version.
- **Compatibility bridge:** Option B metadata may be added to the existing contract only if each component's provenance is truthful and the response clearly states that v0.1 is non-atomic. Component provenance is not a substitute for coherent state when a consumer requires a single decision-time view.
- **Decision gate:** Before runtime implementation, confirm downstream requirements and API compatibility. This document is not approval to change runtime code.

Rationale: deterministic test evidence proves that the current `bundle()` can return a cached snapshot from sequence 2 together with feature/quality state from sequence 3. Consumers must not mistake one response object for one atomic market-time view.

## 2. Observed current behavior

Source reviewed: `04_Core/src/ai_kiwoom_gateway/consumer/runtime.py`.

1. `bundle()` obtains `current_payload()`, then `quality_state()`, evaluates readiness, and reads generation counters; these reads do not share one immutable bundle watermark.
2. `ingest_event()` advances `generation` and records latest-observed quality before BLOCK and stale-event rejection checks.
3. A blocked or stale observation may therefore update diagnostic quality and observable generation while leaving the accepted snapshot and `snapshot_generation` unchanged.
4. `_refresh_sector_market_reference()` rebuilds existing sector snapshots after an accepted market event. This can advance a sector's generation and snapshot_generation without a new direct sector event.
5. Current quality rows describe latest-observed event provenance, not necessarily the accepted event represented in the current snapshot.
6. HTTP resources are separately requested and the current source does not prove that context, feature, quality and bundle endpoints share an atomic as-of watermark.

These are source/test characterizations, not claims of a live production incident.

## 3. Contract vocabulary (must remain unambiguous)

| Term | Proposed meaning |
|---|---|
| `generation` | Observable per-asset/symbol state-change counter. It can advance for diagnostics/observations and derived refreshes. It is not an accepted-event count. |
| `snapshot_generation` | Counter for committed snapshot revisions, including derived sector refreshes. It is not a count of direct events only. |
| `observed_event_provenance` | Source time, received time, gate action, continuity status and store sequence for the latest observed event, including rejected events. |
| `accepted_snapshot_provenance` | Provenance of the event inputs actually committed into a snapshot. Must not be inferred from latest-observed quality. |
| `derived_input_provenance` | Versions/provenance of inputs used to derive a snapshot, especially the sector event inputs and market-reference snapshot. |
| `bundle_version` | Proposed monotonic version identifying one published bundle state for an asset/symbol. It is not currently implemented. |
| `as_of` | Explicitly defined logical publication/version boundary. Do not imply that this is a wall-clock timestamp or a common source timestamp unless guaranteed. |

Counter semantics must be documented and tested. Do not overload existing counters to solve a different problem.

## 4. Options

### Option A — immutable/versioned bundle view (preferred target for decision-grade consumers)

At a publication boundary, capture the response components from one immutable state/version. Event ingestion builds a new state/version and publishes it as a unit; an in-flight bundle response must finish against the captured version rather than re-reading mutable state halfway through.

**Required properties**
- Snapshot, features, quality/provenance, readiness and counters refer to the same captured state version, or readiness explicitly identifies a different dependency/version where the domain contract requires it.
- Derived sector state records both the accepted sector-event inputs and the market-reference version used in its calculation.
- Notifications identify the version they publish. Subscribers do not observe mutable dictionaries being changed after publication.
- The publication model is deterministic under event interleaving.
- Existing v0.1 response behavior is not silently re-labelled as atomic. A new schema/API version or an explicit compatibility migration is required.

**Benefits:** strongest consumer semantics; easier replay and audit; fewer downstream race-handling assumptions.

**Costs/risks:** larger coordinated runtime change; requires careful handling of mutable nested payloads, derived-sector recomputation, memory/copy costs, notification ordering and HTTP/WebSocket parity.

### Option B — component-level provenance with explicit best-effort semantics

Keep the existing assembly behavior but expose enough truthful component metadata for consumers to detect mismatch, and document that a bundle is not an atomic as-of view.

**Required properties**
- Every component includes a version/generation and available source-time/store-sequence provenance.
- Derived sector provenance identifies both the sector input version and market-reference version.
- The schema explicitly says components can represent different versions; no single bundle-wide atomicity claim is made.
- Readiness is not inferred from the latest observed diagnostic alone.
- HTTP and WebSocket expose identical provenance semantics.

**Benefits:** smaller, more backward-compatible initial change.

**Costs/risks:** every consumer must correctly detect and handle mismatches; missing or partial metadata can create false confidence; does not provide a single coherent decision-time view.

### Decision rule

- Choose **A** for a contract intended to supply one coherent view to strategy/research decisions, replay, or audit.
- Choose **B** only when all downstream consumers explicitly accept best-effort/non-atomic output and can reject or reconcile mismatched components.
- If consumers have different needs, keep v0.1 explicitly best-effort and introduce a separately versioned coherent bundle rather than promising both semantics through one ambiguous schema.

## 5. Acceptance-test plan (synthetic only)

These are proposed contract gates; they are not yet implemented unless already covered by the current characterization tests.

### AT-01 — interleaving cannot produce an undeclared mixed version
- Arrange a deterministic hook after the outer bundle captures its state and before it finishes reading components.
- Ingest a newer accepted order-book event during that window.
- **Option A pass:** every component in the returned bundle is from the captured bundle_version; a subsequent bundle can see the newer version.
- **Option B pass:** each differing component carries its own version/provenance and the response explicitly declares non-atomic semantics; a consumer helper detects the mismatch.
- Fail if the response appears coherent while silently mixing snapshot sequence 2 with feature/quality sequence 3.

### AT-02 — stale/blocked observation is not accepted snapshot provenance
- Begin with an accepted snapshot, then send stale and BLOCK observations.
- Assert latest-observed quality records the rejected observation, observable generation may advance, accepted snapshot bytes/version remain unchanged, and snapshot_generation does not advance.
- Assert subscriber notification semantics remain explicit and monotonic.
- Assert readiness does not promote the rejected event to accepted freshness.

### AT-03 — derived sector provenance
- Accept sector sequence N, then accept a newer market reference that rebuilds the sector snapshot without a new sector event.
- Assert sector snapshot revision advances according to documented counter semantics.
- Assert provenance identifies sector input sequence N and the market-reference version used.
- Assert the notification describes a derived refresh, not a fabricated new sector observation.

### AT-04 — readiness/freshness separation
- Provide a fresh-looking latest-observed diagnostic that is BLOCKed or stale while the accepted snapshot is older.
- Assert readiness cannot claim accepted snapshot freshness solely from that diagnostic.
- Missing provenance must yield explicit unknown/blocked/insufficient state, not optimistic inference.

### AT-05 — HTTP/WebSocket contract parity
- Publish a known bundle version and compare HTTP bundle response with the corresponding WebSocket notification.
- Assert schema version, component versions, provenance, readiness and safety constraints agree.
- If delivery ordering skips intermediate notifications, the consumer must be able to detect a version gap and re-fetch; no silent regression to an older version.

### AT-06 — immutability / aliasing (Option A)
- After publishing bundle version V, mutate or ingest a later event producing V+1.
- Assert the previously captured V response and subscriber payload do not change.
- Include nested dict/list payloads, not only top-level equality.

### AT-07 — version monotonicity and failure paths
- Exercise accepted event, stale rejection, BLOCK observation, derived refresh, no-op snapshot build and subscriber publication.
- Assert documented monotonicity rules and that failed/no-op builds do not falsely advertise a committed snapshot version.
- Assert no counter overflow/reset behavior is ambiguous across runtime restart if persistence is not provided.

## 6. API / compatibility requirements

- Do not change the meaning of `bundle_schema_version=0.1` in place.
- If Option A is selected, define the new schema/version field and migration/deprecation policy before implementation.
- Preserve existing `read_only=true`, `execution_enabled=false`, and `orders_authorized=false` constraints.
- Do not expose raw broker-native fields or raw market streams as a side effect of adding provenance.
- Keep readiness as data readiness only; it is not strategy authorization, execution authorization, or proof of source freshness.
- Document null/missing provenance and clock-domain differences explicitly.
- Keep source time, receive time, local publication version, and store sequence as separate concepts.

## 7. Implementation sequence after review

1. Obtain downstream requirements from AI-Market-Master and AI-Futures-Trading-Master consumers: must they have a single coherent decision-time view, or can they consume/reconcile best-effort components?
2. Approve Option A or B and record API compatibility requirements.
3. Implement contract acceptance tests first in a separate Draft PR; keep synthetic fixtures only.
4. Implement runtime state/version changes in a separate, reviewable PR with race tests and rollback/compatibility plan.
5. Run hosted tests plus supported Windows-local tests in an isolated validation environment.
6. Verify exact-head CI and update the cross-project backup.
7. Do not merge, deploy, or change live runtime as part of this proposal.

## 8. Safety and non-goals

- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Futures Shadow remains `DATA_BLOCKED` until independent source provenance and freshness gates are established.
- Synthetic test/documentation scope only.
- No live Gateway/Adapter calls, live market data, account/position/order endpoints, signing, order placement, deployment, restart/relogin, host/scheduler/ACL changes, main-branch writes, or merge.
- This proposal does not assert that a production incident occurred, nor that hosted Linux CI validates Windows/OCX runtime behavior.


## 9. Cross-project counter-semantics conflict — must be resolved before implementation

A review of the existing Futures-Trading-Master backup plan found a material proposal conflict that must not be silently reconciled:

- `Backup/CONSUMER_GENERATION_ASOF_REGRESSION_TEST_PLAN_2026-10-12.md` in AI-Futures-Trading-Master proposes redefining `generation` as accepted-input/event-state mutation only, incremented after gate and ordering checks.
- The current Gateway branch source and passing PR #7 characterization treat `generation` as an observable change counter that may advance for BLOCK/stale diagnostics, while `snapshot_generation` advances only on committed snapshot revisions (including derived sector refreshes).
- These meanings are incompatible if implemented under the same field without a versioned contract. The Futures plan was drafted from a read-only review of Gateway `main`, while the current PR branch has since characterized the diagnostic-first behavior and its subscriber notification contract.

**Recommended compatibility rule:** do not redefine `generation` in place in schema v0.1. Keep it as the current observable-generation counter for the existing contract. If consumers require accepted-event accounting, introduce a separately named and explicitly versioned `accepted_event_generation` (or equivalent) with acceptance semantics, plus tests. For derived sector changes, retain the distinction between direct accepted-event accounting and `snapshot_generation`; a market-reference refresh is a committed derived snapshot revision, not a new direct sector event.

Before implementation, reconcile the Futures backup test plan with this proposal through a short cross-project decision record:
1. Existing v0.1 `generation` meaning and compatibility policy.
2. Whether a separate accepted-event counter is needed by downstream consumers.
3. Whether derived refreshes need a distinct counter or are fully represented by `snapshot_generation` plus derived-input provenance.
4. The migration/versioning rule for consumers that currently use generation/readiness as a freshness signal.

Add acceptance tests for BLOCK, stale market/sector, accepted direct events, duplicate/decreasing store_sequence, and derived sector refresh that prove each counter has exactly one documented meaning. Until the decision is approved, the test plan's accepted-only interpretation remains a proposal, not an implementation instruction.


## 10. Downstream consumer contract review — 2026-10-12

A read-only review of the current consumer adapters found a second cross-project distinction relevant to the contract review:

- **AI-Futures-Trading-Master** `07_Runtime/gateway_shadow_adapter_v0_1.py` currently returns `DATA_BLOCKED` for every v0.1 bundle, including upstream `readiness.state="READY"`, adding `REALTIME_FRESHNESS_EVIDENCE_UNVERIFIED`. Its stated boundary is ingestion/readiness only; no trade plan or order is authorized.
- **AI-Market-Master 3.2** `Research/gateway_shadow_adapter_v0_1.py` currently returns `ENGINE_INPUT_READY` whenever Gateway readiness is not `HOLD`, including `DEGRADED`. Its response still says Dashboard execution and strategy action did not occur. Its tests explicitly expect `DEGRADED` to produce `ENGINE_INPUT_READY`.
- In the inspected adapters, neither contract validates `generation`, `snapshot_generation`, a bundle-wide as-of watermark, or component-level source provenance before returning its input-gate status.

These differences are not, by themselves, proof of a production defect: the adapters have different declared boundaries. However, they demonstrate that "Gateway readiness", "bundle consistency", "freshness verified", and "downstream input accepted" are separate concepts and must not be conflated.

**Required cross-project review questions**
1. Is `DEGRADED` allowed as a research/dashboard input for AI-Market-Master? If yes, the result must remain visibly degraded and must not be described as freshness-verified or atomic.
2. Must AI-Futures-Trading-Master continue to block all input until its independently authenticated realtime freshness policy is verified? Current design says yes.
3. Which consumers require a coherent immutable as-of bundle versus component-level provenance and best-effort behavior?
4. Must downstream adapters validate bundle/component version and source identity before assigning any positive input-gate status?

**Recommendation:** define distinct machine-readable fields/statuses for (a) Gateway transport/data readiness, (b) bundle consistency status, (c) authenticated freshness/provenance status, and (d) consumer-specific input eligibility. Do not use a single `READY`/ `ENGINE_INPUT_READY` label as evidence for all four. This is a contract recommendation only; do not change either downstream adapter in this Gateway PR.
