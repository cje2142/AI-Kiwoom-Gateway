# R05 PID Exit Contract — test-only proposal (2026-12-22)

## Purpose
Specify the missing Stop-command PID/process-exit proof without changing production source or executing host service/process controls.

## Immutable review boundary
- Parent/base candidate: `fix/g1-scm-sequence-stop-guard-20261222`
- Parent HEAD: `6009fe905140154bd119f60ad508dbfd2979fd3e`
- Review branch: `review/g1-r04-r05-mock-validation-20261222`
- This file is a test contract only. It does not implement R05 and does not authorize a production source change.
- Do not modify PR #249/#253/#254, main, the Stop candidate branch, the G1 static regression branch, or any existing worktree.
- No GitHub Actions, SCM/service commands, Adapter/Consumer probes, network calls, DB/WAL/SHM/Raw/Cursor/SQLite access, Activation/IdentityFile/ACL/ImagePath writes, host PID enumeration/opening, process termination, or orders.

## Required Stop success contract
A Stop command may report `PROCESS_EXIT_CONFIRMED` only when all evidence below belongs to the exact named SCM service and the same pre-stop process instance:
1. Immediately before requesting Stop, SCM reports the expected service identity and state Running.
2. The pre-stop SCM `ProcessId` is a positive integer.
3. A process handle/object for that exact PID is acquired and its process identity/creation time is captured where available, so PID reuse cannot silently satisfy the check.
4. Stop is requested only through the named SCM service. The implementation must never kill the process directly.
5. SCM reaches Stopped within the bounded wait.
6. The captured original process instance reports exited within the bounded process-exit wait.
7. A fresh SCM query reports state Stopped and `ProcessId=0`.
8. The three facts — initial PID snapshot, original-process exit, final SCM Stopped/PID=0 — are correlated in one result.

SCM Stopped alone is not process-exit proof. The final result should distinguish at least:
- `PROCESS_EXIT_CONFIRMED`: every condition above is true.
- `STOP_UNCONFIRMED` or a stable fail-closed error: one or more conditions cannot be proven.

## Mandatory fake-only cases
Use fake service, CIM, process-handle, clock/wait and Stop-Service objects. No real host process may be opened or controlled.

| Case | Fake observations | Expected disposition |
|---|---|---|
| Clean stop | initial PID > 0; Stop requested once; SCM Stopped; original handle exited; final PID=0 | PROCESS_EXIT_CONFIRMED |
| SCM stopped, PID remains | Stopped; final PID nonzero | STOP_UNCONFIRMED |
| Original process remains alive | SCM Stopped/PID=0; captured original handle alive until timeout | STOP_UNCONFIRMED |
| No initial PID | Running but ProcessId <= 0 | Fail before Stop-Service |
| Process lookup unavailable | Running with positive PID, but exact process handle cannot be acquired | Fail before or immediately after Stop; never claim confirmed |
| PID changes | final SCM PID is neither 0 nor the original PID while service is expected stopped | STOP_UNCONFIRMED |
| SCM wait timeout | WaitForStatus throws/times out | STOP_UNCONFIRMED |
| SCM re-query failure | final Get-CimInstance/Get-Service fails | STOP_UNCONFIRMED |
| Contradictory result | SCM says Stopped/PID=0 but original captured handle still alive | STOP_UNCONFIRMED |

Every negative case must assert:
- No `Stop-Process`, `taskkill`, `TerminateProcess`, or equivalent is called.
- No different PID is opened or controlled.
- No negative case returns `PROCESS_EXIT_CONFIRMED`.
- Diagnostic output preserves the initial PID, observed SCM state/PID, and which proof failed, without exposing unrelated process data.

## Test seam decision
The current Stop script has no isolated PID-exit helper boundary. Adding a test against the current script would either assert behavior it does not implement or duplicate unrelated manager logic.

After a separate production-source design approval, the preferred seam is a small helper that receives injected functions/objects for:
- querying the named service and its Win32_Service ProcessId;
- acquiring the already identified original process handle;
- requesting Stop through the named service;
- waiting for SCM state and original handle exit;
- re-querying the same service.

The helper must not own a process-kill operation. Its inputs/outputs should be deterministic and fakeable. The manager's existing activation-refresh path must not be imported or invoked because it is coupled to Adapter status and database metadata work.

## Execution acceptance sequence
1. Review and approve the production seam separately; this document alone does not authorize it.
2. Add focused fake-only tests on a separate test branch or explicitly approved review branch.
3. Run `python -m py_compile` on only the new test file.
4. Run only the new focused pytest file on owner Windows with a unique new `--basetemp`.
5. Record exact branch/HEAD, Python and pytest versions, complete output, and exit code.
6. Verify the diff contains only the approved test file; preserve all temp/log/untracked artifacts.
7. Append exact owner-run evidence to Issue #229. Do not claim R05 PASS from this proposal.

## Current disposition
- R04: source-level protection exists in the Stop candidate and existing S2/R8 mock cases cover selected related behaviors; full R04 matrix is not certified by those results.
- R05: OPEN / NOT PROVEN. Stop script currently waits for SCM Stopped but does not capture/verify the original PID exit or final ProcessId=0.
- This file adds a test contract only. It is not a test run, implementation, deployment, or production readiness evidence.
- G1 remains PARTIAL / HOLD. Production Operational Readiness remains NOT ESTABLISHED.
