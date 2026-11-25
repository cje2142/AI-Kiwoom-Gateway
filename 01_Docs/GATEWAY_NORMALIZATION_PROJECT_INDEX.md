# Gateway project source-of-truth index

Date: 2026-11-11 (KST)
Status: ACTIVE NAVIGATION / NO RUNTIME AUTHORIZATION
Repository: cje2142/AI-Kiwoom-Gateway

## Current project objective

The active immediate objective is the **Minimum Operational Integrated Gateway** defined in the current working plan below. The goal is one Gateway product with three intentionally isolated existing processes: OpenAPI+ Adapter, REST read-only capture, and Consumer. This index is navigation and precedence metadata; the working plan remains the detailed execution authority for this objective.

## Canonical document entry point

**Current working plan (read this first for the immediate completion objective):**

- [GATEWAY_NORMALIZATION_3_STAGE_EXECUTION_PLAN_2026-11-05.md](GATEWAY_NORMALIZATION_3_STAGE_EXECUTION_PLAN_2026-11-05.md)
- Branch: `docs/gateway-normalization-3-stage-plan-20261105`
- Current plan commit: `e8d22d664efc42f06a5e6ef18c8a1e1bad5303d6`
- Current plan blob: `6cc7f093d7b73f4fcb2b372c42d94f208c8309c0`
- Pull request: [PR #75 — Draft / Open / Unmerged](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/75)
- [Direct plan link](https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/gateway-normalization-3-stage-plan-20261105/01_Docs/GATEWAY_NORMALIZATION_3_STAGE_EXECUTION_PLAN_2026-11-05.md)

This branch is intentionally not Main. The document is an active working plan on a Draft PR, not a merged Main policy. Do not describe it as merged or as Main's default-branch content.

## Authority and precedence

Apply the following order when reading the project:

1. Approved repository safety rules, frozen contracts, ownership boundaries, and operation-specific approvals.
2. Latest `PROJECT_OPERATING_GUIDE.md` on Main for common work process; it supplements and does not override Gateway-specific controls.
3. [Gateway Operating Model](10_Ops/architecture/GATEWAY_OPERATING_MODEL.md) and [Shared Gateway Runtime Policy](01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md) for ownership and shared runtime boundaries.
4. The current working plan linked above for the immediate minimum integrated Gateway objective and its N0–N6 work order.
5. Issues and PRs referenced below as evidence/history for their exact scopes only.
6. Older checkpoints, handoffs, and superseded plans are historical unless the current plan explicitly reuses them.

No plan, issue comment, PR description, test result, or static source review independently authorizes a live OAuth/provider request, capture, Consumer HTTP probe, database/config/cursor change, process lifecycle action, deployment, merge, or order operation.

## Related records and what each one controls

| Record | Scope / correct use | Current interpretation |
|---|---|---|
| [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22) | Canonical REST capture, evidence provenance, Gate A–E, BWU-17/18/19/20 history | Reuse the latest evidence and existing acceptance checklist; do not create duplicate checklists or reuse historical captures as new current input |
| [Issue #82](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/82) | Source-Time and 300-second freshness semantics | Deferred from this minimum objective; fail-closed remains, 300 seconds unchanged, no `received_at` substitution |
| [Issue #23](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/23) | Futures history continuation / opt50011 and opt50029 | Separate workstream; not a blocker for minimum integrated Gateway |
| [PR #75](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/75) | Working-plan document branch | Draft/Open/Unmerged; plan only, not implementation approval |
| [PR #76](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/76) | Consumer reconnect start-argument and PYTHONPATH parity | Reuse exact tested candidate; no duplicate patch or unchanged test rerun. Candidate is still Draft/Open/Unmerged |
| [PR #77](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/77) | Isolated Consumer OpenAPI bridge opt-out for BWU-19 | Separate candidate; only required for that isolated acceptance; not a default behavior change |
| [PR #78](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/78) | RawCapture market metadata propagation | Separate candidate; do not bundle unless a concrete minimum-path failure proves it necessary |
| [PR #80](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/80) | Snapshot component timestamp schema alignment | Separate candidate; no runtime freshness-policy change; not automatic scope |
| [PR #67](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67) | Existing BWU-17 capture harness/window and historical capture record | Separate capture evidence. Does not authorize reuse as a new capture or Consumer acceptance |

## Latest confirmed execution-plan checkpoint

The working plan's latest recorded checkpoint is the GitHub-only N2-D/N2-E reconciliation dated 2026-11-11:

- N0 architecture/scope lock: PASS.
- N1 Consumer start/reconnect parity: reuse existing PR #76 exact tested candidate; Draft/Open/Unmerged and not applied to Main.
- N2-A/B: static retention, poller, writer and reader contract review COMPLETE.
- N2-C: exact shared DB path approved: `runtime_data/market_capture/market_raw.sqlite3`; parameter decisions are `start_after_sequence=0` (only for a separately verified new/empty DB), `max_age_sec=300`, and `poll_sec=1.0`.
- N2-D: static writer/reader path and argument compatibility PASS; no operational configuration or DB was changed.
- N2-E: BLOCKED / NOT EXECUTED. The physical new/empty DB condition and runtime proof that Writer `--db` and Consumer `database_relative_path` resolve to the same file remain unverified. Operator-provided local preflight found the local `ops_config_v0.1.json` (1886 bytes; LastWriteTimeUtc 2026-10-14 08:04) parses successfully but its `consumer` object has no `market_capture` property. GitHub Main blob `b285cd9077bd4435a627eb8cdad07ad77c58c061` does contain that object with `enabled=false`, empty DB path, null max-age/cursor, and poll 1.0. Root cause of the blank PowerShell object is confirmed as local/Main config drift; the local file was not modified or synchronized.
- N3 current-input evidence chain: BLOCKED; the recorded BWU-17 one-shot window elapsed without required day-of evidence; no current operation-specific authorization/provenance packet exists.
- N4 bounded isolated Consumer delivery acceptance (BWU-19): BLOCKED / NOT RUN.
- N5 integrated same-window Adapter + REST persistence + Consumer delivery acceptance: NOT PROVEN.
- N6 completion record: NOT STARTED.

**Immediate next step:** resolve the local/Main config drift only in a separately authorized local-file synchronization task; do not overwrite the local file implicitly. After that, N2-E still requires separately permitted physical new/empty DB verification and actual Writer `--db` versus Consumer resolved-path evidence. DB access/inspection remains prohibited under the current boundary. Do not enable Market Capture, run capture, make OAuth/provider/API/TR calls, access Consumer HTTP, or control processes without their own exact authorization. Until then keep Main's canonical config unchanged and Market Capture default-OFF.

Canonical records: [N2-E blocker, Issue #22 comment #6772336319](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6772336319); [local/Main config drift, Issue #22 comment #6773613789](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6773613789).

## Main / plan branch distinction

At the time this index was written:

- Main HEAD: `eb45cc59485a76607a383d8f36345c63a0f6871b`.
- Previous plan base: `8f06d39a14a193ab9265caaa127bddc88b7a1715`.
- Main is exactly one commit ahead of that base; the additional commit deploys the common Objective Lock / Scope Lock guide and README pointer.
- The plan branch remains based on the earlier plan history; no merge or rebase is performed here.
- PR #75 remains Draft/Open/Unmerged.
- Do not update Main, retarget or merge existing PRs, or rewrite branch history as part of this documentation index.

## Frozen safety rules

- GitHub Actions prohibited.
- No direct Main edits, PR merges/retargets, deployments, branch cleanup, or force pushes.
- No local work for this documentation task.
- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, manual OpenAPI+ login, one shared Adapter/OCX owner, localhost-only transport.
- No live Provider/OAuth/API/TR request, production capture, Consumer HTTP probe, DB/config/cursor mutation, process/service/scheduler lifecycle, or order/account/transaction action without its exact separate authorization.
- Existing raw DBs, credentials, local worktrees, logs, and evidence are not to be inspected or changed through this documentation index.
- Preserve the existing 300-second Source-Time fail-closed rule; `received_at` is never Source-Time.

## Reading sequence for a new chat

1. Read this index.
2. Read the current working plan on its named branch.
3. Read the latest relevant Issue #22 checkpoint for N2/N3 evidence; use Issue #82 or #23 only if their separate scope becomes active.
4. Inspect only the PR whose exact work item is being considered.
5. Before any operation, verify its exact operation-specific authorization and all prerequisites.

This index improves GitHub discoverability. It does not promote the working plan to Main, change project policy, or grant runtime authorization.

## 2026-11-12 execution checkpoint

The latest local evidence is recorded in [Issue #22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6810490664) and the detailed active plan checkpoint.

- Approval A: canonical operational SQLite DB created and verified new/empty (schema v0.1, integrity OK, Raw/session rows 0).
- Approval B: only the three approved local config values were promoted with exact original backup preserved; poll 1.0 and enabled=false remain.
- N2-A/B/C/D and DB/config preparation: PASS. N2-E live Writer/Consumer same-physical-file binding: NOT PROVEN.
- N3: BLOCKED; the one-time 2026-11-11 BWU-17 window is expired. Historical six-record capture is exact-run evidence only; Source-Time was MISSING in all six rows. Exact-run BWU-18 verdict not recorded.
- N4/BWU-19: NOT RUN; N5: NOT PROVEN; N6: NOT STARTED.
- PR #75 and #76 remain Draft/Open/Unmerged. Main unchanged. No Actions or runtime operation.
- Continue with read-only existing-process evidence for N2-E only if separately authorized; do not start/restart processes. New capture/Consumer HTTP/process lifecycle needs exact operation-specific authorization.

## 2026-11-12 N2-E live process follow-up

Latest read-only Windows process evidence is recorded in [Issue #22 comment #6810707225](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6810707225) and the active execution plan.

- PID 3040 is identified as a Consumer API-related runner, but uses Python 3.12 rather than the expected 3.13.15.
- No Writer script, `--db`, `--market-capture-db`, or approved DB path reference was observed in that process.
- PID 1912 is the existing OpenAPI+ Adapter; its presence does not establish REST Writer/Consumer linkage.
- N2-E remains **NOT PROVEN**: no live same-physical-file Writer/Consumer binding evidence. Keep `consumer.market_capture.enabled=false`.
- No process lifecycle, HTTP, OAuth, REST, or DB connection occurred. Main and PR lifecycle remain untouched; no Actions.

## 2026-11-12 N2-E source diagnosis refinement

The latest read-only GitHub source review is recorded in [Issue #22 comment #6810901816](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6810901816) and the active execution plan.

- `Get-PythonExecutable` resolves `Get-Command python` without a version pin; PID 3040's Python 3.12 path is consistent with PATH selection, but launch-time PATH and exact launcher remain unverified.
- `start_gateway.ps1` forwards Market Capture arguments only when `consumer.market_capture.enabled=true`. The approved local config deliberately retains `false`, so the missing DB argument is expected on this start path; it is not proof of a config-load defect.
- Main `restart_consumer.ps1` lacks the optional forwarding/PYTHONPATH parity; PR #76 contains the correction but remains Draft/Open/Unmerged.
- Without `--market-capture-db`, `run_consumer_api.py` does not create the optional REST poller.
- Therefore the optional poller is currently inactive and no Writer-to-shared-DB-to-Consumer integration is proven. N2-E remains NOT PROVEN; keep the opt-in OFF.
- Approval C is still pending and authorizes only the proposed read-only local diagnosis if explicitly approved.

This section refines earlier 2026-11-11 notes about missing Market Capture config fields; those are historical observations from the pre-Approval-B local config.

## 2026-11-12 Approval C disposition

Operator approval C is recorded in [Issue #22 comment #6810982463](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6810982463): **APPROVED / NOT EXECUTED** because Remote Desktop Commander reports the Windows device offline (last seen approximately 688 hours ago). No alternate execution path or runtime action was used. N2-E remains NOT PROVEN; Market Capture stays disabled. Resume only the approved read-only local diagnosis when the device is online or sanitized PowerShell output is supplied.

## 2026-11-12 Approval C — local read-only diagnosis (partial)

Latest operator transcript and limits are recorded in [Issue #22 comment #6811072900](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811072900) and the active execution plan.

- PID 3040 runs repository-local `run_consumer_api.py` under Python 3.12.10; PID record matches and an Ops log records `consumer started pid=3040` via `start_gateway`. Parent process metadata was unavailable.
- Current Ops config was last written about 27m18s after the process launch. It now contains the approved DB path/max-age/cursor/poll values but deliberately retains `enabled=false`; do not assume the existing PID loaded later config.
- Python 3.13.15 exists, but PATH currently resolves Python 3.12.10; helper is version-unpinned.
- Launcher source booleans and file hashes from this diagnostic are indeterminate because an interactive PowerShell expression failed and left `$LauncherFile` null. A corrected local source/hash read is still required.
- Approval C: APPROVED / PARTIALLY EXECUTED. N2-E remains NOT PROVEN. No lifecycle/runtime operation was performed; keep Market Capture OFF.

## 2026-11-12 local source drift warning (Approval C)

Issue #22 comment [#6811130694](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811130694) records local checks suggesting the Market Capture gate/argument code is absent from local `start_gateway.ps1` and local `run_consumer_api.py`, while Ops.Common uses PATH-based Python selection. Exact local source identity remains unverified because the user's SHA-256 loop had a syntax error.

For exact comparison, use read-only `git hash-object --path=<repo-relative-path> -- <repo-relative-path>` against remote Git blob SHA-1 values (not SHA-256):
- Ops.Common `5ad636116b62fe42c047bb65ee9d0fdb541f2560`
- start_gateway `d893c63218ecd51630cbb39309f53653a7a3dbe5`
- run_consumer_api `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`

Do not compare/overwrite the local private Ops config; retain approved values and `enabled=false`. No local mutation or runtime operation is authorized. N2-E remains NOT PROVEN.

## 2026-11-12 exact local source identity and branch divergence

See [Issue #22 source/history reconciliation](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811130694) and the active execution plan.

- Local HEAD `090c5c8...` source paths are clean and match their local HEAD blobs.
- `Ops.Common.ps1` matches Main; local `start_gateway.ps1` and `run_consumer_api.py` blobs differ from current Main and lack the Market Capture support in Main.
- GitHub compare local HEAD → Main: **diverged**, merge base `9e54f436...`, Main-only 19 commits, local-only 157 commits.
- This is not a simple behind-Main fast-forward and not uncommitted source drift. Do not merge/rebase/reset/checkout/overwrite or cherry-pick until local branch/upstream/ref intent is confirmed.
- Preserve local approved Ops config modification and backup. N2-E remains NOT PROVEN; Market Capture remains OFF.

## 2026-11-12 local checkout and preservation status

See [Issue #22 comment #6811395201](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811395201) and the active plan.

- Current local branch: `tooling/safe-offline-local-validation-20261014`, HEAD `090c5c8...`.
- Live GitHub upstream tooling branch is at `453490fe...`, 3 commits ahead of local HEAD; local cached tracking ref output was stale by one commit compared with its reported `behind 2`.
- Local `main` is `1a0bf83...`, 32 commits behind current `origin/main` `eb45cc5...`.
- Worktree has 2 tracked modifications, numerous untracked evidence/build/run/backup paths and multiple linked worktrees. Preserve all.
- No fetch/ref refresh, branch switch, reset/clean/stash, worktree action, merge/rebase/cherry-pick, overwrite, Main write, or PR merge.
- Next: inspect only the exact 3 upstream tooling commits and relevant source diffs before proposing a non-destructive candidate.
- N2-E remains NOT PROVEN; Market Capture remains OFF.

## Main-only Market Capture implementation provenance (2026-11-12)

See [Issue #22 source commit record](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811426365) and [timestamp correction](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6811440190).

- Main commit `0925c64...` (2026-10-20 01:56 KST) introduced Consumer's read-only SQLite market capture poller/ingestor and CLI args.
- Main commit `a4ec8aa...` (2026-10-20 22:17 KST) introduced disabled-by-default config and conditional Market Capture args in `start_gateway.ps1`.
- Neither commit is in the current local tooling HEAD `090c5c8...`. The 3 later commits on its live remote tooling branch do not contain those source changes.
- Diagnosis: local branch generation predates the required Market Capture implementation; it is not uncommitted source drift. Preserve local modifications, untracked artifacts and linked worktrees.
- Do not merge histories or overwrite. N2-E remains NOT PROVEN; Market Capture remains OFF and no runtime action is authorized by this source review.
