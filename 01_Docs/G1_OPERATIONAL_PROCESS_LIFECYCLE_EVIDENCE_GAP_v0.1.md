# G1 Operational Process Lifecycle — Evidence Gap and Minimum Next Work

Date: 2026-12-07 KST
Status: Research / Draft / no activation
Pinned code baseline: PR #235 HEAD 6b9de84511ded405f3b5a95e3d6cec8017687b4d
Source decisions: Issue #229; PR #212 single-owner contract; PR #213 path/config/composition acceptance matrix; PR #234 Windows adapters; PR #235 fingerprint regression repair.

## 1. Current accepted evidence — reuse, do not repeat

- PR #235 exact HEAD 6b9de84511ded405f3b5a95e3d6cec8017687b4d: owner-run Windows seven-file G1 focused suite **125 passed, 1 skipped, 0 failed**; compileall, diff-check, exact HEAD and clean detached worktree PASS (Issue/PR comment #7472477413).
- Windows adapter file at the same HEAD: **21 passed, 1 skipped** (comment #7472440408). Missing `_command_fingerprint` restored in the one-file PR #235 change.
- Windows Owner Record Store implementation: `CreateFileW(CREATE_NEW)`, persistent `LockFileEx` coordination, bounded reads, opened-handle reparse-point rejection, malformed/stale record preservation, exact-match release/tombstone behavior. These are code/test claims, not production directory provisioning.
- Fake Supervisor tests cover duplicate acquisition, stale/reused PID rejection, Host readiness timeout, rollback, child exit and PID reuse.
- Start/Stop scripts remain deliberately fail-closed. They do not launch, enumerate or terminate a Storage Host process.

## 2. Issue #229 / PR #213 matrix inventory

### P01–P20 path/config
- Existing `storage_path_policy.py` + `test_storage_path_policy.py` cover main synthetic path invariants: local/absolute path rejection, missing/file roots, repository/forbidden path exclusion, reparse-point ancestry, volume mismatch, existing-vs-absent DB state, no-I/O/no-mutation and case-insensitive alias rejection.
- Immutable config tests cover unknown/duplicate keys, explicit environment, false safety flags, derived-path override rejection, schema pinning, source identity and existing-DB Gate A rejection.
- P17 is enforced structurally by immutable config / derived DB and segment paths; retain existing tests rather than duplicating them.
- Remaining operator proof is not synthetic-testable: approved canonical storage root, real volume identity, actual future process identity's effective ACL, owner/backup evidence, free-space floor and reparse-point policy at the actual selected production root. The root is intentionally UNSELECTED; do not invent or probe it.

### C01–C14 Composition Root
- Existing `openapi_futures_application.py` and `test_openapi_futures_application.py` establish an inert composition around already-constructed Runtime, Adapter client, Collector, Runner and RunnerBinding. Existing tests cover exact dependency retention, no Store Factory invocation during composition, no Adapter poll/login path, no Runner start/Host.start, identity/config mismatch failures, capability requirement, factory identity, target match and no separate Storage Resources owner.
- This is not the full production composition root described by PR #213: it consumes preconstructed config/dependencies and a value capability; it does not authenticate an external activation/release record, select a production root, prove ACL, query live Adapter identity or authorize startup. Do not relabel this inert composition as production Ops readiness.

### F01–F10 Store Factory
- The old PR #213 test filename `test_exclusive_store_factory.py` is not present. Reuse implemented equivalents `test_exclusive_sqlite_factory.py`, `test_exclusive_apsw_factory.py`, and Runtime capability boundary tests.
- Existing tests cover validated capability inputs, same-connection Store/Allocator, exclusive create, wrong-volume rejection on Windows and preserving a pre-existing target. Remaining PR #213 F01–F10 cases must be individually traced to current implementation before claiming full coverage; do not create a duplicate generic factory test file.

## 3. Actual Windows process lifecycle gap (critical)

At this pinned code baseline, `WindowsProcessBackend.launch()` performs:
1. `CreateProcessW(CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP)`
2. receives child process/thread handles
3. creates the Job Object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`
4. assigns child to Job
5. inspects identity
6. resumes primary thread.

This is **assign-before-resume**, but it is not **Job-before-process-creation**. If the parent exits or crashes between child creation and successful Job assignment, the still-suspended child is not yet in the Job and is therefore not covered by `KILL_ON_JOB_CLOSE`. Current tests assert assignment-before-resume; they do not prove elimination of this pre-assignment orphan window.

### Required design correction before operational claims

Evaluate a Windows-native creation strategy that makes the child a member of the Job as part of process creation, e.g. a carefully reviewed `PROC_THREAD_ATTRIBUTE_JOB_LIST` / extended startup attribute-list path where supported, or a separately reviewed equivalent that has a fail-closed guarantee. Do not assume support on every supported Windows version or under nested/restricted Job conditions. If a fully atomic Job-assignment-at-creation guarantee cannot be established for the supported host baseline, leave the real process launcher blocked and document the limitation.

Do not solve this by starting a normal unsuspended process then assigning it to a Job; that creates a larger execution race. Do not rely on parent cleanup running after a crash.

### Rollback ordering / evidence

Current `launch()` exception handling calls `_close_job()` before `_terminate_and_confirm_child()`. With `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, closing the Job may itself trigger child termination. A subsequent direct `TerminateProcess` can return access denied if the child is already exiting/exited. This is a possible cleanup-ordering race, not automatically proof of a leaked process.

Required behavior:
- preserve both original launch error and cleanup error;
- positively wait for the retained process HANDLE to become signaled before releasing final process/Job handles;
- do not mask a timeout or unconfirmed exit;
- do not close a Job handle while its child may still be running unless the documented intent is explicitly to trigger kill-on-close and the direct child exit is then confirmed;
- make cleanup idempotent and retryable after close/termination errors;
- tests must verify ordering and final handle state, not only fake API call presence.

## 4. Minimum isolated test slice to add after design approval

Keep tests limited to process lifecycle code. Do not repeat P01–P20/C01–C14/F01–F10 broad suites.

1. **Creation-to-Job atomicity**: inject an API seam and assert the child is created already assigned to the intended Job, before any child instruction can run; include attribute-list cleanup on every failure.
2. **Parent-failure window**: simulate/verify there is no state in which a child exists outside kill-on-close Job ownership. If this cannot be asserted by native API design, this item remains blocked.
3. **Assignment/creation failure**: ensure no primary-thread resume; prove child termination and signal confirmation; retain/report handles when confirmation fails.
4. **Rollback after identity inspection failure**: do not close handles or clear ownership until direct child exit is positively confirmed.
5. **Kill-on-close**: on Windows, use an isolated harmless test child with a descendant that inherits Job membership; closing the Job must terminate both and tests positively confirm both process handles signal. Never launch Gateway/Adapter/OCX.
6. **Normal terminate + wait**: verify TerminateJobObject followed by bounded direct-child wait, then confirmed Job close; repeated stop must be idempotent or explicitly reject after terminal state.
7. **Timeout / permission failure**: inject TerminateJobObject/TerminateProcess/Wait failures and ensure supervisor never reports CLOSED or removes owner record when process exit is unconfirmed.

This slice requires owner-run Windows tests at exact HEAD. A fake Job API contract test alone is insufficient evidence for native Job Object semantics.

## 5. Operator-only evidence (not a coding task yet)

Still unavailable / intentionally unselected:
- production Host storage root, volume/filesystem identity, free-space reserve;
- directory owner and effective ACL/access evidence for actual Host service/user token;
- backup/restore owner, destination and rollback rehearsal;
- independently approved activation record;
- actual installed Adapter/OCX build attribution and active SourceInstallationId/StreamEpochId (Gate C);
- exact Raw coverage and last contiguous Adapter sequence for exact `(source_identity, collector_id)` (Gate B).

No local production path probing, ACL changes, DB creation/open, WAL/SHM access or bootstrap is authorized by this work.

## 6. Explicit activation blockers retained

- Existing Storage Host Start/Stop scripts remain fail-closed and unmodified.
- No Gateway launcher wiring, Runtime construction, DB access, Adapter/Consumer/OCX activation, network/polling, login, Market Capture, cursor bootstrap or order execution.
- Production root remains unselected. Legacy `runtime_data/market_capture/market_raw.sqlite3` is forbidden.
- PR #234 and #235 remain Draft/Open/Unmerged. `main` unchanged. No Actions.
- G1 remains PARTIAL; G2–G5 remain blocked; production operational readiness NOT ESTABLISHED.

## 7. Immediate decision

Do not expand into an operational Composition Root or launcher wiring in this research slice. The next code task is only the separately reviewed Windows Job creation/containment and rollback lifecycle correction plus isolated tests, after confirming minimum supported Windows API/OS constraints. Keep PR #213's no-I/O immutable config/composition gap inventory separate and reuse current passing tests.