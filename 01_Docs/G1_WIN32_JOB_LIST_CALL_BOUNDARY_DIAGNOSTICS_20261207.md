# G1 Win32 Job List Call-Boundary Diagnostic Plan

**Status:** diagnostic-only; no production behavior changes  
**Parent implementation:** PR #238 head `621e44e60beef8325adbc8efdd3f47e9e74ff273`  
**Branch:** `research/g1-job-list-call-boundary-diagnostics-20261207`

## Purpose

Capture the native Win32 call boundary for the existing `STARTUPINFOEXW` + `EXTENDED_STARTUPINFO_PRESENT` + `PROC_THREAD_ATTRIBUTE_JOB_LIST` path. The previous plain `STARTUPINFOW` baseline proved that a suspended process can be created without the extended startup structure, but it does not establish Job membership.

This diagnostic must identify the first failing API and retain the native error/result values. It must not be interpreted as lifecycle validation.

## Required observations

1. `InitializeProcThreadAttributeList`
   - Size-query return value, `ctypes.get_last_error()`, requested attribute count, returned buffer size.
   - Initialization return value and error.
   - Attribute-list pointer address and allocated backing-buffer address/size; backing storage remains strongly referenced through `DeleteProcThreadAttributeList`.

2. `UpdateProcThreadAttribute`
   - Attribute key `PROC_THREAD_ATTRIBUTE_JOB_LIST` (0x0002000D), flags, pointer address, byte count, Job handle value.
   - Return value and immediate `ctypes.get_last_error()`.
   - The one-element Job handle array remains strongly referenced until the attribute list is deleted.

3. `CreateProcessW`
   - Actual flags, including `CREATE_SUSPENDED`, `CREATE_NEW_PROCESS_GROUP`, and `EXTENDED_STARTUPINFO_PRESENT`.
   - `STARTUPINFOEXW.cb`, `sizeof(STARTUPINFOEXW)`, `sizeof(STARTUPINFOW)`, `lpAttributeList` pointer, `bInheritHandles`, standard-handle numeric values, executable, command line, cwd, and whether a Unicode environment block was supplied.
   - Return value and immediate last-error value, plus returned process/thread handles and PID only on success.

4. `IsProcessInJob`
   - Return value, immediate last-error value, output BOOL, process handle, and Job handle.
   - Distinguish API-call failure from API success with membership FALSE. The last-error value is meaningful only when the API return is FALSE.

## Execution protocol

- Run only on the user's Windows validation machine, on the exact diagnostic branch HEAD.
- Use a harmless child process that sleeps briefly; no Gateway, Adapter, Consumer, OCX, market capture, production storage, cursor, or order path.
- Do not resume a child unless the diagnostic has positively confirmed Job membership. On a failed check, terminate/confirm cleanup of the diagnostic Job and close handles.
- Save observations to a temporary JSON artifact outside the repository; do not write user paths, secrets, or environment values into the report.
- Do not execute GitHub Actions.

## Interpretation

- Failure at attribute-list initialization: focus on size query, capacity, pointer/size and API declaration.
- Failure at `UpdateProcThreadAttribute`: focus on attribute identifier/value layout, Job handle validity, and attribute-list lifetime.
- Failure at `CreateProcessW`: interpret its immediate error together with the recorded extended startup structure, attribute pointer, inherit flag and handle values.
- `CreateProcessW` succeeds but `IsProcessInJob` returns FALSE: Job List attribute was not applied to that process; do not resume it and do not claim G1 lifecycle success.
- `IsProcessInJob` itself returns FALSE: use the immediate last-error to distinguish API failure from a successful membership-negative answer.

## Non-goals / safety

This branch is not a production fix and must not be merged. It must not alter `main`, PR #238, Gateway service composition, startup/shutdown behavior, production storage, cursor, real-time capture, or order execution. Existing PRs #238–#240 remain open and unchanged.
