# C4-5C-5 Evidence Record

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Pull request: [#199 — Synthetic pre-start Runner identity gate](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/199)
- Scope: Synthetic/Fake-only, inspection-only verification of the pre-start Runner callback ownership and composition identity.
- Base SHA: `c552252b9d74a9c28c6ff24d9439bd487913e1a9`
- Implementation validation SHA: `c51eaccb706d61f1cea0c949b4beed1b1fd2043a`

## Owner-run Windows validation

Source: PowerShell transcript supplied by the project owner on 2026-12-05. The worktree was detached at the exact head SHA shown in the transcript.

| Check | Result |
|---|---:|
| `08_Tests/unit/runtime/test_c4_5b_controls.py` | 21 passed |
| `08_Tests/unit/runtime/test_c4_5c_request_factory.py` | 10 passed |
| `08_Tests/integration/test_storage_ingestion_host.py` | 18 passed |
| `08_Tests` full suite | 626 passed, 2 skipped |
| `python -m compileall -q 04_Core/src` | PASS |
| `git diff --check` | PASS |
| Final `git rev-parse HEAD` | matches pinned SHA |
| Final `git status --short` | empty |

Warnings observed: pytest-asyncio reports that `asyncio_default_fixture_loop_scope` is unset; the full suite reports a Starlette/httpx TestClient deprecation. Neither warning failed the run.

These are owner-run results, not tests executed by the GitHub connector.

## Source review observations

1. The supplemental gate calls the existing Fake-only dependency graph verifier, then checks Runtime, Host and optional Scheduler NEW state; Host references to Runtime/Scheduler; Runner binding and callback ownership; closure capture of the matching Runner, subscription, and bounded max_frames; and request factory cursor zero.
2. New gate implementation is inspection-only: it reads fields and function closure cells and does not invoke callbacks or lifecycle methods.
3. Follow-up correction: the foreign-close-owner test now substitutes only the base-verifier function with a delegating wrapper and presents the supplemental verifier with a binding whose `close` callback belongs to a foreign owner. This isolates the supplemental `PRESTART_RUNNER_CLOSE_OWNER_MISMATCH` branch without invoking any callback. Owner exact-HEAD execution is pending.
4. Evidence digest is a compact fingerprint of selected type/state/configuration descriptors. It does not encode process-stable object identity or complete subscription values. It must not be represented as canonical graph identity, tamper-proof attestation, durable authorization, or TOCTOU prevention.

## Acceptance boundary

- Classification: supplemental close-owner branch test corrected in source; owner exact-HEAD validation of this correction is pending. Prior Windows test results apply only to implementation SHA `c51eaccb706d61f1cea0c949b4beed1b1fd2043a`.
- PR remains Draft / Open / Unmerged.
- Fake-only gate is not a production activation gate.
- No Actions, merge, main changes, runtime start, Ops, Adapter/Consumer operations, network, credentials, DB/SQLite, or orders are authorized by this evidence.
- Any production activation path requires separate explicit authorization and authenticated identity/lifecycle approval.


## Evidence-record commit

- Evidence-record history includes `0952c3298fa8eadbbdf76189e0bce07d6896e96e`, `d934c7c3ad408131639235135dbf3f4b791eb514`, and this follow-up documentation revision.
- The documentation-only commit changes the PR head after the owner test run. No source code changed in that commit; the 626-test run remains attributable to implementation SHA `c51eaccb706d61f1cea0c949b4beed1b1fd2043a`, not to the documentation commit.

## Follow-up source commit

- Close-owner focused test update: `8770bb081ca563df59845288638d15a76afd7e33`.
- This source commit has not yet been validated by the owner on Windows. Do not attribute the earlier 626-pass result to this commit.
- After validation, replace this pending status with the exact owner-run command/results SHA.

- Latest evidence-document commit (this revision): `e83eb4f2cae9e9f1bb93d02fc1a339c33ab9649e`.

## Isolated close-owner test correction

- The first attempted isolation using a class-level method monkeypatch still failed in the base verifier on Windows. That attempt is superseded.
- The current test keeps the production source unchanged and bypasses only the base verifier in this one unit test by delegating to it on the valid composition, then replacing the Host runner binding with a foreign `close` owner before the supplemental gate inspects it.
- This is a unit-level branch isolation technique; the normal successful-composition test continues to execute the real base verifier and supplemental verifier together.
- New test commit: `a2145fb4018a5c3d2a1a267e0c781ae6a9c05d8f`.
- The corrected test is not yet validated by the owner. Prior 626-pass evidence must not be applied to this revision.

## Latest retry after second failed validation

- Owner transcript confirms the `fdf3efe6ad11bea52d21c37195334d6ad0f45f2b` attempt still failed at the Base verifier with `HOST_RUNNER_CLOSE_CALLBACK_IDENTITY_MISMATCH` (20 passed, 1 failed in focused test; 625 passed, 1 failed, 2 skipped full suite).
- The next test revision removes the ineffective delegating monkeypatch and replaces the pre-start gate's imported Base-verifier reference with a minimal `FakeGraphEvidence` stub for this one branch-isolation test. The normal accepted-composition test still calls the real Base verifier and supplemental verifier together.
- Updated test commit: `598666a08a8d2b754b732800a556eff7f3da97c1`.
- This latest revision is not owner-validated yet. Do not treat earlier passing totals as applying to it.
