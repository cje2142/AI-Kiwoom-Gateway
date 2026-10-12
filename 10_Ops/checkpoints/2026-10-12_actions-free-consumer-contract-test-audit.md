# Actions-Free Consumer Contract-to-Test Audit — 2026-10-12

**Status:** Read-only source inspection; no tests executed. No runtime behavior or public contract changed.

## Scope inspected

- Gateway PR #7 branch `test/consumer-generation-asof-contract-2026-10-12`
  - `08_Tests/integration/test_consumer_bundle_interleaving.py`
  - `08_Tests/integration/test_stale_bundle_subscriber_contract.py`
  - `.github/workflows/consumer-bundle-interleaving.yml`
  - `.github/workflows/stale-bundle-subscriber-contract.yml`
- Futures PR #23 branch `review/issue3-cross-gate-bypass-regression-2026-10-11`
  - `08_Tests/test_issue2_issue3_cross_gate_bypass_v0_1.py`
  - `.github/workflows/python-ci.yml`

This audit does not establish test pass/fail on current heads. GitHub Actions is blocked before meaningful steps on the latest reported runs; this is static test-source review only.

## Requirement-to-test matrix

| Contract / safety requirement | Existing coverage found | Assessment | Remaining gap / next test idea |
|---|---|---|---|
| Consumer bundle may interleave with a newer accepted event | Gateway interleaving test injects sequence 3 after cached sequence 2 snapshot was obtained; asserts old snapshot values alongside newer features, quality, and counters | **Characterized; coherence not guaranteed** | Once contract owner chooses coherent as-of vs explicit best-effort provenance, encode the chosen behavior as a normative assertion rather than only reproducing mixed state |
| Separate observable generation vs accepted snapshot revision | Stale subscriber test checks accepted event gives both counters 1, then stale observation gives generation 2 while snapshot_generation remains 1 | **Partially specified by tests** | Add a compact transition table for ACCEPT, BLOCK, stale, equal-time/lower-sequence, and derived refresh; assert counter values against the approved semantics |
| Stale observation can update latest-observed diagnostics without replacing accepted snapshot | Parameterized market-program and sector-index cases cover stale ACCEPT/BLOCK gates and two stale-order shapes | **Good synthetic coverage for those event types** | Check other event families only if they share the same implementation path; avoid broadening without source evidence |
| Subscriber receives observable diagnostic changes | Stale test subscribes to bundle topic and asserts the next notification equals the current bundle and no extra message remains | **Covered for exercised stale cases** | Add a case for multiple queued diagnostic changes if downstream consumers rely on every intermediate event rather than latest state |
| Market-reference refresh may update derived sector snapshot without a sector event | Stale contract file includes a dedicated test for market reference refresh | **Dedicated case exists; execution not verified here** | Confirm expected generation/snapshot_generation deltas against approved contract; add provenance linking derived sector snapshot to the market-reference revision |
| Gateway READY/freshness/identity match must not independently authorize Shadow | Futures cross-gate test asserts a fresh event and matching declared identity remain `IDENTITY_MATCHED_NOT_AUTHENTICATED`; Shadow remains `DATA_BLOCKED` | **Fail-closed behavior covered synthetically** | Preserve the independent trust boundary; do not equate matching identity strings/digests with independent authentication |
| Zero callbacks cannot be compensated by Gateway READY or identity match | Futures test expects `NO_OBSERVED_CALLBACKS` and reasserts Shadow remains blocked | **Covered** | Add only if callback count source/clock provenance contract changes |
| Identity mismatch blocks binding | Futures test mutates session identity and expects `POLICY_EVIDENCE_IDENTITY_MISMATCH:session_id` | **Covered for session mismatch** | A field-by-field identity matrix may help ensure every required identity component is checked consistently |
| Signed quality PASS is not realtime readiness or execution authority | Futures test asserts `VALIDATED_CANDIDATE_NOT_AUTHORIZED`, trust source not independently verified, production eligibility/signing/publishing/execution all false, Shadow blocked | **Covered for positive synthetic signature path** | Keep tests proving signature validity does not authenticate the trust source itself |
| Signed quality FAIL and freshness are independent gates | A dedicated test named `test_signed_quality_fail_and_fresh_event_remain_independent` exists in the inspected file | **Test exists; full body not fully reviewed in this checkpoint** | Re-read full case and verify all fail-closed output flags if deeper audit is needed |
| CI jobs should exercise relevant tests on the exact HEAD | Gateway workflows target the two regression tests; Futures workflow runs compileall, pytest, and Windows PowerShell preflight | **Workflow definitions inspected, latest jobs did not expose executed steps** | After billing/quota access is restored, run once on exact current heads and record commit SHA, completed steps, and test totals |

## Key interpretation

1. The Gateway interleaving test is a characterization of mixed-state behavior. It is not proof that an atomic bundle contract exists, and it does not decide whether the desired API is a coherent immutable/versioned bundle or best-effort components with explicit per-component provenance.
2. The stale-observation tests deliberately distinguish **latest observed quality** from **accepted snapshot provenance**. Consumers must not infer that the quality row necessarily describes the event that produced the retained snapshot.
3. The Futures tests enforce a separate fail-closed boundary. Freshness, a matching identity declaration, or signed quality PASS alone do not establish independently authenticated trust or authorize execution.
4. Current-head CI status remains unverified by executed test steps because the latest affected jobs returned empty step arrays and no usable logs. Static inspection must not be described as a passing test run.

## Recommended next step without Actions

Write an explicit contract decision draft for the Gateway bundle:
- define `generation` (all observable diagnostics vs accepted market state),
- define `snapshot_generation` (accepted base snapshots and derived refreshes),
- specify provenance/as-of fields per bundle component,
- state whether mixed-state bundles are permitted,
- define subscriber notification guarantees.

Then map each decision to deterministic synthetic tests. Keep the decision as a draft until downstream consumer owners review it; do not change runtime code or freeze new semantics unilaterally.

## Safety and repository policy

- `read_only=true`
- `execution_enabled=false`
- `orders_authorized=false`
- Futures Shadow remains `DATA_BLOCKED`.
- PR #7 and PR #23 remain Draft/Open/Unmerged.
- No Actions reruns, no live Gateway/Adapter calls, no order/signing/deployment, no host/scheduler/ACL changes, and no writes to `main`.
