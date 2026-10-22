# Issue #22 stock opt-in guard — final local batch handoff (2026-10-23 KST)

## Local repository and branch
- Expected local root: `D:\\chatgpr\\AI-Kiwoom-Gateway` (recorded in project handoffs).
- GitHub repository: `cje2142/AI-Kiwoom-Gateway`
- Isolated branch: `draft/issue22-stock-optin-guard-20261023`
- Latest observed final branch head after validator pin: `c845065ab38fcb583d49e92858204309c137c486`
- Desktop Commander device was offline at last check, so actual local branch/worktree has not been verified. Run the preflight block below first; do not assume local checkout is current.
- The offline validator is pinned to `c845065ab38fcb583d49e92858204309c137c486`. Do not make further branch commits before running it; a mismatch is supposed to BLOCK. If another code/documentation commit becomes necessary, update the validator pin accordingly before local execution.

## Draft changes
- `10_Ops/scripts/issue22_stock_probe_policy.ps1`: pure fail-closed policy helper for one exact 005930 / 0D / 1–60 sec / zero retries probe.
- `08_Tests/unit/ops/test_issue22_stock_probe_policy.py`: offline Windows PowerShell policy harness and static assertions.
- `10_Ops/scripts/shared_gateway_state.ps1`: separately reads `/stocks/realtime/status`, distinguishes stock from futures `RealtimeRegistered`, reports protected checkpoint `CLEAR/ACTIVE/UNKNOWN`, and recommends blocking lifecycle if checkpoint unknown or stock missing; retains the existing shared-state JSON and log side effects.
- `10_Ops/scripts/shared_gateway_guard.ps1`: fail-closed on missing/invalid state/checkpoint.
- `10_Ops/scripts/controlled_gateway_action.ps1`: blocks lifecycle action for active/unknown checkpoint and will not allow a healthy shared Adapter restart/relogin even when operator approval is set.
- `10_Ops/scripts/validate_issue22_stock_guard_offline.ps1`: focused offline validator. It checks branch/head/worktree, unchanged safe config, diff check, new policy tests, existing launcher tests, source markers, pinned main config blob and read-only listener metadata. It does not invoke Adapter/Consumer Ops actions, live 005930 registration, broker REST/WS or the six-request capture.
- Config was not changed. Expected Git blob for main Ops config: `b285cd9077bd4435a627eb8cdad07ad77c58c061`.

## Important limits/risks to test
1. PowerShell and pytest were not run here. No tests have PASS status yet.
2. Validator's expected HEAD must match the actual final branch tip. If the validator is changed to pin a final HEAD, that changes HEAD again; freeze it by creating a last pin-update commit, then update the pin on the validator in that commit only if the pin refers to its parent tip. Better run the preflight first and update the validator to the recorded HEAD through a final one-off update, then re-run only metadata/diff checks; the local full offline batch should be considered BLOCKED on mismatched pin.
3. The policy helper models the gate but is not wired to start a live probe. The live probe is not authorized by this code.
4. The generic canonical restart path may stop both Consumer and Adapter. No lifecycle action is permitted until downstream/checkpoint/rollback coordination is verified.
5. The shared state script queries local status endpoint read-only and retains state JSON/log writes; confirm side effect compatibility locally.
6. Consumer snapshot 404 remains unresolved. The diagnostics route 404 is a separate runtime/source-version issue. Six-request market REST capture remains separately approved only.

## One-time local PowerShell batch
Paste the block from the assistant response into an elevatedness-appropriate normal PowerShell (admin is not automatically required). This block starts with read-only preflight and will stop unless the exact branch and expected HEAD are present, so do not edit files or switch branches within the same invocation. It then invokes only the dedicated offline validator. It does not create/switch branches or run lifecycle actions.

Do not run if the primary checkout has uncommitted tracked changes or if the branch is not the expected isolated Draft branch. Do not reset, clean, stash, or remove files. If blocked, paste the sanitized preflight summary and we will adjust the batch without mutating the existing checkout.

## Current completion state
- GitHub design and proposed source/tests: committed in an isolated Draft branch.
- Local tests: pending user execution.
- Runtime/stock probe: BLOCKED.
- Market capture: separately BLOCKED pending explicit approval.
- Issue #22 remains open, PR #34 remains Draft/open/unmerged. No main edits, merges or GitHub Actions.
