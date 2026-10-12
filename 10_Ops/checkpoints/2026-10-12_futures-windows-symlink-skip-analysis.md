# Futures Windows Symlink Skip Analysis

**Date:** 2026-10-12 KST  
**Source:** User-provided output from `python -m pytest -q -rs 08_Tests` on the local Windows checkout.  
**Local checkout HEAD:** `449bd5bb0db8278b0665abb7c1f23189873c6a79`

## Confirmed result

```
552 passed, 3 skipped in 1.15s
```

Skip reasons:
- `08_Tests/test_kiwoom_approx_daily_collector_v0_1.py:30`: Windows symlink privilege is unavailable to this process.
- `08_Tests/test_safe_data_publisher_v0_1.py:31`: Windows symlink privilege is unavailable to this process (two cases).

## Interpretation

- The skipped cases are explicitly conditional on symbolic-link creation privileges; the report does not imply test failures.
- These skip records do not prove the symlink-related security behavior passed on this Windows host.
- No permission, policy, Developer Mode, ACL, or test configuration was changed.
- No tests were modified and no GitHub Actions were run.
- Maintain the trading safety invariants: `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.

## Recommended safe next step

First inspect the two test modules and their skip guards to identify precisely which symlink scenarios are omitted. Keep the current non-elevated environment unchanged. If full symlink coverage is required, plan a separate, explicitly approved Windows validation environment rather than silently changing this workstation's security policy. Record the environment and results independently.
