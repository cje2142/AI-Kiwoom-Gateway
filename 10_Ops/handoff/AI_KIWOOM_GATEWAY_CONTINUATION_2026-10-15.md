# AI-Kiwoom-Gateway — 새 채팅 인계 노트
작성 기준: 2026-10-15 (KST)
저장소: https://github.com/cje2142/AI-Kiwoom-Gateway

## 현재 PR 스택
- PR #10: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/10 — Draft/Open/Unmerged. Branch `tooling/safe-offline-local-validation-20261014`, HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`; base `test/stock-ingestion-runtime-20261013` @ `0e5547dee22364f24a589f7e2a7f127bb2679b49`. Files: adapter csproj, stock launcher tests, SafeOffline docs, cmd wrapper, validate_local.ps1.
- PR #12: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/12 — Draft/Open/Unmerged. Branch `fix/safeoffline-pythonpath-restore-20261015`, HEAD `5883c183878f36409a7aa1a304a916ea04b150e1`; base #10 branch at `090c5c8...`. File `10_Ops/scripts/validate_local.ps1`; scopes PYTHONPATH to child command and restores previous state.
- PR #13: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/13 — Draft/Open/Unmerged. Branch `fix/safeoffline-clean-checkout-foundation-test-20261015`, HEAD `cbd8be5445ac69824673cf4619e5b71d9b1ef806`; base #12 at `5883c...`. File `08_Tests/unit/ops/test_ops_foundation.py`.
- Latest GitHub read confirmed all three Open, Draft, Unmerged, mergeable. Never Ready/merge without explicit approval.

## Test evidence
- PR #10 exact-head local SafeOffline result FAIL, exit 1; 408 passed / 1 failed. Sole failure: foundation test expected a Git-ignored prebuilt Adapter EXE in normal bin path on clean checkout. Isolated x86 publish and structural self-test passed. Record: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/10#issuecomment-6187985873
- PR #13 exact-head isolated SafeOffline PASS: foundation 5 passed, launcher 23 passed, focused regression 5 passed, full suite 409 passed; isolated win-x86 publish and structural self-test passed. Non-blocking Starlette/httpx deprecation warning. Record: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/13#issuecomment-6187338464
- Do not describe PR #13 descendant-tree pass as exact-head pass for #10 or #12. Commit status `statuses: []` is not a PASS. GitHub Actions usage is exhausted; do not start Actions.

## Local checkout and pending edit
Primary checkout: `D:\chatgpr\AI-Kiwoom-Gateway`, branch `tooling/safe-offline-local-validation-20261014`, HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`.
One tracked local-only uncommitted edit: `10_Ops/SAFE_OFFLINE_LOCAL_VALIDATION.md` (one-line replacement; 1 insertion, 1 deletion). Corrects stale text saying a fresh clone's launcher test remains NOT_VERIFIED until separately reviewed/committed. New text accurately says the test is tracked/run when present, and NOT_VERIFIED only if absent. `git diff --check` passed; `git diff --name-only` showed only this doc; tracked test confirmed. Not committed or pushed.
Latest worktree status also contains untracked validation outputs, logs, backups, and preservation dirs. Preserve all; do not clean/reset/stash/delete/move/overwrite. Items include `05_Adapters/kiwoom_openapi_windows/_validation/`, several `09_Validation/*` dirs/logs, two `.bak` files under `10_Ops/scripts`, `AI-Kiwoom-Gateway-PR6-Validation*`, `AI-Kiwoom-Gateway-local-preserve-20261013/`, `AI.Kiwoom.OpenApi.WindowsAdapter.dll.pre-route-fix-20261014.bak`, `_backups/`, `_validation/`.
Worktrees include primary checkout, `D:/chatgpr/AI-Kiwoom-Gateway-foundation-test-20261015` at #13 head, `D:/chatgpr/AI-Kiwoom-Gateway-pythonpath-fix-test-20261015` at #12 head, and `D:\chatgpr\AI-Kiwoom-Gateway-pr10-validation-20261015` at #10 head/local-only branch. Two legacy PR6 worktrees have prunable entries with missing gitdirs. Never prune without approval.

## Hard safety / operating rules
- Do not terminate Adapter PID 21664.
- Do not start/restart Gateway, Adapter, Consumer; no Kiwoom login, OCX instantiation, live/realtime subscriptions, live REST capture, deployment, or orders.
- Keep `mode=READ_ONLY`, `auto_start=false`, `execution_enabled=false`, `orders_authorized=false`, localhost-only. Do not weaken safety gates.
- Never reset/clean/stash/delete/move/overwrite local state or untracked artifacts. No worktree prune without explicit approval.
- User runs local PowerShell commands; assistant cannot claim to have executed them locally. Use narrow read-only checks first.
- PR #10/#12/#13 must remain Draft/open/unmerged until user explicitly authorizes status changes or merge. No commit/push without explicit approval.

## Work method to continue
1. At start of new chat, read this note and verify live PR statuses, head/base SHAs, and newest comments before acting.
2. Separate remote GitHub facts from user-reported local facts. Record checkpoints in PR comments with evidence URLs; do not overstate results.
3. Next decision: whether to commit/push the one-file local doc edit into PR #10. It is not yet remote. If no explicit approval, do read-only review/comment only.
4. If authorized: ask user to rerun `git status --short`, `git diff --check`, `git diff --name-only`; stage only `10_Ops/SAFE_OFFLINE_LOCAL_VALIDATION.md`, never all files. Commit only that file. Check remote branch head before push; no force push; then verify updated PR stack.
5. No GitHub Actions. For validation, use local SafeOffline runner with timestamped isolated outputs; ensure it never starts live services or OCX.
6. Report in Korean, stepwise: what checked, result, evidence link, remaining task, whether local work is needed. No claim of remote reflection until confirmed.

## Key checkpoint links
- #10 exact-head failure: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/10#issuecomment-6187985873
- #10 stack review: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/10#issuecomment-6188070695
- #10 local-doc checkpoint: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/10#issuecomment-6188583056
- #12 stack checkpoint: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/12#issuecomment-6188024417
- #13 SafeOffline PASS: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/13#issuecomment-6187338464
- #13 stack checkpoint (contains a typo in #10 SHA ending; correct SHA ends `5338f`): https://github.com/cje2142/AI-Kiwoom-Gateway/pull/13#issuecomment-6188026430
