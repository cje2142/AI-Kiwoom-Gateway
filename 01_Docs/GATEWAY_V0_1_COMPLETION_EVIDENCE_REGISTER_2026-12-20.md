# AI-Kiwoom-Gateway v0.1 — Completion & Evidence Register

**Record date:** 2026-12-20 (KST)  
**Status:** CANONICAL CURRENT-STATE INDEX / NOT A RELEASE OR OPERATIONAL APPROVAL  
**Repository:** `cje2142/AI-Kiwoom-Gateway`  
**Primary tracker:** [Issue #229 — production operational readiness gates](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229)

> This register reconciles records. It does not supersede approved architecture, frozen contracts, historical evidence, owner approvals, or gate-specific acceptance. It does not authorize runtime activity, data mutation, service installation, process start/stop, order execution, or release promotion.

---

## 1. Why this register exists

The repository contains multiple generations of handoffs, milestone decisions, design PRs, exact-HEAD test records, operational observations, and local-owner transcripts. They answer different questions and must not be treated as interchangeable evidence.

This register establishes one current index and a strict rule for resolving apparent conflicts:

- Preserve historical comments, PRs, commits, branches, local logs, PID records, worktrees, databases, WAL/SHM files, activation records, identity files, backups, and validation artifacts.
- Do not delete or rewrite historical evidence to make the latest status appear consistent.
- Do not use a newer timestamp alone to supersede a more specific approved decision.
- Do not let a static test PASS imply runtime, service, live data, database, source-epoch, or production acceptance.
- Every evidence item is bound to its repository, path/worktree, commit SHA, environment, operation, date/time, and stated scope.
- If two records disagree, retain both and record: (1) what each actually proves, (2) the exact scope difference, (3) which decision currently governs, and (4) what evidence would resolve the conflict.

## 2. Authority and evidence precedence

Use the following order for current decisions. This is an evidence precedence rule, not permission to rewrite lower-level records.

1. **Approved project contracts and protected rules:** this repository's approved architecture/data contracts, `PROJECT_OPERATING_GUIDE.md`, `10_Ops/architecture/GATEWAY_OPERATING_MODEL.md`, and `01_Docs/SHARED_GATEWAY_RUNTIME_POLICY_v0.1.md`. These govern ownership, safety and immutable behavior.
2. **Current gate decision:** Issue #229's latest reconciled gate status and its specifically referenced owner evidence. Issue #229 is the active G1–G5 tracker.
3. **Exact-HEAD validation evidence:** an owner-run transcript that identifies exact commit, worktree, environment, command, exit code and result. It proves only what that command exercised.
4. **PR implementation and review record:** changed-file lists, exact base/head, patches, review comments, merge status and merge commit.
5. **Historical handoffs/checkpoints:** Issues #86/#87, README history and earlier operational checkpoints. These remain valuable source records, but are not current gate authority unless Issue #229 explicitly adopts a specific item.
6. **Unverified summaries or chat recollections:** discovery hints only; never PASS evidence.

An owner-provided local log is valid evidence for the exact path/worktree/process/file it identifies. Do not transfer that evidence to another worktree, another PID record, another Adapter epoch, another database or another binary.

## 3. Two distinct v0.1 completion targets

These are different milestones and must always be reported separately.

### 3.1 Synthetic / offline read-only integration milestone

**Decision:** ACCEPTED, scope-bounded on 2026-12-06.

- PR #164: stock realtime configuration for 005930 / 000660; one-file config evidence and exact-HEAD Windows offline validation recorded.
- PR #228: selected W1–W5 Storage + Adapter identity synthetic integration; exact HEAD `70ba975097fe347a975ee3c9707db084ab5d0ebb`; 33 focused Windows tests passed, 0 failed, 0 skipped; compileall, diff-check, exact-HEAD and clean isolated worktree evidence recorded.
- This acceptance includes only synthetic/offline integration and configuration readiness.
- It does **not** prove live subscription receipt, live OCX attribution, Storage Host production lifecycle, Gate A, Gate B, live persistence, durable cursor acceptance or production readiness.
- PR #164 and PR #228 remain Draft/Open/Unmerged under the recorded governance; do not infer merge from acceptance.

Primary evidence:
- PR #164 owner validation: [comment #7458698393](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/164#issuecomment-7458698393)
- PR #228 exact-HEAD validation: [comment #7458459637](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/228#issuecomment-7458459637)
- Scope reconciliation: [Issue #229 comment #7458915275](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7458915275)
- Final synthetic milestone record: [Issue #229 comment #7458980839](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7458980839)

### 3.2 Read-only operational readiness / G1–G5

**Current result:** NOT ESTABLISHED.  
**Active tracker:** Issue #229.

| Gate | Current status | What is established | What remains unproven |
|---|---|---|---|
| G1 — Storage Host composition and lifecycle | PARTIAL | Inert composition, Runtime/Store ownership work, SCM lifecycle code and selected unit validation exist in PR chain. | The final intended service/Host composition, config-gated SCM control, exact process identity, service readiness/stop behavior in actual Windows SCM environment, and end-to-end operational approval. |
| G2 — Dedicated Storage target / Gate A | PASS record (target-specific) | A dedicated v0.2 target has owner-reported provisioning, integrity and backup/restore/ACL evidence recorded in Issue #229. | Do not generalize this PASS to another DB/root/volume/identity or infer that Host activation is approved. Reconfirm exact target and evidence references before any open/activation. |
| G3 — Adapter installation and source attribution | BLOCKED | IdentityFile, launcher and Adapter source identity code exists; historical identity comparisons were recorded. | Exact installed x86 executable/OCX vendor attribution, version/hash/signature/build provenance and current Adapter installation/epoch evidence bound to the candidate. |
| G4 — Durable cursor Gate B | BLOCKED | Durable cursor contracts and synthetic tests exist. | Owner-reviewed one-time bootstrap for exact (SourceIdentity/epoch, collector), authoritative persisted Raw coverage and contiguous sequence, atomic Raw+cursor proof, restart/resume evidence in isolated disposable DB. No zero default/reset/rebase. |
| G5 — Read-only operational acceptance | BLOCKED | Synthetic acceptance and selected read-only code paths exist. | Approved live read-only session, actual requested event receipt, source/epoch match, no gaps/overflow, persistence/cursor progression, clean stop and final evidence on one pinned release candidate. |

Do not replace these statuses with a single green/complete label. G2's PASS is target-specific and conditional; it does not clear G1/G3/G4/G5.

## 4. Canonical PR / change lineage

This table records the relevant lineage, not a recommendation to merge every PR.

| PR | Current recorded state | Evidence role | Current interpretation |
|---|---|---|---|
| #164 | Draft / Open / Unmerged | Stock subscription config opt-in (005930, 000660) | Static config acceptance only; no live receipt. |
| #207 | Draft / Open / Unmerged | Durable OpenAPI Futures cursor implementation | Design/implementation evidence; not live Gate B. |
| #210 | Draft / Open / Unmerged | Adapter InstallationId / StreamEpochId / SourceIdentity | Synthetic/source-contract evidence; not installed source attribution. |
| #215 | Draft / Open / Unmerged | Windows Storage Inspector / exclusive DB boundary | Gate A / platform boundary implementation evidence; not production DB approval by itself. |
| #228 | Draft / Open / Unmerged | Selected W1–W5 synthetic integration | Accepted synthetic milestone exact-HEAD evidence only. |
| #230–#233 | Draft / Open / Unmerged | G1 composition, Host ownership, Store Factory capability | Reuse accepted focused evidence as recorded; does not by itself establish service operation. |
| #238 | Draft / Open / Unmerged | Native Job Object/child-process lifecycle research | Historical alternative/research chain; not the current selected service route unless Issue #229 explicitly reopens it. |
| #248 | Draft / Open / Unmerged | Combined G1 rollback/fail-closed guard | Base for the selected SCM service lineage; preserve its explicit fail-closed status. |
| #249 | Draft / Open / Unmerged | SCM-owned Storage Host service implementation | Current G1 candidate lineage; HEAD `499fd3274b69b4a270d84d2e8452a68b7bcb889a`; still not G1 operational PASS. |
| #250 | Closed / Merged | SCM dispatcher-first follow-up | Merged into PR #249 branch history; exact tests prove only selected unit behavior, not Windows SCM lifecycle. Merge commit `1217f29840442b9644a658279b00cc2bb5f16c81`. |
| #251 | Closed / Merged | IdentityFile launcher integration | Merged; historical IdentityFile/Activation comparison evidence remains bounded to the reported local environment. Merge commit `9d85d70de466fcf3a6c89bff72b5e44b2da92660`. |
| #252 | Closed / Merged | Dedicated read-only futures Adapter launcher | Merged into PR #249 branch lineage; this does not establish its live operational use. Merge commit `182b6d633f40c15f5e26cfaa78bca1803a997574`. |
| #253 | Draft / Open / Unmerged — HOLD | Non-destructive legacy PID handoff candidate | Actual PR diff is 40 files / 73 commits because its base is older than the feature branch's intended 3-file base. Do not mark Ready, merge, retarget or rewrite it as part of routine work. |

### PR #253 — explicit scope correction record

- Intended feature delta: base PR #249 HEAD `499fd3274b69b4a270d84d2e8452a68b7bcb889a` → head `ced77a3576a738d059ad58f11aaf24e08776538a`; 11 commits ahead / 0 behind and exactly 3 files.
- PR #253 currently targets `fix/g1-combined-completion-20261208` at `00ff5cdb3bd2aa232914b3b3bbd817694e102106`. GitHub therefore reports 73 commits / 40 files / +4,844/-170.
- This is a PR base/merge-base mismatch, not evidence that the PID Handoff feature delta itself changes 40 files.
- PR #249 itself remains Draft/Open/Unmerged. A three-file follow-on PR based on #249's unmerged HEAD would be stacked/dependent, not independent. Agree the landing/review sequence before creating a replacement.
- Review/operational risk record: [PR #253 comment #7883320849](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/253#issuecomment-7883320849)
- Reconciliation and replacement-PR hold decision: [Issue #229 comment #7883330895](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/229#issuecomment-7883330895)

## 5. PID Handoff exact-HEAD evidence (feature branch only)

Feature branch: `feat/adapter-pid-handoff-v1-20261220`  
Exact HEAD: `ced77a3576a738d059ad58f11aaf24e08776538a`  
Feature base: `499fd3274b69b4a270d84d2e8452a68b7bcb889a`

Owner-provided Windows evidence:
- Focused pytest: 10 passed / 0 failed / 6.18s.
- Python `py_compile`: PASS.
- Windows PowerShell Parser: PASS.
- Base...HEAD `git diff --check`: PASS.
- Changed paths: exactly three.
- Launcher blob: `357c4244d32f3eea9275ae702472040f634545d7`.
- Config blob: `3ed2ea1873dc07a598b8d9b96636903378f0f2bf`.
- Test blob: `e5fb21ec77cfa7ad1638b0276f7d84b7efbe75d0`.
- Validation worktree reported untracked `_pytest_tmp/` and `_validation_logs/`. These are preserved and the worktree is NOT CLEAN.

These checks prove code/static/unit behavior only. They do not authorize Adapter launch or prove binary authenticity, process-wide launch serialization, live listener attribution, composite SourceIdentity/StreamEpochId, LocalService ACL, live callback receipt or cursor readiness.

## 6. Operational risk register

These are requirements or explicit limitations, not authorized automatic code changes.

| ID | Risk | Severity | Gate / disposition |
|---|---|---|---|
| R-01 | Adapter installed binary/OCX authenticity not proven by launcher path/image checks alone | P1 | G3 BLOCKED; pin approved x86 build, file/version/hash/signature and installation attribution. |
| R-02 | Stable SourceInstallationId match is not composite SourceIdentity/StreamEpochId proof | P1 | G3/G4 BLOCKED; exact current epoch must be captured and Gate B re-decided per epoch. |
| R-03 | Failure after Adapter Start-Process may leave a live untracked process | P1 | Runtime HOLD; never blind retry/kill; require read-only reconciliation first. |
| R-04 | No process-wide lock spans preflight→start→owner record | P1 | Require serialized single-operator operation or separately reviewed minimal lock. |
| R-05 | HTTP.sys listener owner PID 4 acceptance does not itself prove URL reservation ownership | P1 | Require exact URL binding attribution or a proven supported configuration. |
| R-06 | Operator write probe does not prove LocalService/runtime identity access | P1 | G1/G2 ACL evidence must be bound to exact runtime identity and paths. |
| R-07 | Archive written before all launch prerequisites; CreateNew collision can block retry | P2 | Preserve existing archive; reconcile, do not delete/overwrite. |
| R-08 | Archive final path exists before hash verification; partial artifact recovery is undefined | P2 | Future fix may use temp+flush+verify+atomic no-overwrite publish, under separate code review. |
| R-09 | Legacy PID JSON lacks exact schema/duplicate-key/provenance checks by itself | P2 | Require exact path-specific owner evidence; do not transfer across worktrees. |
| R-10 | Tests do not cover concurrency, PID 4 spoofing, path/ACL races, partial archive or post-start orphaned process | P2 | Add only if the handoff feature remains in the selected delivery path. |

PR #253 has the full code review detail and remains HOLD. Do not create duplicate issue lists for each item; use the R-IDs in Issue #229 and future reviews.

## 7. Historical / superseded / separate records

Keep these records. Do not treat them as current v0.1 G1–G5 authority.

| Record | Classification | How to use |
|---|---|---|
| README.md's Sep/Oct operational promotion and 185-test summary | Historical snapshot; not current Dec G1–G5 status | Useful product history only. Do not cite as current production PASS. |
| Issues #86 and #87 | Historical N2-E / integrated Gateway handoffs | Preserve as chronology and prior Raw DB / Writer–Consumer provenance. Not current G1–G5 tracker. |
| Issues #22, #23, #82 | Separate Consumer snapshot, Futures history continuation and Source-Time research | Keep in owning issue/project scope; not blockers unless Issue #229 explicitly imports a dependency. |
| PRs #149–#206 and related C4/C5 work | Earlier N2-E / Provider Trust / REST Scheduler / Writer composition design and test chain | Historical design evidence. Reuse only exact still-valid components; do not revive old branches automatically. |
| PRs #207–#228 | Current W1–W5 implementation / durable cursor / Storage composition chain | Relevant implementation lineage, but synthetic test evidence remains separate from operational gates. |
| PRs #230–#248 | G1 composition and process-lifecycle research / fail-closed alternatives | Preserve all draft history. Issue #229 identifies the selected current path; don't revive rejected alternatives without a decision. |
| PRs #250–#252 | Merged follow-up deltas stacked on PR #249 | Part of the current G1 candidate lineage despite PR #249 itself remaining Draft. Distinguish source branch head from merged PR #249 branch head. |
| Issues #86/#87's November N0–N6 plan and DB sharing objective | Prior target model | Do not silently combine with December SCM-owned Host / G1–G5 target. |

## 8. Evidence ledger rules

Every new validation or operational claim recorded in Issue #229 must include these fields where applicable:

1. Evidence ID and gate ID (G1–G5 or synthetic milestone).
2. Repository and exact branch/commit SHA.
3. Exact path/worktree and relevant file/DB/Adapter identity (never expose secrets).
4. Environment: Windows version, Python/.NET/Adapter/OCX version as applicable.
5. Operation type: static inspection, compile, unit test, synthetic integration, local runtime, service lifecycle, live read-only session, DB evidence.
6. Exact command or procedure, exit code, date/time and timezone.
7. Result: PASS / PARTIAL / BLOCKED / NOT RUN.
8. What is proven and what is explicitly not proven.
9. Related PR/Issue/comment URLs.
10. Preservation/non-action record where runtime, DB, PID, IdentityFile, Activation or ACL boundaries apply.

Evidence statuses have exact meaning:
- **PASS:** only the stated check and target passed.
- **PARTIAL:** some but not all acceptance conditions passed, or later-stage verification remains.
- **BLOCKED:** a mandatory dependency/authority/environment is absent.
- **NOT RUN:** no execution evidence exists.
- **SUPERSEDED:** an explicitly later approved design/decision replaces the earlier one for the same scope; keep the old record and cite the replacement.
- **HISTORICAL:** valid evidence for its original time/scope, not current state.
- **UNPROVEN:** claim lacks sufficient evidence; absence of evidence is not proof of failure or success.

Do not use one global PASS to summarize multiple gates.

## 9. Protected invariants and prohibited actions

Unless a future separately scoped, explicit approval says otherwise:

- No direct `main` modification, PR merge, PR retarget, Ready transition, release promotion or deployment.
- No GitHub Actions execution.
- No Adapter/Consumer/SCM start, stop, restart, install, registration or service account change.
- No login/relogin, live subscription, provider/TR/API request or live callback test.
- No DB/WAL/SHM open/read/write/migration, Raw mutation, cursor bootstrap/reset/rebase or Activation rewrite.
- No IdentityFile issue/rotation/replacement.
- No ACL/security descriptor or runtime directory mutation.
- No PID deletion/replacement, archive cleanup, worktree cleanup or ignored/untracked artifact cleanup.
- No order, execution, account or trading action.
- Preserve `READ_ONLY=true`, `execution_enabled=false`, `orders_authorized=false`, manual interactive login and localhost-only transport.

The user-provided PowerShell local validation evidence remains separate from GitHub remote-only observations. Do not claim local runtime state from GitHub.

## 10. Minimal completion sequence

The active work order is deliberately short and evidence-gated:

1. **PR lineage and review sequence:** agree how PR #249's unmerged head and PR #250–#252 merged stacked deltas are represented. Keep PR #253 as HOLD; do not create a stacked replacement until the target base/review order is explicit.
2. **G1:** finish one selected SCM-owned Host composition and config-gated lifecycle path; obtain exact-HEAD focused tests and then separately approved Windows SCM lifecycle/readiness/stop evidence.
3. **G3:** prove the exact installed x86 Adapter/OCX build and stable InstallationId provenance; record current StreamEpochId/SourceIdentity from the exact running Adapter only under separate authorization.
4. **G4:** review existing persisted Raw coverage and contiguous sequence, approve one exact source-epoch/collector bootstrap, then prove atomic Raw+cursor commit and isolated restart/resume. No inferred cursor values.
5. **G5:** after G1–G4 have independent PASS evidence, obtain separate explicit read-only live-session approval and verify requested data receipt, continuity/no-overflow, source match, persistence/cursor, execution/order safety and clean stop.
6. **Release record:** one pinned candidate SHA, immutable config hash, gate-specific evidence links and owner acceptance. Until then operational readiness remains NOT ESTABLISHED.

Do not open parallel implementations for a gate whose selected path is already defined. Do not repeat a successful exact-HEAD test unless the HEAD or relevant files change.

## 11. Current canonical status (2026-12-20)

- Synthetic/offline v0.1 milestone: **ACCEPTED within its 2026-12-06 scope**.
- v0.1 read-only production operational readiness: **NOT ESTABLISHED**.
- G1: **PARTIAL**.
- G2: **PASS record, exact-target only**.
- G3: **BLOCKED**.
- G4: **BLOCKED**.
- G5: **BLOCKED**.
- PR #249: **Draft/Open/Unmerged**.
- PR #250/#251/#252: **Closed/Merged**, with merge commits recorded above.
- PR #253: **Draft/Open/Unmerged — HOLD (40-file PR diff / base mismatch)**.
- Feature branch `feat/adapter-pid-handoff-v1-20261220`: `ced77a3576a738d059ad58f11aaf24e08776538a`; exact feature delta from PR #249 HEAD is 3 files, but this does not make current PR #253 a 3-file PR.
- `main`: no modification by this register work.
- No runtime or database operation was performed by this register work.

**One source of current status:** Issue #229 + this register. Historical issues and PRs remain evidence sources, not independent competing status summaries.
