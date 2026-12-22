# G1 Static Contract Regression Test Plan (Isolated)

Status: test-only design branch; no production implementation changes.

## Immutable baseline and scope

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Base/starting HEAD: `499fd3274b69b4a270d84d2e8452a68b7bcb889a` (PR #249 exact head)
- Branch: `test/g1-static-contract-regressions-20261222`
- PR #249 stays Draft/Open/Unmerged; its files, head, base and metadata are out of scope.
- PR #253 stays Draft/Open/Unmerged and HOLD.
- PR #254 stays the only canonical Evidence Register.
- No GitHub Actions, no service/SCM operation, no Adapter/Consumer probe/control, no localhost/API request, no DB/WAL/SHM/Raw/Cursor/SQLite access, no Activation/IdentityFile/ACL/ImagePath/runtime change, no order or execution.

## Existing coverage inspected at PR #249 HEAD

- `08_Tests/unit/runtime/test_storage_host_service.py`: start/readiness/stop order, async factory, not-ready fail-closed, startup cleanup, graceful stop failure, non-Windows dispatch rejection.
- `08_Tests/unit/runtime/test_storage_host_service_entrypoint.py`: Activation schema/approval checks, diagnostic bounds, SCM-before-preflight, Adapter status success and sequence limits, DB metadata helper, etc.
- `08_Tests/unit/runtime/test_openapi_futures_application.py`: inert composition, deferred factory, dependency identity and capability checks.
- The branch `fix/g1-scm-sequence-stop-guard-20261222` already contains follow-up Stop ImagePath/Activation pin checks and adapter sequence window tests. It is not overwritten or merged by this work. Its tested status remains unproven until owner Windows evidence is supplied.

## Findings and test-design matrix

| ID | Concern | Existing test coverage | Additional isolated regression to design |
|---|---|---|---|
| R01 | Production entrypoint calls Activation validation with a fallback to the Activation's own SourceIdentity when current_identity is omitted; live Adapter check happens later. | Current live Adapter mismatch test exists at helper level. | Exercise the actual application_factory path with a fake Adapter client. Prove live /status is obtained before any Store Factory invocation; mismatch, unavailable endpoint, malformed SourceIdentity, bool/non-int sequence, and out-of-window sequence fail closed. Assert no DB factory/store construction on failures. Consider a contract assertion that the misleading optional current_identity fallback is removed or explicitly documented; do not mutate implementation here. |
| R02 | Status reports READY based on SCM Running + Activation validity, not live health polling. | Existing Status script code inspection only; runtime readiness handshake unit tests exist. | PowerShell isolated mock tests for Running + valid pin => READY with explicit `SCM_RUNNING_AFTER_HOST_READINESS_HANDSHAKE`; Running + invalid/missing pin => ACTIVATION_INVALID; stopped + valid pin => STOPPED; missing service => NOT_INSTALLED. Assert no Adapter endpoint or DB inspection is performed. Require output semantics not to claim a fresh health probe. |
| R03 | Runtime FAILED is mapped to native SERVICE_STOPPED with Win32ExitCode=ERROR_SERVICE_SPECIFIC_ERROR and ServiceSpecificExitCode=1; caller-visible distinction needs proof. | Runtime failure states are tested, native ctypes mapping not yet proven. | Refactor nothing in test design: fake WinDLL/advapi32/SetServiceStatus and invoke captured service-main callback. Assert normal stop sends STOPPED / Win32ExitCode=0 / specific=0; failure and timeout send STOPPED / Win32ExitCode=1066 / specific nonzero; diagnostics are written before failure status. Assert no exception escapes native callback. |
| R04 | Stop target identity validation was asymmetric in PR #249; existing follow-up branch adds ImagePath and activation pin checks. | Branch `fix/g1-scm-sequence-stop-guard-20261222` adds a two-case source-contract test. | Treat follow-up branch as separate candidate; validate missing/reparse/hash mismatch/wrong entrypoint/wrong service account refusal before Stop-Service; positive path uses named SCM service only. Do not duplicate its patch. |
| R05 | SCM STOPPED and actual process exit are separate evidence; stop script waits service state, manager path includes stronger PID check in a different flow. | Existing Stop follow-up branch adds ImagePath contract but not proven complete PID-exit evidence. | Mock service/controller/CIM/Process objects; prove STOPPED + PID=0 + old PID exited before returning confirmed stop; timeout, PID nonzero, PID still alive must return BLOCKED/throw and preserve evidence. Never kill process. |
| R06 | Start performs a reduced Activation policy precheck; Python service entrypoint is authoritative full validator. | Existing source shows comment claiming Python performs full preflight; no explicit contract test of reduced precheck boundary. | Isolated PowerShell mock tests: malformed/missing pinned Activation rejected before Start-Service; minimal Start precheck may pass only when all explicitly checked read-only flags match; Python entrypoint strict validator must be shown as authoritative downstream and service RUNNING must not be claimed before SCM handshake. Output must describe SCM start after service-side readiness handshake, not independent DB/Adapter live health. |

## Test file allocation (new files only)

1. `08_Tests/unit/ops/test_g1_status_start_contract_regressions.py`
   - R02 + R06 PowerShell mock contract tests.
   - Must execute child PowerShell with isolated mock functions and temp files only.
   - Do not import or execute actual SCM cmdlets against host state.
2. `08_Tests/unit/runtime/test_g1_native_scm_status_contract.py`
   - R03 fake WinDLL / fake advapi32 / captured callback tests.
   - Keep all Windows native APIs mocked; skip only if Python/platform constraints make the fake impossible, with reason.
3. `08_Tests/unit/runtime/test_g1_entrypoint_activation_identity_contract.py`
   - R01 app-factory ordering and fail-closed tests using fake Adapter client and fake factory boundaries.
   - No actual localhost request, DB, or Storage factory.
4. R04/R05 evidence is linked to the separate Stop guard branch and must be evaluated there before duplicating tests.

## Required test assertions

- No child process, real SCM control, service start/stop, Adapter/Consumer action, HTTP, SQLite open, or Store Factory invocation on failed preconditions.
- Each failure must identify a stable failure reason; no fallback-to-ready.
- Readiness and health are distinct concepts.
- Service failure exit status is nonzero and survives the ctypes/native boundary.
- Existing files are not edited in this design phase.

## Execution and acceptance sequence

1. Confirm branch HEAD and only-new-file paths.
2. Review test source for mock isolation and deterministic cleanup. Preserve logs/temp directories; never delete pre-existing directories.
3. Run `python -m py_compile` on only the new test files.
4. Only after compile succeeds, run focused pytest on Windows owner environment with a new unique basetemp.
5. Record exact HEAD, full output, exit code and changed paths.
6. Run `git diff --check` against baseline.
7. Append owner-run evidence to Issue #229. No PASS claim without exact local logs.

## Non-goals

- This plan does not fix implementation defects.
- It does not certify native SCM behavior or production readiness.
- It does not promote PR #249, PR #253, or PR #254.
- G1 remains PARTIAL / HOLD; Production Operational Readiness remains NOT ESTABLISHED.
