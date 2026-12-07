# Windows Storage Host Process Adapter v0.1

Status: Draft / local verification required / not wired to operational entrypoints

## Scope
This implementation adds two concrete adapters behind the previously reviewed inert contracts:

- `WindowsProcessBackend`: starts an explicitly configured absolute `.exe` using `subprocess.Popen(shell=False)`, a dedicated process group, no shell, and an operator-supplied environment. It retains its own Popen object and refuses to terminate a process unless the process identity still matches the handle it launched.
- `WindowsOwnerRecordStore`: stores schema-versioned JSON using Win32 `CreateFileW(CREATE_NEW)` for atomic create-if-absent, a persistent inter-process `LockFileEx` coordination file for create/read/remove, bounded native handle reads, and conditional tombstone release only when the stored record equals the expected record.

## Identity contract
The backend obtains PID, Windows process creation time, and image path from a process handle. It attaches the configured argv/cwd fingerprint only to the process launched by that exact backend instance. It does not infer a command fingerprint for a foreign process and does not adopt/terminate foreign processes based on a PID or owner file. Foreign command-line verification requires a separately reviewed native query/authorization design.

## Safety properties
- Construction does not launch processes or create directories/files.
- Non-Windows construction fails closed.
- Executable and working directory must be absolute; the executable must be `.exe`.
- Launch uses `shell=False`, disabled stdin/stdout/stderr inheritance, and `CREATE_NEW_PROCESS_GROUP`.
- Termination rechecks PID + creation time + executable through the retained Popen process HANDLE and calls `TerminateProcess` on that handle, not `taskkill`, `Popen.terminate()` or a newly opened PID handle. Command fingerprint is bound to the exact argv/cwd used by this backend instance; foreign processes cannot be adopted.
- Owner directory must already exist; it is never created by the adapter.
- Owner records use bounded reads and schema checks. Malformed/stale/mismatched files are preserved for manual reconciliation.
- Create, read, and exact-match release share the same persistent OS file lock. Acquisition itself uses `CREATE_NEW`; a competing owner receives `False`.
- The adapter never changes ACLs, deletes stale owner records, opens SQLite, accesses Adapter/Consumer, or invokes Gateway scripts.

## Limitations / remaining evidence
- The parent directory ACL, owner identity and storage volume must be provisioned and separately verified by the operator. This module does not grant or change ACLs.
- The retained Popen handle controls the direct child only. Windows Job Object process-tree assignment and kill-on-close containment remain unimplemented; child process descendants are not yet guaranteed to be contained.
- Native process command-line verification for pre-existing/foreign processes is not implemented; those records remain unadoptable.
- The adapters have not yet been run on the owner's Windows environment. The added tests are Windows-only filesystem/process-adapter tests and must be run locally at the exact PR head.
- This is not approval to wire Start/Stop scripts, instantiate Runtime/Host, launch the Gateway, access production storage, or activate a live session.

## Required next owner validation
Run the adapter test file together with the existing focused G1 suite, compileall and diff-check on the exact PR head. The Windows-only adapter tests must execute (not skip) on Windows. Record the exact head and test summary.


## Job Object lifecycle contract — draft implementation checkpoint

- Each WindowsProcessBackend launch creates an unnamed Job Object with JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE.
- The direct child is assigned to that Job before launch() returns its ProcessIdentity and before the Supervisor can publish Host readiness.
- Assignment failure is a launch failure. Rollback must positively confirm direct-child exit and close the Job only when cleanup has been confirmed; cleanup failure is surfaced rather than silently ignored.
- Normal terminate calls TerminateJobObject. wait_exit() closes the Job handle only after Popen confirms the direct child exited; KILL_ON_JOB_CLOSE then also terminates any remaining assigned descendants.
- The injectable Job API seam permits unit tests to exercise ordering and failure semantics without native process creation. Native Job Object calls still require owner-run Windows validation.
- Current scope does not configure breakaway flags; descendants must not opt out of the Job. Nested/parent Job restrictions and assignment failure are fail-closed.
- No operational Start/Stop wiring or Gateway composition is introduced by this contract.
