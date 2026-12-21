# AI-Kiwoom-Gateway — Handoff Summary (2026-12-21)

> Purpose: continue the Gateway v0.1 G1 work in a new ChatGPT conversation without repeating completed checks or confusing synthetic test evidence with Windows operational evidence.
>
> This record combines GitHub state checked on 2026-12-21 and owner-supplied Windows PowerShell output. It does not claim independent access to the owner PC or production runtime.

## 1. Current objective and project boundary

AI-Kiwoom-Gateway is the shared, read-only market-data gateway foundation for downstream personal research/trading projects. Keep broker-specific OpenAPI+ details behind the Windows adapter and versioned schemas; keep the core portable; preserve source time and receive time separately; require explicit data-quality state and continuity/gap handling.

Execution and order capability remains **disabled and unauthorized**. The present work is about G1 Storage Host ownership and read-only SCM/Activation deployment binding, not order execution or trading strategy.

The intended v0.1 collection profile approved for this acceptance path is **futures-only OPENAPI_FUTURES_READ_ONLY**. Stock subscriptions 005930 / 000660 are not part of this futures-only acceptance gate unless separately approved.

## 2. Current high-level readiness

- Gateway v0.1 production operational readiness is **NOT ESTABLISHED**.
- G1 is **PARTIAL**. The SCM-owned Storage Host lifecycle route is still being developed and the read-only deployment-binding inspector has not yet passed the owner Windows test suite.
- G2 storage-target work is recorded as **PASS** in Issue #229, but this does not mean Gate B identity provenance or cursor bootstrap is approved.
- The later identity comparison / Adapter availability evidence in Issue #229 remains **BLOCKED / UNOBSERVED**: the 2026-12-20 owner report found no matching Adapter process by its name filter, no listener on localhost:18765, and Test-NetConnection failed. This does not prove why the process was absent or exclude differently named processes.
- G3 source attribution, G4 durable checkpoint bootstrap, and G5 production-like read-only acceptance are not established by the latest evidence available here.
- No live Adapter, Consumer, Storage Host service, or DB operation is authorized by this handoff.

Authoritative tracker: [Issue #229 — Gateway v0.1 production operational readiness gates](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229).

## 3. Approved decisions and invariants

1. Canonical Adapter Installation ID is the value already recorded in the current local Adapter IdentityFile. Do not invent/reissue an identity as part of this work.
2. Preserve Raw history and cursor records for all previous Installation IDs. No deletion, reset, rebase, or silent migration of history.
3. This v0.1 acceptance scope is futures-only using OPENAPI_FUTURES_READ_ONLY.
4. A previously owner-approved AdapterSequence baseline was 13128. It is historical evidence only; do not assume it remains the live sequence. Re-read the current status read-only if and when the endpoint is available.
5. Reuse the accepted G2 evidence and the 2026-12-15 backup/restore integrity evidence where the Gate A contract allows. Do not create duplicate evidence bundles or run independent validators unless specifically authorized.
6. Exact Storage DB path, when a separately authorized DB task requires it:
   D:\chatgpr\GatewayStorage\AI-Kiwoom-Gateway\v0.1\storage_raw.sqlite3
   Preserve the exact filename storage_raw.sqlite3 (underscore before sqlite3). This is not an authorization to open, inspect, write, migrate, or bootstrap the DB.

## 4. G1 implementation / PR lineage

The recent G1 PR chain is intentionally Draft/Open/Unmerged:

| PR | Current purpose | Exact branch / head | Status |
|---|---|---|---|
| [#257](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/257) | Standalone Git-only Storage Host candidate inspector | feat/g1-git-only-candidate-inspector-20261221 / ac867e53815462cb7d6eea14fe6218182fef57e0 | Draft |
| [#258](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/258) | Read-only SCM / Activation deployment-binding inspector | feat/g1-deployment-binding-inspector-20261221 / PR metadata head 2e00221b979f97d33c853db162690ba32406a46f | Draft |
| [#259](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/259) | Earlier test-mock-anchor correction attempt | fix/g1-deployment-binding-tests-20261221 / ef2adfbfa6fe36b9c94b17508cf2387a9f978434 | Draft |
| [#260](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/260) | Fix PowerShell tokenizer return shape | fix/g1-tokenizer-array-return-v2-20261221 / cb1ca39ce84ab4a4124eb80f4b6617e33d2ad5c7 | Draft |
| [#261](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/261) | Add/fix isolated tokenizer regression-test helpers | fix/g1-tokenizer-regression-helpers-20261221 / 17d16c24f33b8f4bedcd36f9662030c70110f548 | Draft; owner Windows tests fail |

### PR #260 — production tokenizer correction

The production change in 10_Ops/scripts/inspect_storage_host_deployment_binding.ps1 changes the tokenizer return shape from return-comma list.ToArray() to list.ToArray() so @(Tokenize-CommandLine ...) receives individual string argv tokens, not one nested array object. The exact commit is cb1ca39ce84ab4a4124eb80f4b6617e33d2ad5c7. Owner Windows execution of the PR #260 head still requires confirmation; do not describe PR #260 as Windows-validated.

### PR #261 — present blocker

Current GitHub state checked after the owner transcript:
- PR #261: Open, Draft, Unmerged.
- Base: fix/g1-tokenizer-array-return-v2-20261221 at cb1ca39ce84ab4a4124eb80f4b6617e33d2ad5c7.
- Head branch: fix/g1-tokenizer-regression-helpers-20261221.
- Exact Head: 17d16c24f33b8f4bedcd36f9662030c70110f548.
- Changed path: only 08_Tests/unit/ops/test_inspect_storage_host_deployment_binding.py.
- Current file blob SHA at that check: d6152c4066e1228dbad12888a838ab539ffe71d0.
- Test file contains a duplicate definition of test_production_tokenizer_returns_flat_string_tokens; Python name rebinding means only the last definition is collected.

Do not assume the branch has been fixed since this checkpoint. Re-fetch PR metadata, branch ref, changed files, and file blob before any GitHub write.

## 5. Owner Windows validation — 2026-12-21

Owner supplied a PowerShell transcript for exact PR #261 Head 17d16c24f33b8f4bedcd36f9662030c70110f548.

Observed results:
- git clone, branch fetch, detached checkout, and exact HEAD check: PASS.
- Python 3.13.15 virtual environment creation and pytest installation: PASS.
- py_compile for the test file: PASS.
- pytest --collect-only -q: **20 tests collected in 0.04s**, exit code 0.
- Focused test_exact_all_bindings_accept: FAIL, exit code 1.
- Full test file: **20 failed, 1 warning in 0.71s**, exit code 1.

Actual root causes visible in the transcript:
1. case() searches the production PowerShell source for $gitOutput=@(& powershell.exe, but the production Inspector uses $gitOut=@(& powershell.exe. The assertion start_index >= 0 fails before the Inspector logic executes. All 19 deployment-binding test cases therefore fail at the common test-harness setup point.
2. The tokenizer regression test searches for the literal backslash+n sequence before function One-Arg rather than a real newline boundary, so it raises ValueError: substring not found.
3. Pytest reports PytestConfigWarning: Unknown config option: asyncio_mode under pytest 9.2.0. This warning is not the cause of the 20 failures.

Therefore:
- Python syntax is valid, but the integration test harness is not.
- Collection success is not test success.
- The 20 failures do not demonstrate a defect in the actual SCM/Activation binding decision logic because execution stops before that logic.
- No DIAG_IMAGEPATH, DIAG_TOKEN_COUNT, or per-token diagnostic output was observed.
- Do not claim PASS for PR #261 or G1.

## 6. Next task — one bounded objective

**Repair PR #261's test-only harness, then rerun the same owner Windows tests. Do not broaden scope.**

Before edits:
1. Fetch current PR #261 metadata, branch ref, changed filenames, and the current test-file blob SHA.
2. Confirm PR is still Draft/Open/Unmerged, exact base/head relationship is unchanged, and only the intended test path is changed.
3. Abort if the branch has advanced unexpectedly or the file blob SHA differs from the reviewed version; re-inspect before writing.

Required test-only corrections:
1. Change the test anchor to the exact production variable: $gitOut=@(& powershell.exe.
2. Stub $gitOut, not $gitOutput, and set $gitExit according to git_accept (0 for accepted, nonzero for rejected).
3. Generate actual newline characters in the temporary PowerShell script. In Python source, use the "\n..." escape once; do not use "\\n..." where a real line break is required.
4. Do not prefix the complete production script with a harness before [CmdletBinding()] / param(...). Preserve the PowerShell script's required attribute/parameter placement; inject mocked function definitions only after its parameter block.
5. Retain exactly one tokenizer test definition and all existing deployment-binding test cases.
6. Add sanitized diagnostic output in the synthetic test-script copy around tokenization: synthetic ImagePath, token count, each token, and entrypoint-match count. This must not add verbose output to the production Inspector file itself.
7. Keep the PR limited to the single Python test file. Do not alter the production Inspector in PR #261.

Owner Windows validation order:
1. py -3.13 -m py_compile <test-file>
2. py -3.13 -m pytest --collect-only -q <test-file> — verify expected 20 parametrized test cases are collected.
3. Focused: py -3.13 -m pytest -vv -s "<test-file>::test_exact_all_bindings_accept"
4. Only after focused PASS, run: py -3.13 -m pytest -vv -s <test-file>
5. Capture true pytest summary and exit codes. Do not rely on a manually printed PASS marker.

After a write, fetch the branch ref and file again; verify the new commit SHA, blob SHA, changed-file list and Draft/Open/Unmerged state. Then give the exact new commit and fresh local PowerShell command. Do not run Actions.

## 7. Local paths and validation hygiene

Canonical repository working path from PROJECT_INSTRUCTIONS.md:
D:\chatgpr\AI-Kiwoom-Gateway\

The canonical worktree was reported dirty and behind by three commits in the 2026-12-20 owner evidence. Preserve it: do not pull, checkout, reset, clean, stash, edit or prune it as part of the current test repair.

The 2026-12-21 owner validation output shows:
- checkout used exact Head 17d16c24...
- pytest root path: D:\chatgpr\_validation\pr261-diagnostic-check-20261221\repo
- shell prompt was under D:\chatgpr\_validation\pr261-diagnostic-repair-20261221
- preserve both existing directories; do not delete, reuse, or infer that one replaces the other. Use a fresh unique validation folder for a later run.

## 8. Governance / safety constraints

- No direct changes to main; all code/docs changes go on dedicated branches and remain reviewable.
- No merge, no Draft-to-Ready transition, no retargeting, no GitHub Actions creation or execution.
- Keep PRs #257–#261 Draft/Open/Unmerged unless the owner explicitly changes that instruction.
- No force-push, reset, clean, stash, branch deletion, worktree pruning, backup cleanup, or overwriting an existing validation folder.
- No actual SCM/Activation inspection or mutation; no service install/start/stop/restart; no Adapter/Consumer process lifecycle, login, or endpoint polling.
- No IdentityFile/Activation/ACL/registry mutation or identity reissue.
- No production DB, WAL, SHM, Raw, cursor read/write, migration, backup, bootstrap, reset or rebase as part of PR #261.
- No credentials, tokens, account data, identity IDs, GUIDs, fingerprints, Activation contents or raw command lines in GitHub or chat.
- No real orders, execution, paper/live trading activation, or deployment authorization.
- Synthetic fixtures and temporary files only for this test work.

## 9. Project working method

Follow PROJECT_INSTRUCTIONS.md and PROJECT_OPERATING_GUIDE.md:
- Check current repository/PR/branch/file state before edits.
- Keep one clearly scoped objective per task and minimize changed files.
- Reuse existing evidence and tests; avoid duplicate validators, docs and infrastructure.
- Separate design, source changes, local tests, Windows owner validation, and operational readiness.
- Do not claim a local result without owner output. Do not claim runtime/production readiness from GitHub-only checks.
- If two attempts fail for the same reason, stop repeating the same method and choose a simpler diagnosis/fix.
- Record only: target/commit, actual changes, exact validation and results, blockers, and the next critical action.

## 10. New-chat continuation prompt

Continue cje2142/AI-Kiwoom-Gateway from this handoff and re-check live GitHub state first. The immediate task is **PR #261 test-harness repair only**. Keep the PR Draft/Open/Unmerged; do not touch main, Actions, the production Inspector, SCM/Activation/service state, Adapter/Consumer, DB/WAL/SHM/Raw/Cursor, or trading execution.

The last verified PR #261 Head is 17d16c24f33b8f4bedcd36f9662030c70110f548; last owner Windows run collected 20 tests, then failed all 20 because the harness searched for $gitOutput instead of $gitOut and the tokenizer test used a literal backslash-n boundary. Fix the single Python test file, add sanitized diagnostics only in the synthetic temporary script, then provide fresh Windows validation commands. G1 and production operational readiness remain NOT ESTABLISHED.
