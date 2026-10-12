# AI-Futures-Trading-Master — Windows Local Test Evidence

**Date:** 2026-10-12 (KST)  
**Evidence source:** User-provided PowerShell transcript in ChatGPT. The local log itself remains on the user's PC and has not been uploaded by this record.  
**Purpose:** Record a local test run without consuming GitHub Actions minutes.

## Recorded environment and repository state

- Repository: `D:\\chatgpr\\AI-Futures-Trading-Master`
- Branch: `ci/github-actions-bootstrap`
- HEAD: `449bd5bb0db8278b0665abb7c1f23189873c6a79`
- Python: `3.13.15`
- pytest: `9.1.1`
- Transcript log on user's PC: `D:\\chatgpr\\AI-Futures-Trading-Master\\runtime_data\\local_test_evidence\\futures_local_test_20261012_151040.log`
- `git status --short` showed an untracked path: `?? 10_Ops/scripts/`. It was not modified or removed during the reported run.

## Results reported by the local PowerShell transcript

| Check | Result |
|---|---|
| `python -m compileall -q .` | Exit code 0 |
| `python -m pytest --version` | pytest 9.1.1 |
| `python -m pytest -q 08_Tests` | 552 passed, 3 skipped in 2.36s |
| Pytest exit code | 0 |

## Interpretation and limits

- This is a successful local run for the recorded checkout and environment, based on the transcript supplied by the user.
- Three tests were skipped. Their reasons were not included in the supplied output, so this record does not treat them as passing or as proof that Windows ACL/symlink security checks were completed.
- This local result does not establish that GitHub Actions passed for this exact HEAD.
- The run did not authorize production eligibility, signing, publishing, gateway calls, or order execution. Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- The local log file has not been independently fetched or cryptographically verified by this record; its path and summary are transcribed from the user's console output.

## Next evidence step

If needed, inspect the three skip reasons and separately capture the exact CI run/HEAD status when Actions usage is available. Do not rerun or dispatch Actions as part of this evidence record.
