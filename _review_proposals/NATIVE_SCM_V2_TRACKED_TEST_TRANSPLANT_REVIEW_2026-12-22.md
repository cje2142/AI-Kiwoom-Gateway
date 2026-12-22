# Native SCM v2 tracked-test transplant review

Date: 2026-12-22
Repository: `cje2142/AI-Kiwoom-Gateway`

## Evidence reviewed

- Issue #229 owner-run Native SCM v2 result: comment #7944012085.
- Source proposal commit: `d1c5440c6d577fbcf053bc19a5fd18ed14687000`.
- Source proposal path: `_review_proposals/v2/test_g1_native_scm_status_contract_proposal.py`.
- Source proposal blob: `f274b4add96803c589f9b27cd804ffee468602dd`.
- Owner Windows evidence: Python 3.12.10; verified Git blob match; SHA-256 `46D443BD8B6F9CC0DF959A00088599CE0D32654D23976A3013F764E0995578BD`; py_compile PASS; pytest 3 passed in 0.05s, exit 0.
- Tracked-test baseline commit: `045b2dc4e2680d84dc3d1e5250efc2202b252c1e`.
- Existing tracked file: `08_Tests/unit/runtime/test_g1_native_scm_status_contract.py`; original blob `d504e74e487a2e3fd2d9156f4d6203e7f36bc239`; 171 lines.

## Proposed replacement content

The candidate at the tracked test path is copied byte-for-byte from the owner-verified v2 proposal (source blob `f274b4add96803c589f9b27cd804ffee468602dd`; 319 lines). It contains the three owner-tested R03 cases:

1. `test_native_scm_success_reports_full_stop_transition`
2. `test_native_scm_stop_failure_reports_nonzero_service_exit`
3. `test_native_scm_start_failure_reports_nonzero_exit_without_running`

The newer harness retains the exact HandlerEx callback, waits until RUNNING then delivers STOP from a separate real worker thread, substitutes only the production module's `service.threading` reference (not the shared global threading module), validates the full state transition and dispatcher completion, and checks that failure diagnostics are reported before STOPPED.

## Review-only constraints

- This new branch is intended to be created from `045b2dc4e2680d84dc3d1e5250efc2202b252c1e`; the existing `test/g1-static-contract-regressions-20261222` branch remains untouched.
- Only two paths are proposed: the existing target test path as replacement candidate, plus this review memo.
- The transplanted path still needs a fresh owner-run exact-HEAD `py_compile` and pytest run before acceptance.
- This is a mocked Win32 SCM contract test, not real SCM/service or production readiness evidence.
- No production code, PR, main, service/SCM controls, Adapter/Consumer, DB/WAL/SHM/Raw/Cursor, Actions or trading operations.

Overall G1 remains PARTIAL / HOLD.
