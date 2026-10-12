# Stale Bundle Subscriber Notification Baseline — 2026-10-12

## Purpose
Characterize the current synthetic runtime behavior for Issue #4 before a notification contract is approved. This checkpoint is not approval to change runtime behavior.

## Test coverage added
- `08_Tests/integration/test_stale_bundle_subscriber_contract.py`
- Four synthetic combinations: market `PROGRAM_FLOW` and sector `SECTOR_INDEX`, each with stale `ACCEPT` and stale `BLOCK`.
- Each case subscribes through `SnapshotHub.subscribe()`, establishes an accepted snapshot, drains its initial bundle notification, and then submits an older source timestamp with a higher store sequence.
- Assertions preserve the accepted snapshot, keep `snapshot_generation` unchanged, observe updated diagnostics/`generation`, and characterize subscriber notification behavior.
- `.github/workflows/stale-bundle-subscriber-contract.yml` runs this test file on Ubuntu/Python 3.12 with `contents: read`.

## Expected baseline behavior being characterized
- Stale `ACCEPT`: diagnostics and `generation` change, accepted snapshot and `snapshot_generation` remain unchanged, and no bundle notification is emitted.
- Stale `BLOCK`: diagnostics and `generation` change, accepted snapshot and `snapshot_generation` remain unchanged, and a bundle notification is emitted.
- This test intentionally captures the current asymmetry. It does not assert that the asymmetry is the desired final contract.

## Validation result
- GitHub Actions run [#38194282000](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38194282000) succeeded on Ubuntu/Python 3.12.
- Exact result: `4 passed in 0.04s`.
- The run includes only synthetic tests. The Node.js 20 deprecation warning for upstream GitHub Actions is informational and did not fail the job.
- This is targeted CI evidence only; the Windows full suite has not yet been run on this branch.

## Safety and decision boundary
- No runtime source changed.
- Synthetic events only; no live Gateway, Adapter, market feed, host command, order path, deployment, restart/relogin, signing, or main-branch write.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- The proposed contract (notify on observable diagnostic changes, without accepting stale snapshots) remains pending review. After review, a separate change may update runtime behavior and invert/replace baseline assertions.
