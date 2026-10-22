# Issue #22 grouped local test bundle — 2026-10-22

Target test branch: `test/issue22-shared-writer-poller-synthetic-20261022`
New test file: `08_Tests/unit/consumer/test_issue22_shared_writer_poller.py`
Existing test file: `08_Tests/unit/consumer/test_market_rest_bridge.py`
Scope: synthetic/offline only; no Production requests; no live process action; no config change.

Run from a separate isolated worktree for PR #30 only after verifying branch and HEAD. Do not checkout/switch refs automatically. The current issue22 main-verification worktree does not contain PR #30 test yet. Never use the primary checkout, and do not merge or modify main.

Requirements:
- Verify branch exactly `test/issue22-shared-writer-poller-synthetic-20261022` and verified HEAD from PR #30.
- Verify tracked tree clean; preserve all untracked paths.
- Set PYTHONPATH only for the separate worktree's `04_Core/src`.
- Run `python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py`.
- Restore the caller's prior working directory and PYTHONPATH.
- Do not run Actions, Production capture, or access credentials.
- Do not start/stop Consumer PID 21216, touch Adapter port 18765, or access ports 18766/18767 for control actions.
- Do not make Git writes from the local runner.
- Record the pytest result in a sanitized temporary report, excluding credentials/environment values.
- If any test fails, do not claim PASS and do not make code changes in the same run. Report exact failed test names; fixes require a subsequent reviewed isolated commit.

Acceptance is limited to synthetic shared-writer/poller tests. Passing tests do not validate recurring Production data, request budgets, provider availability, live Consumer integration, or Issue #22 recovery.
