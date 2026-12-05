# C4-5C-5 Evidence Record

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Pull request: [#199 — Synthetic pre-start Runner identity gate](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/199)
- Scope: Synthetic/Fake-only, inspection-only verification of pre-start Runner callback ownership and composition identity.
- Base SHA: `c552252b9d74a9c28c6ff24d9439bd487913e1a9`
- **Owner-validated exact HEAD:** `3559c36b0abb3dbd3eb49e3ac567436fcca9ef91`

## Owner-run Windows validation (2026-12-05)

Source: PowerShell transcript supplied by the project owner. The detached worktree HEAD was checked before and after the run and remained exactly `3559c36b0abb3dbd3eb49e3ac567436fcca9ef91`.

| Check | Result |
|---|---:|
| `08_Tests/unit/runtime/test_c4_5b_controls.py` | **21 passed** |
| `08_Tests/unit/runtime/test_c4_5c_request_factory.py` | **10 passed** |
| `08_Tests/integration/test_storage_ingestion_host.py` | **18 passed** |
| Full `08_Tests` | **626 passed, 2 skipped** |
| `python -m compileall -q 04_Core/src` | PASS |
| `git diff --check` | PASS |
| Final `git rev-parse HEAD` | `3559c36b0abb3dbd3eb49e3ac567436fcca9ef91` |
| Final `git status --short` | empty |

Warnings: pytest-asyncio reported the unset `asyncio_default_fixture_loop_scope` setting. The full suite reported one Starlette/httpx TestClient deprecation warning. Neither warning failed validation.

These are owner-run Windows Python 3.12 results. The GitHub connector did not execute tests.

## Close-owner follow-up resolution

The earlier test revisions at `962b51f` and `fdf3efe` failed because the Base verifier raised `HOST_RUNNER_CLOSE_CALLBACK_IDENTITY_MISMATCH` before the supplemental assertion could be reached.

The final test revision isolates the supplemental assertion for this one negative-path test by supplying a minimal `FakeGraphEvidence` result in place of the Base verifier call, then providing a binding whose `close` callback belongs to another owner. It asserts `PRESTART_RUNNER_CLOSE_OWNER_MISMATCH`.

The normal accepted-composition test still exercises the real Base verifier and the supplemental verifier together. No callback or lifecycle method is invoked by the gate or the focused negative-path test.

<badge>Review follow-up closed by exact-HEAD test evidence</badge>

## Source review findings and evidence limits

1. The gate verifies Runtime, Host and optional Scheduler remain `NEW`; Host references to Runtime/Scheduler remain identical; Runner binding and `run` closure ownership; close-method ownership; and request-factory cursor zero.
2. The gate is inspection-only. It reads fields and Python closure cells and does not invoke Runner callbacks or lifecycle methods.
3. `PreStartIdentityEvidence.graph_sha256` is a compact fingerprint of selected state/type/configuration descriptors. It does not encode process-stable object identity or complete subscription/configuration values. It is not a canonical graph identity, tamper-proof attestation, durable authorization, or TOCTOU prevention.
4. This remains a Synthetic/Fake-only composition verification gate. It is not a live operational activation gate.

## Acceptance boundary

- C4-5C-5 implementation, owner exact-HEAD Windows validation, and the previously identified close-owner test-coverage follow-up are complete at `3559c36b0abb3dbd3eb49e3ac567436fcca9ef91`.
- PR remains Draft / Open / Unmerged.
- No Actions, merge, main changes, runtime start, Ops, Adapter/Consumer operations, network, credentials, DB/SQLite, or orders were authorized or performed by this evidence.
- Any production activation path still requires separate explicit authorization and authenticated identity/lifecycle approval.

## Validation history

- Earlier baseline implementation `c51eaccb706d61f1cea0c949b4beed1b1fd2043a`: 626 passed, 2 skipped, before the close-owner test correction.
- Attempt `962b51f91baed05732863decb53fb1a3b0f58a76`: focused close-owner test failed at the base verifier (20 passed, 1 failed).
- Attempt `fdf3efe6ad11bea52d21c37195334d6ad0f45f2b`: same failure persisted (20 passed, 1 failed; full suite 625 passed, 1 failed, 2 skipped).
- Final `3559c36b0abb3dbd3eb49e3ac567436fcca9ef91`: exact-HEAD validation passed as reported above.
