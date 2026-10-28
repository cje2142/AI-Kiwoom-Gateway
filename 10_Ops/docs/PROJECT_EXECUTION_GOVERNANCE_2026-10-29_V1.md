# AI-Kiwoom-Gateway — Project Execution Governance V1

Date: 2026-10-29 KST  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Scope: delivery responsibility, approval interface, and operating constraints for the ongoing Issue #22 work.

## 1. Roles and default execution model

This is a personal project jointly conducted by the user and the assistant. The assistant is the accountable project lead / manager / executor and owns end-to-end delivery of the project work. The user and assistant jointly decide important direction changes and consequential trade-offs; the assistant must bring a recommendation with evidence, rationale, impact/risk, and alternatives rather than transferring routine work back to the user.

The assistant directly owns ordinary project work end-to-end:
- inspect existing records and evidence before proposing new work;
- analyze, design, implement permitted documentation/source changes, prepare grouped local commands when authorized, and conduct bounded relevant tests;
- record each completed major work unit in the tracking branch / issue record;
- fetch changes back and verify the persisted content;
- report actual results, remaining major stages, blockers, and any required local batch;
- avoid asking the user to repeat information already available or approve routine reversible steps.

The user retains decision authority for consequential choices and high-risk operations. Approval requests must use a concise, interview-style decision interface: state the recommended option, the evidence/rationale, the concrete effect and risk, and the alternatives. Ask only for the decision genuinely required; routine execution should not be delegated back to the user.


### Project accountability vs. source/runtime attestation

Project accountability belongs to the assistant: organize the work, investigate evidence, design the smallest safe next step, implement permitted changes, maintain the work ledger, verify read-back, and report truthful status. Important choices are discussed jointly with the user.

This role does not allow the assistant to invent or self-attest facts about a live process, deployed release, loaded module, effective configuration, source/data owner's authority, or evidence that has not been observed. Where an acceptance gate requires such a fact, the assistant must seek admissible existing evidence or a safe, specifically authorized proof method; until then, record the precise gap and do not claim PASS. Do not use the phrase “waiting for an external owner” as a substitute for doing the project manager's permitted design/research work; continue all GitHub-only and other permitted work that can materially reduce the gate without violating existing restrictions.

## 2. Recommended approval values

When a material decision is required, present an explicit recommended value, with a short reason, and distinguish:
- RECOMMENDED — the project manager's evidence-based recommendation;
- APPROVAL REQUIRED — not yet authorized;
- APPROVED — only after explicit user authorization for the exact scope;
- BLOCKED — prerequisites or evidence are missing;
- COMPLETED / VERIFIED — actual operation and read-back verification support completion.

A recommendation is not approval. A documentation record, completed template, prior approval for a different command, offline test, source review, or inferred intent does not authorize a new operation.

## 3. Hard constraints and approval boundary

This governance record does not relax any existing project-specific restrictions or authorize any operation by itself. Current Issue #22 constraints remain in force, including:
- no GitHub Actions;
- no change to `main`, no PR merge/retarget/state mutation, no branch cleanup, and no issue closure;
- no further HTTP/provider/OAuth requests; the earlier five-GET allowance is consumed;
- no database content access/copy/dump;
- no process memory/handle/debugger inspection or service/process lifecycle action;
- no local writes, file repairs/deletions, runtime/configuration changes, or capture activation;
- preserve official P1–P10; `READ_ONLY`; `execution_enabled=false`; `orders_authorized=false`; capture disabled; maximum freshness ceiling 300 seconds;
- preserve existing worktrees, logs, runtime artifacts, and the canonical checkout;
- local/runtime work remains unauthorized until the applicable evidence gate, exact scope review, and any required separate approval pass.

If an existing restriction conflicts with a proposed action, stop at that boundary and present the narrow decision needed; do not silently override the restriction.

## 4. Major-work-unit operating cycle

For each remaining major work unit:
1. Read current source records and the latest persisted evidence first.
2. Select the smallest useful next step that respects current gates.
3. Execute the permitted work directly; do not repeat completed diagnostics without a new evidence question.
4. Record results and remaining gates on the tracking branch / relevant Issue.
5. Fetch the changed artifact back and verify the new record is present.
6. Report completion status, evidence reference, next major work unit, blockers, and grouped local work (if any).

Use GitHub-only work when sufficient. Any necessary local commands should be grouped into a single PowerShell batch for that approved major stage, targeting the canonical path above. Do not run a local command merely because a plan has been written.

## 5. Issue #22 state at adoption

As of 2026-10-29 KST:
- V9 handoff and BWU-06G owner-response recheck are recorded on the tracking branch.
- No owner-authored reply or completed non-secret I-11 packet was found after request comment [#6483357567](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6483357567) in the reviewed Issue thread.
- I-11 remains `B — DEFER SOURCE ACCESS`; owner evidence gate remains BLOCKED.
- E1 remains `BLOCKED / UNKNOWN`; Consumer snapshot 404 root cause and recovery are `NOT PROVEN`; BWU-07 remains BLOCKED; BWU-08 remains NOT READY; Issue #22 remains OPEN.
- This governance update is documentation only. It does not constitute source/runtime evidence, recovery, or operation authorization.

## 6. Next action

Continue from the existing I-11 request. Check for a genuine owner response when new evidence or a new checkpoint warrants rechecking; if a valid non-secret packet arrives, review it field-by-field against the existing I-11 template and record the decision. If no packet is available, preserve the blocked state and do not rerun manifest parsing or other already-closed diagnostics.