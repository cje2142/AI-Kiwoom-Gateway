# AI-Kiwoom-Gateway Continuation Handoff — 2026-10-18

## 0. Purpose
Use this note to continue in a new ChatGPT conversation without losing state, decisions, validation evidence, or work method. This handoff is not permission to merge further PRs, change runtime behavior, deploy, or collect live data.

**Verified main HEAD:** `e540964c000f63c71896eb77881d573ab5317050`
**Main tree:** `dfe739e18f3d6b0db1441926fcb36c7e88c5296b`
**SafeOffline validator:** 100% complete for implementation, offline verification, report generation and documentation closeout.
**Next engineering task:** Issue #4, stale market/sector diagnostic bundle notifications.

## 1. Project goals and fixed safety boundaries
- AI-Kiwoom-Gateway supplies read-only Kiwoom data to downstream systems.
- Preserve `mode=READ_ONLY`, `auto_start=false`, `execution_enabled=false`, `orders_authorized=false`, and localhost-only Adapter/Consumer bindings.
- GitHub Actions are not to be used; prior work recorded exhausted quota. Keep Actions unused.
- Do not start/restart Gateway, Adapter, or Consumer; do not log into Kiwoom, instantiate/subscribe OCX, replace/deploy DLLs, capture live data, call trading/account/order endpoints, or place orders unless the user separately and explicitly authorizes the exact operation.
- Issue #9 live acceptance requires exact approved stock symbol(s) and a validation/deployment window. Never infer that `005930` is authorized.
- Preserve local modified files, untracked paths, validation outputs, backups and binaries. Never run `git clean`, `git reset --hard`, broad deletion, blind stash or overwrite.
- Keep source-level observations, proposals, user-run local results, hosted CI results and live-runtime evidence distinct.

## 2. Current main and recent merged work
Current main HEAD: `e540964c000f63c71896eb77881d573ab5317050`; tree `dfe739e18f3d6b0db1441926fcb36c7e88c5296b`; parent `40dc236f4ab931bb54a3f4c28d7f9dba288b17c9`.

### PR #16 — stock opt-in prerequisites and SafeOffline validator (merged)
- https://github.com/cje2142/AI-Kiwoom-Gateway/pull/16
- Tested candidate `3b999f69afe88f50685c07087da5138f8b8daa08`; code-delivery squash merge checkpoint `4fa7be5ba623c63dbc80773ba953090573d82a6d`; matching tested tree `7b701597bdf1b4e307e58750fe6818623d88660d`.
- Defaults `adapter.stock_symbols` to an empty array; launcher validates explicit symbol opt-in; runtime execution/orders remain disabled.
- Exact-head user-run Windows SafeOffline result: PASS / exit 0; 27 stock launcher tests, 5 focused regressions, 413 full Python tests, isolated Adapter win-x86 publish and structural self-test passed. One non-blocking Starlette/httpx deprecation warning.
- This is local Windows evidence, not Actions/hosted CI and not live OCX proof.

### PR #17 — SafeOffline guide refresh (merged)
- https://github.com/cje2142/AI-Kiwoom-Gateway/pull/17
- Updated `10_Ops/SAFE_OFFLINE_LOCAL_VALIDATION.md` with exact tested candidate evidence.

### PR #18 — documentation wording correction (merged with user approval)
- https://github.com/cje2142/AI-Kiwoom-Gateway/pull/18
- Squash merge/current main: `e540964c000f63c71896eb77881d573ab5317050`.
- One-line docs-only change. Clarifies that `4fa7be5...` is the PR #16 code-delivery checkpoint, not the current main after later docs PRs.
- Main file contents were re-fetched and confirmed.

### PR #10 — historical SafeOffline runner integration record
- https://github.com/cje2142/AI-Kiwoom-Gateway/pull/10
- Completed validator progress record: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/10#issuecomment-6245888036

## 3. One-click SafeOffline validator — 100% complete
Completion covers tool implementation, offline execution validation, report creation, safety documentation, and docs closeout. It does not include the separate live stock-ingestion acceptance gate.

Files:
- `10_Ops/scripts/validate_local.ps1`
- `10_Ops/scripts/run_safe_offline_validation.cmd`
- `10_Ops/SAFE_OFFLINE_LOCAL_VALIDATION.md`

Usage from an isolated non-main checkout:
```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_local.ps1 -Profile SafeOffline
```
Or double-click `10_Ops\scripts\run_safe_offline_validation.cmd`.

Runner behaviors verified from source:
- Fails closed on non-Windows, missing Git/Python/config and unsafe read-only configuration.
- Blocks direct execution on main/master, detached HEAD, tracked/staged modifications.
- Lists untracked paths and preserves them; does not stage, commit, push, reset, clean, stash, delete backups or modify tracked project files.
- Creates a unique timestamp+GUID run folder in git-ignored `runtime_data\validation\local-runner\` with per-command logs, `results.json`, `summary.md`, isolated Adapter output.
- Checks safety invariants, stock opt-in static contract, both `git diff --check` variants, stock launcher behavior tests, focused regression, full `08_Tests` suite, isolated win-x86 Adapter publish and structural self-test.
- Structural self-test must report `ocx_instantiated=false`; it is not a live OCX test.
- Exit codes: 0 = all executed checks passed; 1 = executed check failed; 2 = preflight blocked.

### Latest exact-head SafeOffline evidence
User ran the runner on PR #19 candidate `b92c158b40d625c8b89813d7212cd0f67b90c295` in isolated worktree `D:\chatgpr\AI-Kiwoom-Gateway-stale-subscriber-verify-20261018`.
- Overall PASS / exit code 0.
- `git_diff_check`, `git_cached_diff_check`: PASS.
- Stock launcher tests: 27 passed.
- Focused stock regression tests: 5 passed.
- Full Python suite: 417 passed, including PR #19's four parametrized characterization cases.
- Isolated Adapter win-x86 publish: PASS.
- Structural self-test: PASS; `execution_enabled=false`, `localhost_only=true`, `entrypoint_sta=true`, `ocx_instantiated=false`, stock/futures registries and buffers checked true.
- One non-blocking Starlette/httpx deprecation warning.
- Summary: `D:\chatgpr\AI-Kiwoom-Gateway-stale-subscriber-verify-20261018\runtime_data\validation\local-runner\20261018_134317_408_6cae60a0b0a440a69674245d3167fe93\summary.md`.
- Results: same folder, `results.json`.
- This is user-run local evidence, not Actions/hosted CI, and not live OCX proof.

### Preserve the user's local state
The user's original `D:\chatgpr\AI-Kiwoom-Gateway` checkout was on `tooling/safe-offline-local-validation-20261014`, reported two commits behind its upstream, with a modified tracked SafeOffline guide and numerous untracked validation directories, diagnostic scripts, backups, binary copies and preservation folders. Preserve all of these. Validation correctly used a separate clean worktree `D:\chatgpr\AI-Kiwoom-Gateway-stale-subscriber-verify-20261018`. Its local branch is `verify/stale-subscriber-main-baseline-20261018`, tracking `origin/test/stale-subscriber-main-baseline-20261018`.

## 4. PR #19 — passing characterization test, not merged
- https://github.com/cje2142/AI-Kiwoom-Gateway/pull/19
- State: open, ready for review, mergeable, unmerged.
- Head `b92c158b40d625c8b89813d7212cd0f67b90c295`; created against older main `40dc236f4ab931bb54a3f4c28d7f9dba288b17c9`. Current main is now one commit ahead due to PR #18; before any merge, recheck compare/base and update branch if appropriate.
- One test-only file added: `08_Tests/integration/test_stale_subscriber_main_baseline.py` (+134 lines); no runtime/config/source changes.
- Covers market `PROGRAM_FLOW` and sector `SECTOR_INDEX`, each with stale ACCEPT and stale BLOCK; verifies the observed notification asymmetry, diagnostic generation update, accepted snapshot retention and unchanged snapshot_generation.
- Exact-head full SafeOffline run passed 417 tests. Do not mistake that for approval of the current behavior as desired public contract.

## 5. Issue #4 — next primary engineering task
- https://github.com/cje2142/AI-Kiwoom-Gateway/issues/4
- Still open; defines Consumer diagnostic bundle notifications for stale market/sector observations.
- Source review: `ingest_event()` advances `generation` and replaces latest-observed quality before BLOCK and staleness checks. Stale BLOCK publishes diagnostic bundle; stale non-BLOCK returns at time/sequence guard before publishing. As a result, direct bundle reads show updated diagnostic quality/generation while subscribers can miss a changed state for stale non-BLOCK.
- Accepted snapshot and `snapshot_generation` must stay unchanged for stale events.

Contract recommendation already recorded on Issue #4, but it remains a proposal, not approved API behavior:
1. `generation` represents observable bundle/diagnostic state changes.
2. `snapshot_generation` represents committed accepted snapshot revisions.
3. When a stale observation changes observable diagnostics, publish the updated diagnostic bundle for stale ACCEPT and stale BLOCK; notification does not mean event acceptance.
4. Keep latest-observed provenance separate from accepted-snapshot provenance.
5. Keep v0.1 bundle explicitly best-effort/non-atomic; do not claim a shared as-of watermark.
6. Preserve read-only/execution safety invariants.

Next implementation sequence: (a) establish/record explicit user contract approval; (b) create a clean branch from latest main `e540964c000f63c71896eb77881d573ab5317050`, not from PR #19's old base; (c) keep/expand the four synthetic cases to require subscriber notifications for both stale gates and both event types while snapshot and snapshot_generation stay unchanged; (d) make the minimum runtime change; (e) execute focused tests and full SafeOffline on exact candidate HEAD; (f) record exact SHA, diff files and report paths; (g) submit a separate PR and wait for explicit merge approval.

## 6. Issue #9 — live stock acceptance gate remains open
- https://github.com/cje2142/AI-Kiwoom-Gateway/issues/9
- Code/config/launcher and offline stock opt-in coverage are delivered. Default symbols array is empty.
- Actual OCX → Adapter → Consumer live event sequence/freshness is UNVERIFIED.
- Before any live run, separately obtain explicit approval specifying exact symbol(s) and validation/deployment window. Re-read current branch/worktree state; verify SHA-256 of operational DLL, candidate DLL and named original backup; record Adapter/Consumer processes, args, health and registrations; then only execute the authorized action.
- Acceptance requires exact approved symbols registered, event sequence/timestamps advancing, Consumer quality/history advancing, bundle/snapshot generation following the agreed contract, and all safety flags unchanged.
- Any missing evidence, failed registration, unexpected symbol, stopped sequence, safety change or hash mismatch is STOP. No retry via restart or file change without new approval.
- No live activity has been performed.

## 7. Issue #11 — governance recovery process safeguard
- https://github.com/cje2142/AI-Kiwoom-Gateway/issues/11
- Process safeguards only; no Gateway source/runtime/config/scheduler/ACL/service change requested.
- Incident involved a failed 404 fetch followed by a zero-byte write in a separate Governance project. Require fail-closed control flow, verify downloaded bytes/hash before writing, stop immediately after any error, and never treat manually typed PASS as evidence. Keep Gateway read-only during cross-project Governance work.

## 8. Other historical Draft PRs #1–#7
These PRs are stacked on old/non-main branch refs and concern Consumer bundle interleaving/generation/as-of semantics. Do not merge blindly. Reuse only reviewed ideas and rebuild future work from the latest main. Do not run GitHub Actions.

## 9. Recommended next task order
1. In the new conversation, reread main, PR #19 and Issues #4/#9 before changing anything.
2. Resolve the explicit contract decision for Issue #4; do not assume the existing recommendation is approved.
3. Build a minimal non-main branch from current main; preserve PR #19 as characterization evidence until intentionally superseded.
4. Add/update tests before runtime modification where practical; implement the smallest justified change.
5. Run focused tests, full Python suite and SafeOffline from an isolated worktree on the exact candidate commit; no Actions.
6. Record exact SHA, diff summary, validation results and report paths in PR/Issue.
7. Review PR and wait for explicit user merge approval; after any merge, verify remote main SHA/tree and fetched file contents.
8. Only consider live acceptance after the separate symbol/window authorization is explicitly recorded.

## 10. User's required work method
- Work in large stages; proceed one stage at a time; record durable progress in GitHub PR/Issue comments.
- Before mutation, inspect current remote refs, PR/Issue status, base/head SHAs, actual local branch/worktree state, diffs and preservation artifacts.
- Minimal scope only; no speculative broad refactor.
- Preserve local modifications, untracked files, backups, validation outputs and binaries; never clean/reset/stash/delete or overwrite blindly.
- Distinguish source inspection, proposal, user-run local test evidence, CI evidence and live-runtime evidence.
- After any command error, stop and inspect exact output before fixing only the confirmed cause. Fail closed; never write PASS after a failure.
- Never claim that a test, merge, tool call or verification ran unless confirmed by returned evidence. After merge, reread main and changed files.
- Korean responses, clear concise language; pair uncommon technical English with Korean explanation where useful.
- Give exact local paths and copy/paste PowerShell only when local execution is required; specify expected report/output to paste back.
- No main edits; use separate branch and PR. Merge only with explicit approval.
- Maintain a clear done-definition and state uncertainties; stop when more source investigation will not add value.
- Treat SafeOffline completion and live OCX stock ingestion as separate milestones.

## 11. Current refs quick index
- Main: `e540964c000f63c71896eb77881d573ab5317050`; tree `dfe739e18f3d6b0db1441926fcb36c7e88c5296b`.
- PR #18 merged: `e540964c000f63c71896eb77881d573ab5317050`.
- PR #19 open/ready/unmerged: head `b92c158b40d625c8b89813d7212cd0f67b90c295`; its base is pre-PR18 main, so recheck before further work.
- PR #19 remote branch: `test/stale-subscriber-main-baseline-20261018`.
- Local validation branch/worktree: `verify/stale-subscriber-main-baseline-20261018` at `D:\chatgpr\AI-Kiwoom-Gateway-stale-subscriber-verify-20261018`.
- SafeOffline report folder: `runtime_data\validation\local-runner\20261018_134317_408_6cae60a0b0a440a69674245d3167fe93` inside that worktree.
- Main guide: `10_Ops/SAFE_OFFLINE_LOCAL_VALIDATION.md`.
- Runner: `10_Ops/scripts/validate_local.ps1`.
- Double-click CMD entrypoint: `10_Ops/scripts/run_safe_offline_validation.cmd`.

End of handoff.