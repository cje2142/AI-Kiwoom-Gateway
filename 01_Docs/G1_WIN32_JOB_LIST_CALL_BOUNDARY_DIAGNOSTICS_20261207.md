# G1 Win32 Job List Call-Boundary Diagnostic

**Status:** diagnostic-only; the Python ctypes instrumentation is retired after a native access violation.  
**Parent implementation:** PR #238 head `621e44e60beef8325adbc8efdd3f47e9e74ff273`  
**Branch:** `research/g1-job-list-call-boundary-diagnostics-20261207`

## Why the diagnostic changed

The previous Python diagnostic attempted to wrap `ctypes.WinDLL` calls and forward pointer arguments through Python callables. On the owner's Windows machine, the latest run terminated with a process-level access violation (`0xC0000005`) in the Python `CreateProcessW` wrapper. That outcome is a diagnostic harness failure, not evidence about the production `PROC_THREAD_ATTRIBUTE_JOB_LIST` call.

Do not rerun the retired Python wrapper or infer a Win32 API failure from its crash.

## New method

Use `08_Tests/native/g1_job_list_call_boundary.cpp`, a separate Win32 executable. Native Win32 signatures and structures remain in C++; no Python callable is inserted into the `ctypes` call chain.

The executable must report:
- Attribute-list size-query return, immediate `GetLastError()`, requested count and returned byte size.
- Attribute-list initialization return, immediate error, allocated buffer address and size.
- `UpdateProcThreadAttribute` attribute key, flags, Job handle value, value-array address and size, return and immediate error.
- `CreateProcessW` flags, `STARTUPINFOEXW.cb`, structure sizes, `lpAttributeList`, inherit-handles flag, standard handles, executable, command line and cwd; return and immediate error.
- Returned PID/process/thread handles on successful process creation.
- `IsProcessInJob` API return, immediate error and output BOOL separately.
- Cleanup result for the suspended child and Job Object.

The harness uses a harmless short-lived child process and must fail closed: if Job membership is not positively confirmed, do not resume the primary thread. Terminate the Job, confirm cleanup, and close every acquired handle. Do not launch Gateway, Adapter, Consumer, OCX or production components.

## Build and execution

Use MSVC Developer PowerShell or a Windows SDK C++ compiler. Compile the source as a standalone console executable, run it once, and retain stdout/stderr. The owner runs the local commands. Do not execute GitHub Actions.

## Interpretation

- Attribute-list initialization failure: investigate sizing, count, backing buffer and API declaration.
- Attribute update failure: investigate attribute identifier, value-array representation, Job handle validity and list lifetime.
- Process creation failure: correlate the immediate error with actual startup structure, attribute pointer, flags and handle values.
- Process creation success followed by API-success/membership-FALSE: Job List was not applied; do not resume the process.
- `IsProcessInJob` API failure: its immediate error is separate from membership FALSE.

## Governance

This is a diagnostic-only artifact, not a production fix and not merge-ready. PR #238 production code is unchanged. Do not alter `main`, merge PRs, run Actions, activate Gateway services, use production storage/cursor/capture, or submit orders.
