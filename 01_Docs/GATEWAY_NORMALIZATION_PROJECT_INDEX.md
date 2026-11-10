# Gateway project source-of-truth index

Date: 2026-11-10 (KST)
Status: ACTIVE NAVIGATION / NO RUNTIME AUTHORIZATION
Repository: cje2142/AI-Kiwoom-Gateway

## Current project objective

The active immediate objective is the **Minimum Operational Integrated Gateway** defined in the current working plan below. The goal is one Gateway product with three intentionally isolated existing processes: OpenAPI+ Adapter, REST read-only capture, and Consumer. This index is navigation and precedence metadata; the working plan remains the detailed execution authority for this objective.

## Canonical document entry point

**Current working plan (read this first for the immediate completion objective):**

- [GATEWAY_NORMALIZATION_3_STAGE_EXECUTION_PLAN_2026-11-05.md](GATEWAY_NORMALIZATION_3_STAGE_EXECUTION_PLAN_2026-11-05.md)
- Branch: `docs/gateway-normalization-3-stage-plan-20261105`
- Current plan commit: `621971aa47ecc1f7ffe45953ae413ca751acd800`
- Current plan blob: `ed2dfd5c84d22f9970eb3e196ffe98a1954e8296`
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

The working plan's latest recorded checkpoint is GitHub-only, dated 2026-11-10:

- N0 architecture/scope lock: PASS.
- N1 Consumer start/reconnect parity: exact PR #76 candidate exists, Draft/Open/Unmerged; not on Main.
- N2 shared operational Raw DB path + explicit cursor/max-age/poll settings: BLOCKED; no approved operational values evidenced.
- N3 current-input evidence chain: BLOCKED; operation-specific approval/provenance packet not established.
- N4 bounded isolated Consumer delivery acceptance (BWU-19): BLOCKED / NOT RUN.
- N5 integrated same-window Adapter + REST persistence + Consumer delivery acceptance: NOT PROVEN.
- N6 completion record: NOT STARTED.

Immediate next work is limited to read-only review of the existing Issue #22 Gate A–E evidence and records for an already-approved operational DB path, cursor, max-age, and poll interval. Do not invent values. If existing approval evidence is absent, record the exact missing items and stop before N3/live operations.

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
