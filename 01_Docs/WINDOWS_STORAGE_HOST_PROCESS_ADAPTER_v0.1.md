# Windows Storage Host Process Adapter v0.1

Status: Draft / local verification required / not wired to operational entrypoints

## Scope
This implementation adds two concrete adapters behind the previously reviewed inert contracts:

- `WindowsProcessBackend`: starts an explicitly configured absolute `.exe` with `CreateProcessW(CREATE_SUSPENDED)`, assigns the still-suspended process handle to a kill-on-close Job Object, verifies process identity, and only then calls `ResumeThread`. It retains the exact process and primary-thread handles until each is safely closed.
- `WindowsOwnerRecordStore`: stores schema-versioned JSON using Win32 `CreateFileW(CREATE_NEW)` for atomic create-if-absent, a persistent inter-process `LockFileEx` coordination file for create/read/remove, bounded native handle reads, and conditional tombstone release only when the stored record equals the expected record.

## Identity contract
The backend obtains PID, Windows process creation time, and image path from a process handle. It attaches the configured argv/cwd fingerprint only to the process launched by that exact backend instance. It does not infer a command fingerprint for a foreign process and does not adopt/terminate foreign processes based on a PID or owner file. Foreign command-line verification requires a separately reviewed native query/authorization design.

## Safety properties
- Construction does not launch processes or create directories/files.
- Non-Windows construction fails closed.
- Executable and working directory must be absolute; the executable must be `.exe`.
- Launch uses `CreateProcessW` with `CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP`; the primary thread is not resumed until Job assignment and identity verification succeed.
- Arguments use Windows CRT-compatible quoting. A supplied environment is encoded as a sorted Unicode environment block with double-NUL termination. Standard handles are bound to `NUL` during process creation; the parent closes its copy after CreateProcessW returns.
- Termination rechecks PID + creation time + executable through the retained `CreateProcessW` process HANDLE. Normal shutdown uses `TerminateJobObject`; rollback uses `TerminateProcess` on the exact retained child HANDLE and waits for its signaled state. No PID-based taskkill or foreign-process adoption is used. The command fingerprint is bound to the exact argv/cwd used by this backend instance.
- Owner directory must already exist; it is never created by the adapter.
- Owner records use bounded reads and schema checks. Malformed/stale/mismatched files are preserved for manual reconciliation.
- Create, read, and exact-match release share the same persistent OS file lock. Acquisition itself uses `CREATE_NEW`; a competing owner receives `False`.
- The adapter never changes ACLs, deletes stale owner records, opens SQLite, accesses Adapter/Consumer, or invokes Gateway scripts.

## Limitations / remaining evidence
- The parent directory ACL, owner identity and storage volume must be provisioned and separately verified by the operator. This module does not grant or change ACLs.
- Job Object assignment occurs before the primary thread is resumed. Descendants created after resume remain subject to the non-breakaway Job Object. Nested or restricted parent Job assignment fails closed.
- Native process command-line verification for pre-existing/foreign processes is not implemented; those records remain unadoptable.
- The suspended CreateProcessW / Job Object / ResumeThread path has not yet been run on the owner's Windows environment. Windows-only tests assert exact call order, no-resume on assignment failure, handle lifecycle, and ABI layout; run locally at the exact PR HEAD.
- This is not approval to wire Start/Stop scripts, instantiate Runtime/Host, launch the Gateway, access production storage, or activate a live session.

## Required next owner validation
Run the adapter test file together with the existing focused G1 suite, compileall and diff-check on the exact PR head. The Windows-only adapter tests must execute (not skip) on Windows. Record the exact head and test summary.


## Job Object lifecycle contract — draft implementation checkpoint

- Each WindowsProcessBackend launch uses `CreateProcessW(CREATE_SUSPENDED)`, creates an unnamed Job Object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, assigns the still-suspended process, verifies identity, and calls `ResumeThread` only after those steps succeed.
- No user-mode child code executes before Job assignment. Assignment failure leaves the primary thread suspended and triggers bounded exact-handle termination and cleanup.
- Assignment failure is a launch failure. Rollback must positively confirm direct-child exit and close the Job only when cleanup has been confirmed; cleanup failure is surfaced rather than silently ignored.
- Normal terminate calls `TerminateJobObject`. `wait_exit()` waits on the retained process HANDLE and closes the Job handle only after the direct child is signaled; `KILL_ON_JOB_CLOSE` then also terminates any remaining assigned descendants.
- The injectable Job API seam permits unit tests to exercise ordering and failure semantics without native process creation. Native Job Object calls still require owner-run Windows validation.
- Current scope does not configure breakaway flags; descendants must not opt out of the Job. Nested/parent Job restrictions and assignment failure are fail-closed.
- No operational Start/Stop wiring or Gateway composition is introduced by this contract.
