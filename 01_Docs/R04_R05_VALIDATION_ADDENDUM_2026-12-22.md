# R04/R05 Validation Addendum — reuse and non-duplication

## Accepted existing evidence reused
- Mock SCM R8: Issue #229 comment #7937862117 — exact Windows HEAD `ee7935d6a604364833c3fe6452fbba98d1098903`, `py_compile` PASS, 9 passed in 9.78s, `PYTEST_EXIT_CODE=0`.
- Mock SCM R8 integrity: Issue #229 comment #7937920747 — one test-only file added versus S2 baseline `ecda39bf3e93280ae0ff9864aa8bd67e122fb5c1`; `git diff --check` PASS; untracked pytest temp retained.
- This proves the mock harness works for its covered Start/Status/Stop cases. It is not live SCM evidence and contains no process-exit proof.

## Existing Mock SCM test names (must not duplicate)
- `test_python_source_parses`
- `test_start_success_and_already_running_are_mocked`
- `test_start_rejects_wrong_account_and_invalid_activation`
- `test_start_and_wait_failures_propagate_from_mocks`
- `test_status_ready_missing_and_invalid_are_mocked`
- `test_status_cim_failure_never_reports_ready`
- `test_stop_describe_only_and_stop_failure_are_mocked`
- `test_stop_rejects_wrong_image_path_before_mock_stop`
- `test_scripts_and_contract_module_parse_without_execution`

## R04 disposition
- R04-S2 shared strict ImagePath contract and existing mock SCM negative path coverage are already represented by S2/R8 evidence. Do not copy their tests into this branch.
- The earlier `fix/g1-scm-sequence-stop-guard-20261222` candidate's two static Stop contract tests can remain a separate candidate, but they add no behavioral Windows result.
- Remaining R04 question is whether the stop-specific candidate's extra service account / ImagePath / Activation pin checks are actually executed before Stop-Service. Existing R8 may already exercise wrong ImagePath, Stop-Service failure and DescribeOnly on a later shared-contract implementation; compare exact script/parser/test versions before adding tests. Do not automatically graft the S2 parser branch into the older stop-candidate.
- Any R04 residual tests must cover only behavior not already covered by R8 and use the newer shared contract only if that exact source is the intended target.

## R05 dedicated gap
- No function among the R8 test file names proves PID capture before Stop, original process-handle termination, post-stop SCM ProcessId=0, or fail-closed handling when process exit is unconfirmed.
- The manager script's PID wait is part of activation refresh and is coupled to Adapter /status + DB metadata. It is not invoked in this review because doing so would cross the safety boundary.
- A separate Stop command should distinguish `SCM_STOPPED` from `PROCESS_EXIT_CONFIRMED`; successful result should require both original process handle signaled and SCM ProcessId=0, with a pre-stop PID snapshot tied to the service identity.
- If a stop attempt begins with Running service but ProcessId <= 0, process lookup fails, or service PID changes unexpectedly, return blocked/unconfirmed rather than silently claiming exit.
- If the host's existing process handle continues to report alive past a bounded timeout, stop result must be blocked and retain diagnostics. Do not call Stop-Process/TerminateProcess.
- If SCM state reports Stopped and PID=0 but the original process object has not exited, treat as contradictory and block.

## Implementation/test decision
- No production code patch is authored on this review branch at this stage. The base Stop script lacks a PID/process confirmation seam; introducing one is a production-source change and requires an explicit code-change review after this test contract is approved.
- The added test should target a pure/fakeable helper boundary and should not execute `stop_storage_ingestion_host.ps1` against the host. Test double only; no host PID enumeration/open/process control.
- Suggested distinct file after source seam is approved: `08_Tests/unit/ops/test_stop_storage_ingestion_host_pid_exit_contract.py`.
- Cases: clean exit; PID remains nonzero; original process handle remains alive; no initial PID; changed PID; SCM timeout; SCM re-query exception; inconsistent state. Assert only clean-exit case reports confirmed stop.
- First `py_compile`; then owner Windows focused pytest using a unique new `--basetemp`; preserve all earlier worktrees and temp artifacts. Record exact test HEAD, command, complete output and exit code.

## Current result
- R04: existing S2/R8 evidence reused; older stop-guard candidate's tests are only static and lack Windows execution evidence.
- R05: **OPEN / NOT PROVEN**. No existing R8 tests supply the required PID/process-exit semantics.
- No PR or GitHub Actions. No production source, PR, main, runtime, SCM/service, Adapter/Consumer, process, Activation, DB or order activity.