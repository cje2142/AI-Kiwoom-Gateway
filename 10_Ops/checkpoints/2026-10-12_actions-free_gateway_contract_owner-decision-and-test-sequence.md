# Gateway Contract Owner Decisions and Test Sequence
Date: 2026-10-12
Status: REVIEW CHECKPOINT; NO RUNTIME OR API CONTRACT CHANGE APPROVED.

## Exact revisions reviewed
- Gateway PR #7 head: `19c6530177f1e51c1b392134c5a250a8115d7d14`
- Proposal blob: `40f4fd8cd8d0fbfb147786b771516f41f7d91276`
- Cross-project matrix blob: `ede6378e9230bed0596c92015eec0e3f18c6ba78`
- Futures PR #23 head: `0232817c7be1857af885b82097de938ee6b7ed5f`

## Owner decisions required before runtime changes
1. **Bundle consistency:** choose coherent immutable/versioned bundle (Option A), or explicit per-component provenance and best-effort semantics (Option B). Until approval, do not claim v0.1 bundle atomicity.
2. **Counter compatibility:** preserve existing v0.1 `generation` diagnostic/state-change semantics. Do not redefine it as accepted-event-only. If consumers require that count, consider a separately named/versioned field such as `accepted_event_generation`.
3. **Snapshot counter:** specify exactly when `snapshot_generation` advances; current reviewed contract says committed snapshot revisions, including derived sector refreshes.
4. **Quality provenance:** distinguish latest-observed diagnostic quality from quality attached to the accepted snapshot.
5. **Component provenance:** decide required source identity, event/source timestamp, receive timestamp, store sequence, component version, and derived-input version.
6. **Transport parity:** define HTTP/WS version and watermark parity, notification gap detection, and re-fetch behavior.
7. **Degraded inputs:** define downstream handling without turning READY/DEGRADED into source authentication or execution authority.

## Synthetic test sequence after owner approval
- G-01: interleave ingest between snapshot, feature, and quality reads; assert one captured version OR explicit component versions/best-effort marker.
- G-02: ingest stale/BLOCK diagnostic after accepted snapshot; assert accepted snapshot and snapshot_generation do not change unless an approved contract explicitly says otherwise.
- G-03: recompute sector view from a new market reference; preserve both sector-source and market-reference provenance.
- G-04: compare HTTP response and WS notification for identical version/provenance contract.
- G-05: capture bundle V, then mutate/ingest V+1; historical V payload remains immutable if Option A is selected.
- G-06: duplicate/decreasing store sequence and failed/no-op build cannot falsely publish an accepted snapshot.
- G-07: missing/future/naive/stale timestamps or unapproved policy result in explicit insufficient/blocked provenance.
- G-08: READY and DEGRADED with missing provenance remain separate from consumer eligibility and execution authorization.
- G-09: derived refresh and stale diagnostic counters are tested separately; no undocumented counter reinterpretation.
- G-10: subscriber detects version gap and requests re-fetch without treating notification receipt as proof of completeness.

## Suggested implementation order
1. Obtain written owner decision for Option A/B and counter semantics.
2. Add deterministic synthetic tests only; keep existing v0.1 behavior unchanged until tests and contract agree.
3. Review tests and exact diff statically.
4. After Actions quota is restored, run focused tests, then broader suite; record exact SHA and run result.
5. Only then prepare a separate, narrow runtime/API PR. Do not merge or deploy without review.

## Current limits
This is a static design/test plan. No tests were executed, no code or workflow changed, and no API guarantees are newly asserted. Gateway lifecycle remains centrally owned; no restart/relogin or live OpenAPI+ interaction.

Safety remains `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
