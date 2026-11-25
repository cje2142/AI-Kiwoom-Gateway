# N2-E Final Codex Work Order — Minimal Local Run (2026-11-25)

## Goal
Finish the remaining N2-E engineering work with one bounded Codex session. Use prior verified evidence; do not repeat the 26 passing tests unless changed code requires them.

Repo: cje2142/AI-Kiwoom-Gateway
Current Main observed: 69d64c5fbb0e1043c42a9cee2b4d873b720350a3
PR #111 candidate HEAD: ba22b8138a1fc92cb71f06069b5cc4726498955b
PR #119 evidence/work-order branch: docs/n2e-codex-local-proof-plan-20261125
Prior N2-E offline evidence: 26 focused tests PASS; 4 supplemental synthetic checks PASS; six production Python files py_compile PASS; diff-check PASS.
PR #111 is 7 commits ahead / 4 behind Main; no overlapping changed paths with Main-only Registry document was reported in the latest Codex compare. Recheck exact refs before action.

## Only remaining engineering blockers
1. Current SQLite identity code samples a path from PRAGMA database_list by reopening it with CreateFileW. It does NOT prove identity of SQLite's actual already-open internal file handle and leaves a TOCTOU window.
2. Writer manifest fields are structurally checked but provenance is not authenticated.
3. Direct Poller construction can omit expected identity and report NOT_CONFIGURED, although configured CLI path requires the manifest.
4. CloseHandle return value is not checked (hardening only; do not treat as equivalent to handle identity proof).

## One-pass workflow (minimize tokens)
1. Read only:
   - PR #119 work order and prior artifacts/n2e_local_validation_20261125/acceptance_matrix.md
   - PR #111 diff (11 paths)
   - current Main deltas since PR #111 base
   Do NOT reread giant Issue #22 or #87 threads; use the summarized evidence already recorded.
2. Verify Main SHA and PR #111 HEAD SHA. If they differ from above, inspect only the delta. If API/contract/runtime files have changed unexpectedly, STOP and report.
3. Create a NEW isolated worktree from current PR #111 head. Never touch canonical checkout or existing worktrees.
4. Research feasible Windows/Python mechanism to tie SQLite identity to the actual open handle, preferably through a supported SQLite/Python handle API or safe extension. Do not assume private CPython internals or guess undocumented offsets. Evaluate alternatives and trade-offs.
5. Choose one:
   A. Implement actual handle-bound identity in a separate new branch if a stable, documented, testable mechanism is available; OR
   B. If no safe supported mechanism is available, do NOT invent one. Write a concise design decision that explicitly states the acceptable equivalent evidence needed and keep actual-handle identity NOT PROVEN.
6. Address manifest provenance with minimal trusted design. Prefer a bounded, verifiable Writer-signed manifest or protected provenance mechanism only if it does not introduce credential secrets, key-management complexity, or unsupported dependencies. If not feasible, document trust boundary and required operator controls instead.
7. Close the direct Poller API bypass if straightforward: configured/production construction must require expected identity, or make unconfigured construction impossible in the relevant runtime path. Preserve test/standalone uses only where explicitly safe. Add targeted tests.
8. CloseHandle return checking may be added only if trivial and covered by tests.
9. Run ONLY targeted tests impacted by new code plus py_compile/diff-check. Do not rerun prior 26 tests unless the changed files or behavior invalidate them. No broad suite.
10. Produce one implementation/design PR against Main from a new isolated branch. Do not update PR #111 or PR #119 branches; do not merge. If no safe code solution exists, produce a design-only PR and state why.

## Hard safety boundary — must obey
- No live Gateway process observation, start/stop/restart/reconnect/relogin.
- No active Adapter or Consumer API requests.
- No REST/OAuth/Kiwoom Provider/TR calls.
- No credentials, Windows Credential Manager, env secrets or token cache access.
- No operational SQLite DB, runtime_data, WAL or SHM access or inspection.
- No Production capture script execution.
- No Poller/Market Capture activation or Consumer server startup.
- No changes to installed runtime/config.
- No GitHub Actions.
- No Main direct edits or PR merges.
- No git clean/reset/stash/prune/delete of files, worktrees, branches or commits.
- No user-facing output of full local paths, PIDs, secrets, raw payloads or host identifiers.
- If any step would require these, stop and document the remaining authorization requirement.

## Source-Time invariants — do not alter
Main PR #110 contract stays authoritative:
- exact Provider Source-Time only;
- fixed max age 300 seconds;
- missing, RECEIVE_TIME_FALLBACK and DERIVED_DATE fail closed;
- received_at is an independent delivery bound only;
- no request-date + cntr_tm derivation.
No edits to Source-Time semantics or 300-second threshold.

## Deliverables — minimal
On the new branch create:
1. `01_Docs/N2E_FINAL_DESIGN_DECISION_2026-11-25.md` — mechanism choice, constraints, residual proof gap.
2. `01_Docs/N2E_CODEX_LOCAL_IMPLEMENTATION_REPORT_2026-11-25.md` — exact refs, changed files, compact test evidence, PASS/NOT PROVEN table.

If code changes are safe, include source/tests in the same PR. If code changes are not safe, do not add speculative code.

Open ONE Draft PR. Update issue/PR #111 only with a short link and delta summary; no duplicate long threads. Leave PR #119 as historical work-order/evidence record.

## Completion criteria
- No speculative handle-binding implementation.
- No bypass for untrusted manifest.
- Source-Time #110 unchanged.
- Targeted tests for any changed code pass.
- Exact-head, changed paths, test commands/results documented.
- Remaining live Writer–Consumer DB proof remains NOT PROVEN until a separate explicit authorization exists.

Final answer must be concise: branch/PR, changed files, tests, unresolved proof gap, single operator next action.