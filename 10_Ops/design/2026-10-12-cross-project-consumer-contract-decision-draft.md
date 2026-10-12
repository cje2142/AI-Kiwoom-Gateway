# Cross-Project Consumer Contract Decision Draft — 2026-10-12

Status: **DRAFT / review required**. This records a safe compatibility baseline for v0.1 and a proposal for the next version. It does not authorize runtime implementation.

## Scope

Repositories:
- AI-Kiwoom-Gateway, Draft PR #7
- AI-Futures-Trading-Master, Draft PR #23
- Downstream reference: AI-Market-Master 3.2 adapter

## Findings confirmed by source/test-plan review

1. Gateway v0.1 `generation` is an observable-state/diagnostic counter and can advance for BLOCK/stale observations and derived sector refreshes.
2. `snapshot_generation` counts committed snapshot revisions, including derived sector-reference refreshes; it is not a direct-event counter.
3. A deterministic synthetic test demonstrates that current bundle assembly can combine an earlier cached snapshot with newer feature/quality/counter state. A bundle-wide atomic as-of watermark is not established.
4. Futures Shadow remains `DATA_BLOCKED` until independent source provenance/freshness is verified, even when Gateway reports READY.
5. AI-Market-Master's inspected adapter permits READY or DEGRADED at its research/input gate, while still stating that dashboard/strategy execution did not occur. This is a consumer-scope difference requiring owner review, not proof of a defect.

## Compatibility baseline proposed for v0.1

- Do not redefine the existing `generation` field as accepted-event-only.
- Preserve `generation` as the current observable-state/diagnostic counter for v0.1.
- Preserve `snapshot_generation` as the committed snapshot revision counter.
- Do not add `accepted_event_generation` unless a downstream requirement is demonstrated and its update rules are reviewed.
- Treat current v0.1 bundle composition as **best-effort/non-atomic**. Consumers must not infer that all fields describe one instant or one source event.
- Keep observed-event diagnostics distinct from accepted-snapshot provenance. A stale/BLOCK diagnostic may be newer than the retained accepted snapshot.
- A derived sector refresh must identify both the sector-event input and the market-reference version that caused the derived revision; a sector event counter alone is insufficient provenance.
- Gateway readiness is data/transport readiness only. It does not establish bundle consistency, independently authenticated freshness, consumer eligibility, strategy execution, or execution authority.

## Next-version architecture recommendation (not yet approved)

For decision-grade consumers, prefer an immutable/versioned coherent bundle in a reviewed new contract version. The bundle should bind snapshot, features, quality, derived inputs, counters, and an explicit bundle version/as-of identity to one captured state.

Until that design is reviewed and implemented:
- v0.1 remains explicitly best-effort and backward-compatible;
- consumers requiring a coherent single-as-of view must remain blocked from decision-grade use;
- component provenance is a useful compatibility bridge, but must not be described as atomicity.

The final choice between immutable/versioned bundles and explicitly versioned best-effort components requires downstream-owner review. This draft does not make that unresolved product requirement decision.

## Shared synthetic acceptance matrix

1. **BLOCK observation**: diagnostics may update; accepted snapshot and `snapshot_generation` do not advance; status is non-authorizing.
2. **Stale market/sector event**: accepted snapshot is retained; observed diagnostic provenance may change; `snapshot_generation` does not advance.
3. **Accepted monotonic event**: accepted state transition is distinguishable from latest-observed diagnostics.
4. **Duplicate/decreasing store sequence**: rejected event cannot replace accepted state.
5. **Derived sector refresh**: derived snapshot content changes only when inputs change; record sector event provenance and market-reference version separately.
6. **Interleaved bundle assembly**: either all components share one immutable version, or component versions clearly expose the mismatch. Never silently claim atomicity.
7. **HTTP/WebSocket parity**: both interfaces express the same counter and provenance semantics.
8. **Readiness/freshness separation**: READY or DEGRADED cannot independently establish authenticated freshness or authorize a downstream decision.
9. **Immutability and monotonicity**: published versions are not mutated by later ingestion; failed builds do not publish a partial version or advance the committed snapshot version.
10. **Consumer-specific gates**: Futures Shadow remains fail-closed until independent provenance/freshness gates pass; research/dashboard eligibility is separately specified and never implies trading authority.

## Required downstream review questions

- Does AI-Market-Master intentionally accept DEGRADED for research input, and what explicit degraded-state label/limitations must be surfaced?
- Which consumers require coherent single-as-of bundles versus component-level provenance?
- Is there a demonstrated need for `accepted_event_generation`, or are snapshot revisions plus event provenance sufficient?
- What exact fields identify market-reference provenance for derived sector snapshots?
- What compatibility/versioning and migration window is required before introducing a new bundle contract?

## Validation plan

- Add/align synthetic tests against the chosen contract before changing runtime code.
- Run exact-head GitHub Actions on each changed branch and record the tested SHA, run URL, test count, and warnings.
- Hosted CI does not substitute for Windows-local or live OCX/Gateway validation.
- Do not claim atomicity until the implementation and tests establish it.

## Safety boundary

- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Futures Shadow stays `DATA_BLOCKED` until independent trust gates pass.
- No live Gateway/Adapter calls, production keys, signing, orders, host/scheduler/ACL changes, restarts, deployment, merge, or writes to `main`.
- Keep related PRs Draft/Open/Unmerged pending review.
