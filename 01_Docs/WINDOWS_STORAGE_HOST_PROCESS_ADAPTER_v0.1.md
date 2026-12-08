# Windows Storage Host Process Adapter v0.1

Status: Draft / owner Windows validation required / not wired to operational entrypoints

## Scope

- `WindowsProcessBackend` creates a kill-on-close Job Object first, then creates the child suspended with `PROC_THREAD_ATTRIBUTE_JOB_LIST` in `STARTUPINFOEXW`. The Job handle array and attribute-list buffer remain alive until `DeleteProcThreadAttributeList`.
- The child is not resumed until `IsProcessInJob(process_handle, job_handle)` confirms membership and the retained process-handle identity check passes.
- `WindowsOwnerRecordStore` uses Win32 `CreateFileW(CREATE_NEW)` for atomic create-if-absent, a persistent inter-process `LockFileEx` coordination file, bounded native handle reads, opened-handle reparse-point rejection, schema validation and conditional exact-record tombstone release.

## Windows platform contract

- `PROC_THREAD_ATTRIBUTE_JOB_LIST` is documented for Windows 10 and newer / Windows Server 2016 and newer. The backend relies on that minimum supported platform for creation-time Job membership; unsupported versions or invalid/nested Job conditions must fail closed before the child thread resumes.
- The Job uses `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` only. It does not enable `JOB_OBJECT_LIMIT_BREAKAWAY_OK` or `JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK`.
- The child is created with `CREATE_SUSPENDED` and `EXTENDED_STARTUPINFO_PRESENT`; `IsProcessInJob` is checked before `ResumeThread`.
- `PROC_THREAD_ATTRIBUTE_JOB_LIST` supplies Job handles to be assigned to the new process, and `CREATE_SUSPENDED` prevents its primary thread from running until the caller resumes it. The API references do not specify all-or-nothing rollback if the creator is forcibly terminated while `CreateProcessW` itself is in flight.
- Windows documents that process termination closes that process's kernel handles, but does not itself terminate child processes. Windows separately documents that closing the last handle to a Job configured with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` terminates processes already associated with that Job. Together, these rules cover a child whose Job membership is established before the creator dies, provided this backend's Job handle is the last open Job handle.
- They do not establish what happens if the creator is terminated while process creation and Job association are still in flight. The public contract does not prove that no unassigned child can survive that interruption. Record this case as **NOT PROVEN**; keep `parent_crash_containment_proven = False` and both the supervisor and backend public launch guards enabled. Do not infer an atomicity guarantee from successful ordinary runs or repeated race tests.

## Identity contract

The backend obtains PID, Windows process creation time and image path from a process handle. It attaches the configured argv/cwd fingerprint only to the process launched by that exact backend instance. It does not infer a command fingerprint for a foreign process and does not adopt/terminate foreign processes based on a PID or owner file.

## Lifecycle and cleanup contract

- Job creation precedes process creation.
- `PROC_THREAD_ATTRIBUTE_JOB_LIST` joins the new process to the Job during process creation. The primary thread remains suspended until `IsProcessInJob` and process identity validation pass.
- No user-mode child instruction is allowed to run before Job membership is checked.
- Startup rollback terminates the Job, waits for the retained direct-child process handle to become signaled, and independently waits for Job `ActiveProcesses == 0`. If either condition cannot be confirmed before its deadline, the backend retains Job/process/thread handles and reports cleanup unresolved.
- Normal termination calls `TerminateJobObject`. `wait_exit()` returns true only after the direct child is signaled **and** Job `ActiveProcesses == 0`; only then is the Job handle closed. Supervisor owner-record release therefore cannot follow a root-child exit while descendants remain in the Job.
- A failed `TerminateJobObject`, Job accounting query, process wait or Job close is surfaced. The backend must not discard retained handles or claim successful exit/cleanup on these failures.
- The Owner Record directory must already exist. The adapter never changes ACLs, deletes stale records, opens SQLite, accesses Adapter/Consumer or invokes Gateway scripts.

## Native semantics / evidence limits

- Microsoft documents that ordinary child processes created by a process in a Job are associated with that Job by default, unless breakaway limits are enabled.
- The Windows-only integration test starts only a harmless Python test process which creates one harmless Python descendant. It must observe both in Job accounting, call `TerminateJobObject`, and confirm the Job reaches zero active processes.
- Fake API tests prove call ordering and fail-closed state handling only. They are not evidence of native kernel behavior.
- Microsoft API references used for this boundary: [`UpdateProcThreadAttribute` (`PROC_THREAD_ATTRIBUTE_JOB_LIST`)](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute), [Job Objects (`KILL_ON_JOB_CLOSE`)](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects), and [Terminating a Process (handle closure and child behavior)](https://learn.microsoft.com/en-us/windows/win32/procthread/terminating-a-process). They describe the component behaviors above, but not transactional rollback of a `CreateProcessW` call interrupted by forced creator termination.
- The backend's public `launch()` method rejects startup before creating a Job or child while this property is false. The lower-level launch implementation exists for focused adapter testing and is not an operational entrypoint. The supervisor independently rejects the same backend before owner-store I/O.
- Formal proof for that in-flight interruption requires either authoritative Windows engineering confirmation for the supported OS builds or an independently owned launch-supervision boundary that prevents the Gateway process from owning the vulnerable `CreateProcessW` call. Neither is present in this adapter. This remains NOT PROVEN, so operational launch stays fail-closed.
- The parent directory ACL, owner identity and storage volume must be provisioned and separately verified by the operator.
- No foreign-process adoption, process command-line inspection for pre-existing processes, production composition, Gateway launcher wiring, Start/Stop activation, production storage access, Adapter/OCX operation or live session is authorized.

## Required owner validation

On a supported Windows 10+ / Server 2016+ environment, at the exact PR HEAD:
1. Run the adapter test file. Windows-native process/Job tests must execute, not skip.
2. Confirm ABI sizes/offsets for Job accounting and extended limit structures.
3. Confirm a harmless root + descendant both appear in Job ActiveProcesses before termination.
4. Confirm `TerminateJobObject` followed by bounded wait reaches direct-child signaled and Job ActiveProcesses zero.
5. Confirm Job/Process handles remain retained on injected termination, accounting, wait and close failures.
6. Run the seven-file G1 focused suite, compileall, diff-check, exact-HEAD assertion and clean detached worktree.

## Operational boundary

This adapter is not wired to Storage Host Ops entrypoints. Start/Stop scripts remain fail-closed. No Runtime/Host is constructed by module import or adapter construction. No Gateway, Adapter, Consumer, Provider or OCX is launched. No production DB/WAL/SHM, migration, cursor bootstrap, credentials, polling, Market Capture, orders or execution path is activated.
