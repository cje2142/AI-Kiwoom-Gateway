# N2-E — Codex Local Validation Work Order (2026-11-25)

## 0. Purpose and strict scope

Complete repository-side review and prepare a safe, reproducible LOCAL validation packet for N2-E: prove whether Writer and Consumer refer to the same physical SQLite main database, and distinguish code-level proof from proof about the already-running Gateway processes.

Repository: `cje2142/AI-Kiwoom-Gateway`
Relevant candidate: PR #111, branch `feat/n2e-identity-main-20261124`, exact HEAD previously recorded as `ba22b8138a1fc92cb71f06069b5cc4726498955b`.
Upstream Source-Time policy: merged Main PR #110. Preserve exact Provider Source-Time only, max age 300 seconds, no `received_at` substitution, no request-date + `cntr_tm` inference, no policy relaxation.

This work order is **not** permission to operate the live Gateway, perform Production capture, activate the Market Capture Poller, read credentials, call REST/OAuth/Provider/TR, or access the operational SQLite DB.

## 1. Non-negotiable safety constraints

- Work in a NEW isolated worktree or clone. Do not touch the canonical checkout or any existing worktree.
- Do not run `git clean`, reset, stash, checkout over changes, prune/remove worktrees, delete files, or delete branches.
- Do not start, stop, restart, reconnect, relogin, or otherwise control Adapter or Consumer processes/services.
- Do not read environment secrets, Windows Credential Manager, token caches, or credential files.
- Do not call Kiwoom REST/OAuth/provider/TR endpoints, including Production or simulation.
- Do not open, inspect, query, checkpoint, vacuum, copy, or otherwise access the operational DB or its WAL/SHM files. Do not inspect runtime_data.
- Do not run `capture_market_snapshot_production_readonly.py`.
- Do not run `run_consumer_api.py` with any operational DB/manifest/poller arguments. Do not start the API server.
- Do not enable or run Market Capture/Poller.
- Do not run GitHub Actions.
- Do not edit Main, merge PRs, retarget PRs, or push to existing candidate branches without a separate work instruction.
- Keep `execution_enabled=false`, `orders_authorized=false`, `read_only=true`.
- If a command would violate any rule above, stop and report rather than improvising.

## 2. Repository-side facts to verify against exact refs first

1. Fetch current `main` SHA and PR #111 exact head SHA. If either differs from the recorded values, STOP before tests or code modifications and report the changed refs.
2. Compare PR #111 with current Main. Report ahead/behind, changed paths and any overlap.
3. Fetch merged PR #110 Source-Time gate files from Main and verify PR #111 does not weaken or bypass:
   - exact Provider Source-Time only;
   - fixed 300-second threshold;
   - missing, receive-time fallback and DERIVED_DATE fail closed;
   - `received_at` remains a separate delivery-age bound only.
4. Confirm PR #111 still does not claim operational DB identity proof.
5. Inspect all 11 PR #111 changed paths; do not infer from title or tests alone.

## 3. Required local work — offline only

Use Python 3.13.15 where available (or report exact interpreter version). Run only in isolated worktree/clone.

A. Baseline and integrity:
- Record repo path, branch, HEAD, base SHA, Python version, OS, worktree status.
- Verify exact target SHA and clean isolated worktree.
- `git diff --check` against the current intended base.
- `py_compile` the changed production Python files only.

B. Existing focused suite:
- Run the 60 focused tests recorded for PR #111, using the exact test selection discoverable from the branch/PR evidence.
- Do not run the Production capture script or any live integration.
- Record exact command, exit code, pass/fail/skip counts, duration and log path.
- If the exact 60-test selection cannot be reconstructed confidently, do not guess a broad suite; inspect tests and report the minimal exact selection.

C. Add/verify missing offline regression cases where justified:
- same physical file via two different path spellings / symlink or hardlink where supported (temporary synthetic directory only);
- different file with identical schema and payload must fail identity handshake;
- expected identity missing/malformed/inconsistent must fail closed;
- in-memory SQLite and non-file-backed main DB must fail closed;
- DB path replaced between path observation and identity sampling (TOCTOU simulation) must be identified as a limitation; do not claim handle-level proof;
- identity checked on schema initialization and every poll connection;
- poll connection switching file identity must fail closed;
- read-only behavior must be asserted (`PRAGMA query_only` and no write operations);
- WAL mode / sidecar existence must not result in WAL/SHM inspection or mutation. Use synthetic temporary DB only if required.
- manifest paths and identity fields must be cross-checked; do not leak full paths/secrets in published summaries.

Do not broaden tests just for count. If a case is outside the current design, document as a limitation rather than implementing risky complexity.

D. Review potential implementation correctness concerns:
- Windows `CreateFileW` handle validity / invalid-handle checks and guaranteed `CloseHandle`;
- sharing flags and access rights; whether opening a second path handle while SQLite connection is open is safe and truly identifies the same file object;
- POSIX device/inode semantics and path replacement race;
- `PRAGMA database_list` path can be a stale/replaced path while SQLite continues holding the original file handle;
- check that the identity key does not overstate “identity of the already-open SQLite handle”;
- ensure identity failures stop Consumer ingestion (fail closed);
- confirm manifest identity cannot be forged simply by editing path + key fields without a trusted Writer output provenance. This may be a design limitation, not solved by schema validation.
- confirm the code handles read-only Windows sharing semantics without disrupting active Writer handles.
- confirm no error path logs secrets, raw payloads, or full host process details.

E. Report findings in three classifications:
1. MUST FIX before code acceptance (specific source path + line + failure mechanism + test).
2. ACCEPTABLE documented limitation (not a blocker for bounded read-only candidate, but blocks operational acceptance if relevant).
3. NOT IN SCOPE / separate authorization required.

Do not silently change code to address a finding. Propose minimal patch separately; stop after analysis and report patch plan.

## 4. Runtime identity: evidence plan only, no execution

The objective eventually needs to distinguish the DB file opened by Writer from the DB file opened by the already-running Consumer process. Current PR #111 samples an OS file identity by reopening the path reported by `PRAGMA database_list`; it is not the underlying SQLite connection's internal file handle. Therefore, offline tests cannot prove the live Writer/Consumer DB identity.

Prepare a non-executing evidence plan that first identifies whether the active processes expose a safe, already-existing, read-only diagnostic value for:
- process identity (PID may be kept local; redact from shared artifact);
- Consumer's configured/attached SQLite main DB path and OS identity;
- Writer's active SQLite main DB path and OS identity;
- observation timestamp and whether the identity refers to an open handle or a separately reopened path.

Do not inspect processes or runtime endpoints in this phase. Do not use PowerShell CIM, Get-Process, /proc, TCP/HTTP, or process command lines. The next live observation requires separate explicit operator authorization and must avoid DB reads/writes and credential access. If existing processes cannot expose handle-level identity safely, report the precise evidence gap and propose an operator-approved maintenance-window approach; do not restart anything.

## 5. N2-E acceptance matrix

Return PASS / FAIL / NOT PROVEN for each independent item:

- Code contract: Writer and Consumer use the same approved canonical DB path.
- Manifest contract: complete identity fields, correct DB=main, safe invariants, path binding.
- Physical identity algorithm: same-file vs different-file discrimination using synthetic files.
- Handle binding: identity belongs to the actual already-open SQLite handle (currently likely NOT PROVEN due path reopen).
- Fail-closed: absent/malformed/mismatched identity blocks polling.
- Connection continuity: identity checked on every new poll connection.
- Read-only: no mutations / writes in the validation.
- Live Writer-to-Consumer operational DB identity: NOT PROVEN unless direct approved evidence exists.
- Source-Time contract: remains exactly Main #110 policy.
- End-to-end N2-E: NOT PROVEN until above requirements and operational evidence satisfy the documented acceptance boundary.

## 6. Required Codex deliverables

Create only in the isolated worktree:
1. `artifacts/n2e_local_validation_YYYYMMDD/summary.md`
2. `artifacts/n2e_local_validation_YYYYMMDD/commands.txt`
3. `artifacts/n2e_local_validation_YYYYMMDD/test_results.txt`
4. `artifacts/n2e_local_validation_YYYYMMDD/acceptance_matrix.md`

No raw payload, DB file, WAL/SHM, token, secret, process command line, unredacted PID, or user profile path in shared artifacts. Redact local absolute paths and host identifiers.

## 7. Stop conditions

Stop immediately and report if:
- current Main or PR #111 head differs from the specified SHA;
- working tree is not isolated/clean;
- any test unexpectedly tries to open runtime_data or network;
- a test requires credentials, Provider, production API, or operational DB;
- an implementation change is needed to continue;
- a process/lifecycle action or operational DB inspection appears necessary.

## 8. Final response format

Return:
- Exact refs and environment.
- Commands executed and results (no claims without transcript).
- Test evidence and artifact paths.
- MUST FIX / ACCEPTABLE LIMITATION / NOT IN SCOPE.
- Acceptance matrix.
- Whether a code patch is recommended (proposal only).
- The single next action needed from the operator.

**Expected outcome:** local offline evidence is completed without touching the live Gateway. Do not label N2-E complete merely because offline tests pass.