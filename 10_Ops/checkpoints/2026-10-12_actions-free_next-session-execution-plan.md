# Actions-Free Next Session Execution Plan — 2026-10-12

## Status
This checkpoint is planning and static review only. It does not assert tests passed or CI is green.

## Completed during this pass
- Re-read the existing cross-repository diff triage checkpoint from the backup branch.
- Reviewed the current known AI-Market-Master workflow and screenshot bridge test.
- Confirmed that the workflow file currently inspected has explicit steps for the screenshot candidate adapter and CSV adapter, but not an explicit step for `Research/test_hts_screenshot_snapshot_bridge_v1.py`.
- Saved a separate detailed coverage-audit report on the AI-Market-Master backup branch and verified it by fetching it back.
- No Actions started, no tests executed, no active PR source/workflow edits.

## Exact next actions

### A. AI-Market-Master
1. On Windows, from the AI-Market-Master repository root, run:
   `python Research/test_hts_screenshot_snapshot_bridge_v1.py`
2. Capture output and exit code. Expected output is defined by the script, but do not assume it passes.
3. If the test passes, preserve the evidence in a local log or checkpoint. Do not push workflow changes to the active `work/**` branch while quota is exhausted.
4. When Actions are available or an approved runner is configured, add the script to both relevant workflow path filters and add the explicit script invocation.

### B. AI-Kiwoom-Gateway
1. Inspect the two base-only commits of `fix/stale-bundle-subscriber-notifications-2026-10-12` against `test/consumer-generation-asof-contract-2026-10-12`.
2. Review whether the changed integration tests and workflow filters remain consistent with the observable-generation vs accepted-snapshot-generation contract.
3. Do not rebase, merge, or alter the shared Gateway lifecycle owner.
4. Run only isolated local tests after dependencies and working-tree state are confirmed.

### C. AI-Futures-Trading-Master
1. Map each assertion in `08_Tests/test_issue2_issue3_cross_gate_bypass_v0_1.py` to a named safety invariant.
2. Run the relevant test locally in the existing project virtual environment, capture command/output/exit code.
3. Keep Shadow DATA_BLOCKED until independent source provenance and freshness are verified.

## Usage/billing note
GitHub's official documentation currently says included minutes reset at the start of each billing cycle, public repositories using standard hosted runners are free, and private-repository over-quota usage is blocked when no valid payment method is on file. Do not change billing, enable paid usage, or switch runner strategy without explicit user approval. Self-hosted runner billing terms have changed; verify the current account-specific terms before assuming it is a free workaround.

## Safety invariants
- read_only=true
- execution_enabled=false
- orders_authorized=false
- No live orders, signing, publishing, deployment, Gateway restart/relogin, scheduler/ACL changes, automatic rebase/merge, or pushes to active workflow-triggered branches.
