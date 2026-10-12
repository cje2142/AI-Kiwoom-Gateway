# Stale Bundle Subscriber Notification Baseline — 2026-10-12

## Purpose
Characterize the current synthetic runtime behavior for Issue #4 before a notification contract is approved. This checkpoint is not approval to change runtime behavior.

## Test coverage added
- `08_Tests/integration/test_stale_bundle_subscriber_contract.py`
- Eight parametrized cases (2 assets × 2 stale gate actions × 2 stale-order conditions): market `PROGRAM_FLOW` / sector `SECTOR_INDEX`; stale `ACCEPT` / stale `BLOCK`; older source timestamp with higher sequence / equal timestamp with decreasing sequence.
- Each case subscribes through `SnapshotHub.subscribe()`, establishes an accepted snapshot, drains its initial bundle notification, and then submits a stale event.
- Assertions preserve the accepted snapshot, keep `snapshot_generation` unchanged, observe updated diagnostics/`generation`, and characterize subscriber notification behavior.
- `.github/workflows/stale-bundle-subscriber-contract.yml` runs this test file on Ubuntu/Python 3.12 with `contents: read`.

## Expected baseline behavior being characterized
- Stale `ACCEPT`: diagnostics and `generation` change, accepted snapshot and `snapshot_generation` remain unchanged, and no bundle notification is emitted.
- Stale `BLOCK`: diagnostics and `generation` change, accepted snapshot and `snapshot_generation` remain unchanged, and a bundle notification is emitted.
- This test intentionally captures the current asymmetry. It does not assert that the asymmetry is the desired final contract.

## Validation result
- The original four-case baseline passed in GitHub Actions run [#38194358749](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38194358749): `4 passed in 0.03s` (Ubuntu/Python 3.12).
- The expanded eight-case matrix passed in run [#38194443488](https://github.com/cje2142/AI-Kiwoom-Gateway/actions/runs/38194443488): `8 passed in 0.06s` (Ubuntu/Python 3.12).
- These are targeted CI results only; the Windows full suite has not yet been run on this branch.
- GitHub emitted an informational Node.js 20 deprecation warning for upstream `actions/checkout@v4` and `actions/setup-python@v5`; the job succeeded.

## Safety and decision boundary
- No runtime source changed.
- Synthetic events only; no live Gateway, Adapter, market feed, host command, order path, deployment, restart/relogin, signing, or main-branch write.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- The proposed contract (notify on observable diagnostic changes, without accepting stale snapshots) remains pending review. After review, a separate change may update runtime behavior and invert/replace baseline assertions.
