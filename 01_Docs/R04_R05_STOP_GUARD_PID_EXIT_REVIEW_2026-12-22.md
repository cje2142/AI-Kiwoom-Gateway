# R04/R05 Stop Guard and PID Exit Review — 2026-12-22

## Scope and immutable baseline
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Parent candidate: `fix/g1-scm-sequence-stop-guard-20261222`
- Parent HEAD: `6009fe905140154bd119f60ad508dbfd2979fd3e`
- Review-only branch: `review/g1-r04-r05-mock-validation-20261222`
- No production implementation changes are authorized by this review.
- Do not modify PR #249/#253/#254, main, the candidate branch, or the G1 static regression branch.
- No GitHub Actions, real SCM/service controls, Adapter/Consumer probes, network calls, DB/WAL/SHM/Raw/Cursor/SQLite access, activation/identity/config changes, process termination, or orders.

## Existing coverage (reuse; do not duplicate)
- Existing `test_stop_storage_ingestion_host_contract.py` has two source-text tests for entrypoint marker, activation switches/hash check, missing/reparse checks, and ordering before `Stop-Service`.
- Existing `manage_storage_ingestion_host.ps1` has a separate activation-refresh flow that captures the old service PID/process, requests Stop, waits for process exit, then re-queries SCM and checks `Stopped` plus `ProcessId=0`. This path also performs Adapter and DB metadata work and is not safe to execute for this test slice.
- Existing `test_storage_host_service.py` tests Python runtime lifecycle state ordering and graceful Host stop failure. It does not prove PowerShell Stop command-level PID exit semantics.
- `stop_storage_ingestion_host.ps1` currently checks service account, entrypoint substring, activation file SHA pin, and ReparsePoint; after Stop-Service it waits on ServiceController `Stopped` and reports `decision='STOPPED'`. It does not snapshot/check service PID or process exit.
- Existing R04 tests are not behavioral PowerShell negative-path tests; existing R05 tests do not establish Stop-script process-exit proof.

## R04 — additional isolated contract coverage
Test only the Stop script in an isolated PowerShell child process with a temporary repository/config/activation file tree. Mock all host-facing commands before dot-sourcing/invoking the script:
- `Get-Service`
- `Get-CimInstance`
- `Get-Item` where required
- `Get-FileHash`
- `Stop-Service`
- `Test-Path` only if needed, but prefer real temp files for file existence
- No command may reach real SCM or host processes.

Cases:
1. Wrong service account -> throw/refuse; mock Stop-Service call count remains zero.
2. Wrong/missing entrypoint in ImagePath -> throw/refuse; Stop-Service count zero.
3. Missing activation switches / malformed hash / duplicate or ambiguous activation switches -> throw/refuse; Stop-Service count zero.
4. Missing activation file -> throw/refuse; Stop-Service count zero.
5. Reparse activation file -> throw/refuse; Stop-Service count zero. Use a safe temp symlink only if Windows permissions support it; otherwise pass a mocked file item with ReparsePoint attributes.
6. Hash mismatch -> throw/refuse; Stop-Service count zero.
7. Valid pinned service -> Stop-Service is called exactly once for the configured named service only; `process_termination_performed` remains false. This is still a fully mocked path, not a service test.
The full executable/argument parser contract must be reviewed carefully: substring matching for `storage_host_service_entrypoint.py` alone is not sufficient to identify the executable or prove exact argument occurrence. Any duplicate/extra argument behavior should be explicitly specified before being tested; do not silently assume a particular policy.

## R05 — distinct PID exit behavior
Do not copy the manager script's whole flow. Isolate only the required Stop result semantics into fake service/process objects, or test a pure helper if one exists/is approved separately.
Required cases:
1. Clean stop: initial PID > 0, SCM transitions to Stopped, post-stop SCM ProcessId=0, captured original process handle reports exited -> confirmed stop result.
2. PID remains nonzero after Stopped -> blocked/exception; never return confirmed stop.
3. Original process handle remains alive despite SCM Stopped/PID=0 -> blocked/timeout; never claim confirmed exit.
4. Original PID unavailable at pre-stop snapshot while service was Running -> fail closed or explicitly classify as unproven; never silently treat as confirmed exit.
5. SCM WaitForStatus timeout/exception -> blocked; preserve diagnostic/evidence and do not reclassify as success.
6. SCM re-query fails or returns inconsistent state/PID -> blocked.
No real process is started or killed. No PID is opened from the host. Fake process handles are test objects only.

## Test implementation boundary
- Prefer a new test file in this review branch, not edits to the original candidate branch.
- Potential separate file: `08_Tests/unit/ops/test_stop_storage_ingestion_host_r04_r05_mocks.py`; create it only after confirming available test infrastructure and source invocation patterns.
- Avoid duplicating the two existing source-text tests or `test_storage_host_service.py` lifecycle tests.
- The PowerShell harness must use a child process whose command scope overrides all SCM/process controls and asserts a zero real-command call count.
- Run Python py_compile first, then only the new isolated pytest file on owner Windows, with unique `--basetemp`, full transcript, exit code and exact HEAD.
- A PASS on fakes establishes only mock-contract correctness. It does not prove real SCM behavior or production readiness.

## Current disposition
- R04: partial implementation exists; current test evidence insufficient for behavioral refusal matrix.
- R05: Stop command's success result lacks direct PID/process-exit proof; manager's separate activation-refresh checks are not equivalent to Stop command evidence.
- G1 remains PARTIAL / HOLD.
- Production Operational Readiness remains NOT ESTABLISHED.