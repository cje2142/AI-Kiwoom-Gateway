# Futures Windows Symlink Guard — Static Source Review

**Date:** 2026-10-12 KST  
**Review scope:** Read-only review of `ci/github-actions-bootstrap` source files fetched from GitHub. No local source was changed and no tests or Actions were run during this review.

## Reviewed source files

- `AI-Futures-Trading-Master/08_Tests/test_kiwoom_approx_daily_collector_v0_1.py`
- `AI-Futures-Trading-Master/08_Tests/test_safe_data_publisher_v0_1.py`
- `AI-Futures-Trading-Master/07_Runtime/kiwoom_approx_daily_collector_v0_1.py`
- `AI-Futures-Trading-Master/07_Runtime/safe_data_publisher_v0_1.py`
- `AI-Futures-Trading-Master/07_Runtime/safe_summary_store_v0_1.py`

## Findings

### 1. Skip guard is narrowly scoped

Both test modules create symlinks inside temporary test directories. Their helper catches `OSError` and skips only when `os.name == "nt"` and `exc.winerror == 1314`. Other errors are re-raised. The skip is therefore an explicit environment limitation, not a blanket skip for all Windows failures.

### 2. Collector symlink test

The test `test_write_day_rejects_symlinked_output_without_touching_target` creates a target file and an alias symlink. It expects `write_day` to raise `OUTPUT_PATH_SYMLINK_REJECTED` and verifies the target bytes are unchanged.

Runtime implementation checks `Path(output).is_symlink()` before reading an existing capture or invoking `collect_day`. This supports the tested fail-closed path when a symlink can be created and detected.

### 3. Safe summary store symlink tests

The two skipped cases are:
- `test_local_summary_store_rejects_symlinked_output_directory`: links the output root to another directory; expects `OUTPUT_ROOT_MUST_NOT_BE_SYMLINK`.
- `test_local_summary_store_rejects_symlink_escape`: links the `summary` child to an outside directory; expects `OUTPUT_PATH_SYMLINK_REJECTED`.

The implementation checks the supplied output root, `summary`, date directory, and destination path for symlinks and checks the destination's resolved path remains inside the resolved root. It uses exclusive creation (`O_CREAT | O_EXCL`) and adds `O_NOFOLLOW` when the platform exposes it. These are useful guard layers, but the skipped cases mean the actual Windows symlink behavior was not exercised in the user's current process.

### 4. Scope limitations

- Static inspection is not a runtime proof of Windows filesystem semantics or race-free behavior.
- These tests do not cover every possible reparse-point/junction scenario.
- No evidence from this review establishes Windows ACL correctness, POSIX mode equivalence, or current PR-head CI success.
- The current user's local run was at HEAD `449bd5bb0db8278b0665abb7c1f23189873c6a79`; this review fetched files from branch `ci/github-actions-bootstrap`, so the user should confirm local source and remote branch are aligned before attributing the static review to the exact tested tree.

## Safe next step

Use a non-mutating diagnostic to check Windows version/Developer Mode and the process's ability to create a disposable symlink only if the user explicitly chooses that test. Do not change local security policy, ACLs, Developer Mode, execution policy, or elevation state implicitly. If enabling symlink creation is not approved, retain the current 552-pass/3-skip result and report symlink coverage as unverified on this host.
