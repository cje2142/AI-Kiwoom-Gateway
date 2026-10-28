# Issue #22 — BWU-06D Causal-Relevance Reconciliation and Runtime-Evidence Gate V1

Date: 2026-10-29 KST  
Repository: cje2142/AI-Kiwoom-Gateway  
Tracking branch: docs/issue22-stepwise-plan-20261026  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22: **OPEN**  
Stage disposition: **GITHUB-ONLY RECONCILIATION COMPLETE; RUNTIME RECOVERY NOT PROVEN**

## 1. Purpose

Close the current diagnostic stage without overclaiming and choose the next step based on the actual Issue #22 objective: explain and recover the Consumer KOSPI/KOSDAQ market snapshot 404. This is a GitHub-only evidence reconciliation. It does not authorize local commands, runtime inspection, HTTP, database access, configuration changes, or service lifecycle actions.

## 2. Evidence reviewed

- Issue #22 and recorded comments, including the Gemini/Claude synthesis and follow-up decision.
- BWU-06C bounded manifest parse-context diagnostic plan and the operator's actual output.
- The current work ledger and V8 handoff on `docs/issue22-stepwise-plan-20261026`.
- Previously recorded source comparison and endpoint observations from Issue #22.

## 3. Findings and evidence classification

| Finding | Classification | What it supports | What it does not prove |
|---|---|---|---|
| Historical GET observations showed `/health` and `/v1/capabilities` returning 200 while market snapshot routes returned 404. | Historical runtime observation | The previous tested runtime did not deliver the requested snapshots at those paths. | The current status of any listener or current runtime. |
| Historical local checkout SHA `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f` differed from recorded `main` SHA `cc4d749c024caf7a659a876cbb8f28470c81b33b`. | Historical source-provenance evidence | A reviewed source-version mismatch existed. | The source/modules currently loaded by a running process. |
| Static trace says the snapshot route returns 404 when the in-memory market snapshot is absent; the old runner lacks the optional market-capture poller, while the later source has an optional poller whose database-path input defaults to unset. | Static source finding | Missing, disabled, or unwired market-event ingress is a plausible working hypothesis. | That this is the fully proven cause in the current runtime or that enabling a poller alone fixes it. |
| BWU-06C checked five manifests. All file sizes and hashes matched the prior inventory, pre/post-read hashes matched, and all five still failed `ConvertFrom-Json`. | Confirmed bounded diagnostic result | The five named files fail this specific parser check; no mutation occurred during the check. | Any causal link from these parse failures to the Consumer 404. |
| BWU-06C context windows did not uniquely identify the offending JSON token or establish offset indexing. | Confirmed diagnostic limitation | Exact manifest parse cause remains unresolved. | That mojibake/encoding is the cause. |
| The latest ledger/handoff record says the prior bounded preflight found no listener on port 18766; process/source identity and active configuration remain unproven. | Historical preflight and current evidence gap | No further HTTP probe should be attempted on an assumed listener. | That the Consumer is currently running or stopped now. |

## 4. Stage decision

1. **BWU-06C is COMPLETE as a bounded diagnostic, with its parse-cause question UNRESOLVED.**
2. Do not create a further manifest-parsing workstream unless independent evidence connects those manifests to the active Consumer's market-event ingestion path. Further parsing would otherwise be speculative work unrelated to the demonstrated 404.
3. Retain missing/disabled/unwired market-event ingress as a hypothesis, not a final root-cause finding.
4. The critical blocker is runtime/source/config provenance and a supported, safe route to current operational evidence. Offline tests and static code review do not close that gap.

## 5. Current gates

- E1 source/runtime identity: **BLOCKED / UNKNOWN**.
- Consumer 404 root cause: **NOT PROVEN**.
- Recovery: **NOT PROVEN**.
- BWU-07 integrated E1–E12 adjudication: **BLOCKED**.
- BWU-08 final acceptance/handoff and Issue disposition: **NOT READY**.
- Issue #22: **OPEN**.

## 6. Next stage and stop/go criteria

**Next major stage: evidence-owner/runtime-provenance gate review, not another speculative code/test change.**

Required before any new local/runtime operation is proposed:
- A reviewable, non-secret evidence packet or independently attributable existing artifact that identifies the exact source/release and configuration intended for the Consumer runtime, including reviewer and date.
- A documented, permitted method to relate that identity to the runtime being assessed, without inferring loaded identity from a repository HEAD or offline tests.
- Explicit review of the exact proposed scope and separate approval for any local or runtime action.

If these inputs are absent, contradictory, or cannot be collected under the current restrictions, record **BLOCKED** and do not substitute guessed values. Do not start a listener or service to create a test opportunity.

## 7. Fixed guardrails

- No GitHub Actions; no changes to `main`; no merge, retarget, PR state change, branch cleanup, or Issue closure.
- No HTTP/provider/OAuth calls. The prior bounded five-GET authorization remains consumed; do not retry it.
- No database content access/copy/dump; no process, memory, handle, or debugger inspection; no service/process lifecycle action.
- No local file repair, deletion, or configuration/runtime setting changes.
- Keep official P1–P10 unchanged, `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, capture disabled, and the maximum freshness ceiling at 300 seconds. A 600-second cadence remains incompatible; 240 seconds remains unapproved.
- Canonical local path is `D:\\chatgpr\\AI-Kiwoom-Gateway`; no local command is authorized by this documentation checkpoint.

## 8. Completion statement

This stage completed a GitHub-only reconciliation and selected the next gate. It is **not** a software fix, a runtime validation, or a recovery PASS. No local command or runtime operation was performed. The only defensible current conclusion is: source/event-ingress mismatch is a plausible hypothesis; current runtime identity, exact 404 cause, and recovery remain unproven.
