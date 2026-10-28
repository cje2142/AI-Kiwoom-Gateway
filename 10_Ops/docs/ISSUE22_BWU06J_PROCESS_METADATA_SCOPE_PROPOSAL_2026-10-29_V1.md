# Issue #22 — BWU-06J Bounded Runtime-Provenance Metadata Scope Proposal V1

Date: 2026-10-29 KST  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Issue #22: **OPEN**  
Status: **PROPOSAL ONLY — NOT AUTHORIZED — NOT EXECUTED**

## 1. Why this stage exists

The assistant is accountable for end-to-end project management and execution of permitted work. Important scope and risk decisions are joint with the user.

The existing records establish a source/runtime provenance gap but do not prove which source, entrypoint, modules, or effective configuration a currently running Consumer loaded. The documented no-process-inspection restriction prevents the most direct local metadata check. This proposal defines the smallest candidate scope for a joint decision; it does not waive that restriction.

## 2. Recommendation for joint decision

**RECOMMENDED: approve a one-time, read-only metadata scope amendment limited to the exact historical process identity below, with strict stop conditions.**

Historical reference only:
- PID: `4116`
- Recorded start time: `2026-10-28T08:37:30.5997923+00:00`

This is not an assertion that this process still exists. The proposed check must match both PID and start time; if absent or mismatched, stop without searching for a replacement process.

Alternatives:
- **Keep current restriction:** no process metadata query; E1 remains BLOCKED / UNKNOWN until independently attributable evidence is available.
- **Broader process/module/config inspection:** not recommended and not included in this proposal. It would require another explicit scope and risk review.

## 3. Exact proposed local read-only operation

If the scope amendment is explicitly approved, prepare and run one operator-invoked PowerShell batch from the canonical checkout context. No execution is authorized by this plan alone.

### Allowlist
1. Query only the process record whose PID is exactly `4116`; require its creation timestamp to match the recorded UTC instant before accepting any result.
2. Read only these process metadata fields: PID, creation timestamp, process name, executable path, parent PID, and command line strictly for extracting a recognized entrypoint path.
3. Never emit the raw command line or arguments. Emit only the uniquely recognized script/entrypoint path; if it cannot be safely and uniquely identified, emit `STOP_ENTRYPOINT_NOT_IDENTIFIED` and do not print command-line text.
4. If the process identity matches and an entrypoint path is safely identified, read file metadata and calculate SHA-256 for that exact entrypoint and executable file only, provided each exists and is accessible. Compare file modification time with process creation time; state this as disk evidence only.
5. If the entrypoint is inside a Git working tree, read only repository root, current branch/ref, HEAD SHA, and the entrypoint file's SHA-256. Do not enumerate the working tree or inspect unrelated changed/untracked files.
6. Emit a bounded JSON result to the terminal for the operator to return for review. Do not write a log or output file.

### Mandatory stop conditions
- PID absent, process start time mismatch, access denied, or metadata ambiguous: stop; do not enumerate other processes or discover a replacement.
- Entrypoint path not uniquely recognized, outside the approved readable path scope, or containing suspicious/secret-bearing data: stop and emit only a bounded reason code.
- Do not continue to modules, process environment variables, memory, handles, debugger, ports/listeners, network/API, database, or any process/service lifecycle action.
- Do not start/restart/kill processes, alter config, repair/delete files, activate capture, change Git state, or write local evidence.
- Do not use GitHub Actions, modify `main`, change PR state, merge PRs, or make any additional HTTP/provider/OAuth request.

## 4. What this can and cannot prove

If successful, this operation can provide a narrow association among an exact PID/start time, executable path/hash, recognized on-disk entrypoint path/hash, and the repository HEAD if the entrypoint is within a Git worktree.

It **cannot by itself prove**:
- that the current in-memory process loaded those exact on-disk bytes;
- all loaded Python/.NET/native module identities;
- effective runtime configuration or environment variables;
- source/data-owner authority, read-only enforcement, or end-to-end snapshot recovery.

Any disk-file change time later than process start is a warning that on-disk source may differ from what the process started with. A matching hash/HEAD is still not loaded-module proof. E1 must stay BLOCKED unless the combined evidence actually meets the acceptance standard.

## 5. Approval boundary

This operation directly conflicts with the existing prohibition on process/runtime inspection. Therefore this document is **not permission to run it**. Before preparing an executable command, the user and assistant must jointly decide whether to amend that one narrow restriction. Approval must explicitly identify this document/version and its allowlist/stop conditions. No generic continuation request or prior unrelated command approval substitutes for that decision.

If approved, the assistant will prepare one complete PowerShell batch targeting `D:\\chatgpr\\AI-Kiwoom-Gateway`, include no-write safeguards, and stop on the conditions above. The command will be shown as one grouped unit; no partial probing will precede it.

## 6. Current gates and next step

- I-11: **B — DEFER SOURCE ACCESS**.
- E1 source/runtime identity: **BLOCKED / UNKNOWN**.
- Consumer snapshot 404 root cause: **NOT PROVEN**.
- Recovery: **NOT PROVEN**.
- BWU-07: **BLOCKED**.
- BWU-08: **NOT READY**.
- Issue #22: **OPEN**.

Next step: joint decision on this narrowly defined scope amendment. Until approval, do not execute local/runtime inspection. If not approved, retain the current block and rely only on admissible existing evidence without repeating closed diagnostics.

## 7. Fixed safety invariants

P1–P10 remain unchanged; `READ_ONLY`; `execution_enabled=false`; `orders_authorized=false`; capture disabled; maximum freshness ceiling 300 seconds. Preserve the canonical checkout, all existing worktrees, logs, and artifacts. No local writes, additional HTTP/provider/OAuth, DB content, process memory/handles/debugger, lifecycle action, runtime/config change, or capture activation.
