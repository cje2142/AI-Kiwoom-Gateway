# Draft Consumer Bundle Contract Decision — 2026-10-12

**Status: DISCUSSION DRAFT — NOT APPROVED.** This document records unresolved API semantics and proposes reviewable options. It does not change runtime behavior or make a normative decision on behalf of downstream consumers.

## Why this decision is needed

Static inspection of the Gateway consumer tests found two distinct behaviors:
- The interleaving regression deliberately exposes an older cached snapshot alongside newer derived features/quality/counters after a newer event is injected.
- The stale-subscriber regression distinguishes latest-observed diagnostic state from the accepted snapshot revision.

These are useful characterizations, but the intended consumer-facing consistency contract is not yet settled. Current Actions jobs did not expose executed test steps, so this document is based on source inspection, not a passing test run.

## Decisions requiring owner review

| ID | Question | Option A | Option B | Recommendation for discussion (not approval) |
|---|---|---|---|---|
| D1 | What does `generation` mean? | Monotonic revision of every observable bundle/diagnostic change | Revision only when accepted market state changes | Prefer A if subscribers use it as a change token; document that it is not snapshot provenance. |
| D2 | What does `snapshot_generation` mean? | Revision of accepted base snapshot only | Revision of accepted snapshot plus derived snapshot refreshes | Define it as a snapshot revision and specify exactly which accepted/derived updates advance it. Do not infer from its name alone. |
| D3 | Are mixed-state bundles allowed? | No: publish an immutable coherent bundle built from one revision/as-of boundary | Yes: best-effort components may reflect different revisions | Prefer A for consumers that need atomic calculations; if B is required, make component-level provenance explicit and warn consumers not to treat the bundle as atomic. |
| D4 | What provenance is exposed? | One bundle-level `as_of`/revision | Per-component source revision, event identity, observation time, and accepted/derived status | At minimum expose enough per-component provenance to prove which event/revision each value came from. |
| D5 | What does a subscriber notification guarantee? | Every state transition is delivered in order | Notification is a wake-up/current-state signal and intermediate states may be coalesced | State whether ordering and every-intermediate-event delivery are contractual; test only the chosen guarantee. |
| D6 | How are stale/blocked observations represented? | Diagnostics can update independently while accepted snapshot remains stable | Reject the observation without changing consumer-visible bundle state | If independent diagnostics are retained, clearly separate latest-observed quality from accepted-snapshot quality/provenance. |

## Candidate transition semantics to approve explicitly

The table below is a proposal for review, not a claim about the current implementation.

| Input case | Accepted snapshot | Latest-observed diagnostics | `generation` | `snapshot_generation` |
|---|---|---|---|---|
| New acceptable event | Replace/update | Update | Advance | Advance |
| Stale or policy-blocked event | Retain | Update with rejected observation and reason | Advance if diagnostics changed | Do not advance |
| Identical/no-op observation | Retain | Implementation/contract choice | Advance only if observable state changed | Do not advance |
| Derived snapshot refresh from changed reference data | Update derived component with explicit source provenance | Update if applicable | Advance if observable bundle changed | Advance only if the derived component is included in this revision's definition |

Owners must decide whether this transition model matches consumer needs before tests encode it.

## Synthetic tests to add after decisions are approved

1. **Generation transition table:** ACCEPT, stale, BLOCK, identical/no-op, and derived-reference refresh; assert exact counter deltas.
2. **Coherence/as-of test:** inject a new event between component reads. For a coherent contract, assert every component comes from one revision; for best-effort, assert component-level provenance exposes the mixed revisions and no false atomicity claim is made.
3. **Accepted-vs-observed separation:** after a stale or blocked event, assert accepted snapshot values and their provenance remain unchanged while diagnostic provenance identifies the rejected observation.
4. **Notification contract:** test ordering, coalescing, and whether multiple updates can be observed between subscriber reads, matching the approved delivery guarantee.
5. **Derived refresh provenance:** change reference data without a sector event; assert the derived component records the reference revision and its own snapshot revision behavior.
6. **No silent semantics drift:** ensure tests fail if `generation` and `snapshot_generation` are swapped, conflated, or advanced inconsistently with the approved table.

## Review checklist before implementation

- [ ] Consumer owners choose D1–D6 and record the rationale.
- [ ] Confirm whether consumers need an atomic snapshot or can safely handle best-effort components.
- [ ] Specify the exact source event/revision/time fields and their clock/ordering semantics.
- [ ] Approve the transition table and notification guarantee.
- [ ] Map each approved decision to deterministic synthetic tests.
- [ ] Run tests locally or in CI when a runner is available; report exact SHA and results.
- [ ] Only then implement the smallest runtime change, if any, on a review branch.

## Scope and safety

- This is a documentation-only proposal; no runtime code, tests, workflows, PR heads, or public API semantics were changed.
- No GitHub Actions workflow was run or dispatched.
- Backup branch: `backup/ci-start-failure-investigation-2026-10-12`.
- Keep PR #7 and PR #23 Draft/Open/Unmerged until reviewed.
- `read_only=true`, `execution_enabled=false`, `orders_authorized=false`; Futures Shadow remains `DATA_BLOCKED`.
