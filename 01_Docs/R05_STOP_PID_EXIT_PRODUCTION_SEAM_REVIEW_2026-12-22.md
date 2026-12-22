# R05 Stop PID Exit — production seam review (2026-12-22)

## Exact baseline
- Review base: `991896c214b8d1f552fb532b321563656f041006`
- Stop candidate: `fix/g1-scm-sequence-stop-guard-20261222` at `6009fe905140154bd119f60ad508dbfd2979fd3e`
- Stop script blob: `0d60e8d29a90f18aaff7bd07db808e6794dcee75`
- Current Stop reports STOPPED after ServiceController reaches Stopped. It does not prove original PID exit or final SCM ProcessId=0.
- Manager's existing stop block is excluded: it is an activation-refresh route coupled to Adapter /status and DB metadata checks.

## Review findings and required design
The PID exit requirement is sound. The test seam must not treat a numeric PID as process identity. The exact pre-stop process handle must be retained throughout the wait, with PID and process creation identity captured while that handle is open. Reopening a PID after Stop is insufficient because of PID reuse.

Add a small private helper local to the Stop command or an adjacent narrow module. Do not import or invoke the manager script. Its dependency surface may expose:
- `GetNamedServiceSnapshot(fixedServiceName)`: fresh SCM state, service name and Win32_Service ProcessId for exactly `AIKiwoomStorageHost`.
- `OpenOriginalProcess(initialPid)`: exact PID only, minimum query/synchronize rights, no enumeration.
- `GetOriginalProcessIdentity(handle)`: PID + creation identity from that retained handle.
- `RequestNamedServiceStop(fixedServiceName)`: one Stop-Service request only.
- `WaitForScmStopped(fixedServiceName, boundedTimeout)`.
- `WaitForOriginalProcessExit(retainedHandle, boundedTimeout)`.
- `GetFinalNamedServiceSnapshot(fixedServiceName)`: fresh same-service query.

There is no kill/terminate callback in the dependency interface. No arbitrary service name may be passed by caller.

## Result contract
- `PROCESS_EXIT_CONFIRMED`: initial service Running, exact PID > 0, handle for that process instance captured, Stop requested once, SCM reaches Stopped, retained handle signals exit, and final same-service snapshot is Stopped with ProcessId=0.
- `STOP_UNCONFIRMED`: every missing, timed-out, failed or contradictory proof. Preserve a stable proof stage and initial PID in diagnostics.
- `ALREADY_STOPPED`: only when the same service is Stopped and a fresh ProcessId=0 is observed; this does not claim this invocation observed process exit.
- `NOT_INSTALLED`: only when service absence is authoritatively established. SCM query errors are not absence.
- Stop-Service errors must never be swallowed or converted to success.

## Fake-only matrix
1. clean exit -> PROCESS_EXIT_CONFIRMED;
2. Running with PID <= 0 -> STOP_UNCONFIRMED before Stop;
3. process handle unavailable -> STOP_UNCONFIRMED before Stop;
4. handle PID or creation identity mismatch -> STOP_UNCONFIRMED before Stop;
5. Stop-Service error -> STOP_UNCONFIRMED;
6. SCM wait timeout/exception -> STOP_UNCONFIRMED;
7. retained original handle remains unsignaled -> STOP_UNCONFIRMED;
8. final SCM query fails -> STOP_UNCONFIRMED;
9. final state not Stopped -> STOP_UNCONFIRMED;
10. final ProcessId nonzero, including changed PID -> STOP_UNCONFIRMED;
11. original handle signaled but SCM still Running/StartPending -> STOP_UNCONFIRMED;
12. SCM Stopped/PID=0 while original handle remains unsignaled -> STOP_UNCONFIRMED;
13. service name/identity changes across snapshots -> STOP_UNCONFIRMED.

Negative cases assert no confirmation token, Stop requested at most once, no process kill API, and diagnostic contains initial PID + proof stage only (no unrelated process details).

## Resource and compatibility requirements
- Bounded SCM and process waits; tests inject a fake wait/clock and do not sleep.
- Retained process handle deterministically disposed in finally on every path.
- No retries against a different PID and no forced termination.
- DescribeOnly performs validation but does not open a process handle or request Stop.
- Already-Stopped path does not open a process handle.
- Preserve current JSON fields where possible; add explicit `process_exit_confirmed`, `initial_service_pid`, `stop_proof_stage`. Do not let `host_stopped` imply process exit unless its semantics are explicitly changed.
- Before altering `decision='STOPPED'`, search all tracked consumers and tests for string/field dependencies. Add compatibility only if it does not misrepresent PID proof.
- Add a static guard proving the helper has no kill/terminate capability.
- Document Win32 process-handle API, minimum rights, creation-time source, wait result/error mapping and close semantics.

## Approval disposition
**Design review: APPROVED WITH CONDITIONS.** This approves only the shape and invariants of the private injectable helper. It does not authorize changing production code.
Conditions before implementation:
1. Complete exact search for `STOPPED` / `host_stopped` consumers.
2. Select and document the Windows handle primitive and error mapping.
3. Verify DescribeOnly / AlreadyStopped avoid process handle acquisition.
4. Add no-kill static guard and full fake-only test matrix.
5. Keep R05 tests independent of SCM/service/process APIs on host.
6. Obtain an explicit production-patch approval after this checklist and exact diff are presented.

Production source remains unchanged. R05 remains NOT PROVEN until focused owner Windows tests and separately authorized operational proof. G1 remains PARTIAL / HOLD.
