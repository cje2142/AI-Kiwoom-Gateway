# G1 test integration review — isolated sandbox

Date: 2026-12-22
Repository: `cje2142/AI-Kiwoom-Gateway`

## Baselines

- PR #249 implementation baseline: `499fd3274b69b4a270d84d2e8452a68b7bcb889a`
- Existing test-only branch: `test/g1-static-contract-regressions-20261222`
- Existing test-only branch head reviewed: `045b2dc4e2680d84dc3d1e5250efc2202b252c1e`
- This review sandbox starts from that existing test-only head and must remain separate from it.
- Native SCM proposal owner-run SHA-256: `07FD15B659D87155EAC3FB522E977F8CEBD82AB1B13F05F03DC98AC77D1478C8`
- Native SCM proposal owner-run evidence: `py_compile` PASS; Windows pytest 3 passed in 0.09s; Python 3.12.10.

## Review conclusions

### R03 — Native SCM test

**Candidate for controlled transplant, not wholesale suite replacement.** The passing proposal captures the actual `HANDLER_EX` callback passed to `RegisterServiceCtrlHandlerExW`, waits for native RUNNING status, sends `SERVICE_CONTROL_STOP` through that callback from a separate real test thread, and delegates Event.wait to a real `threading.Event`. It patches the `threading` reference only in the production module-under-test, avoiding alteration of the shared threading module used by pytest and the worker thread.

Three owner-run tests passed:
- successful START_PENDING -> RUNNING -> STOP_PENDING -> STOPPED transition;
- Stop failure publishes nonzero service-specific exit and diagnostics before STOPPED;
- startup failure publishes nonzero exit without RUNNING and attempts app cleanup.

Before transplanting this to the tracked test path, review that the test imports resolve from the repository test environment and that the fake Win32 declarations match the production ctypes contracts on the supported Windows Python build. The owner-run evidence is strong evidence for this mock contract only; it is not a real SCM integration test.

### R01 — Activation / live Adapter identity

**Do not wholesale replace.** The tracked test covers `_verify_adapter_status` with mismatched live SourceIdentity, bad state/connectivity/realtime-registration/execution flags, a behind-cursor sequence, and an unavailable Adapter client. Two strict xfails document the current Activation self-identity fallback / optional `current_identity` design gap.

However, `test_failed_live_identity_gate_never_constructs_store_factory` only calls `_verify_adapter_status` directly. It does not execute the actual `application_factory` closure and does not prove the full ordering boundary from activation validation through target/configuration preparation to Store Factory construction. The test module docstring/coverage claims should not overstate it.

Do not add bool, string, or upper retention-window AdapterSequence expectations against unchanged PR #249 implementation: `_verify_adapter_status` currently checks `isinstance(sequence, int)` and lower-than-cursor only. Python bool is an int subtype; string handling may escape as TypeError; the upper window is not enforced there. Record these as implementation gaps requiring a distinct approved production change, not as regressions that can be made to pass by altering the test.

### R02 / R06 — Status and Start PowerShell contracts

**Partial candidate only.** The tracked file includes useful static assertions and a NOT_INSTALLED child-PowerShell mock that replaces `Get-CimInstance`, blocks `Get-Service` and network use, and asserts `NOT_INSTALLED` scope flags. It does not yet cover a matrix of Running/Stopped/invalid Activation outcomes or all Start precheck negative/positive branches. Existing static assertions are source-text-coupled and should be kept narrow and clearly classified as source-contract checks rather than behavioral proof.

A future extension should build a complete isolated fixture with copied PowerShell scripts/config to temp directories and mock all commands before invoking the script. The mock must not permit real service control or network commands. Use explicit result states and assert no Adapter/DB probe. Do not use a live endpoint, actual SCM commands, or repository runtime activation data.

## Proposed integration disposition

1. Transplant the reviewed Native SCM test harness to a new proposal path first; do not overwrite the tracked file in this review phase.
2. Keep the R01 tracked tests and xfails, but amend claims/coverage only in a separately reviewed proposal; extend with a fake application-factory boundary only if every filesystem, Adapter, inspector, database, and store-factory dependency can be replaced before call.
3. Retain R02/R06 tests as partial coverage, then design additional PowerShell isolated-mock cases without invoking real service/network operations.
4. Do not include R04/R05 tests here; those remain linked to the separate Stop-guard/PID follow-up branch and need independent owner-run evidence.
5. No production source modification, no changes to existing tracked test files, no PR creation, no merge, no GitHub Actions, no service/SCM operation, no Adapter/Consumer probe, no DB/WAL/SHM/Raw/Cursor/SQLite access, no Activation/Identity/ACL/ImagePath change, and no order execution.

## Gate status

This review sandbox is a source-review and test-proposal staging area only. Native SCM mock proposal: owner-run PASS (3/3). R01: partial/known design gap. R02/R06: partial coverage. G1 remains PARTIAL / HOLD; Production Operational Readiness remains NOT ESTABLISHED.
