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

## Retry3 verified outcome — 2026-10-22

Operator-run Windows PowerShell execution on exact head
`d548a3ec7a6d781ab73dd178e090d460c3f8e7d7`:
- `git diff --check=PASS`
- `pytest_exit_code=0`
- `26 passed, 1 warning in 1.09s`
- wrapper exit code 0; `SYNTHETIC_LOCAL_TESTS_PASS`
- no live mutations, Production requests, GitHub Actions, or live Consumer/Adapter actions.

This evidence applies only to the isolated synthetic shared-writer/poller plus existing Consumer bridge regression tests. It does not prove the live Consumer is fixed or that the persistent Production feed is operational.

## Consolidated preflight for any future work — no live launch

The next grouped local validation should run only against a fresh isolated clone of the intended PR commit and verify:
1. expected branch/HEAD and clean tracked tree;
2. schema/test/source hashes against reviewed GitHub refs;
3. `git diff --check` and the focused pytest set;
4. the feed contract guardrails: config remains disabled, no production runner is started, Production request and token budgets remain unapproved, no credentials are read, no process/port controls run, no Actions are triggered;
5. a sanitized result manifest recording exact HEAD, test exit, and summary.

A green preflight is not permission to enable the feed or restart the live Consumer. Before any Production poller exists, explicit decisions are still required for requests/hour, token issue/refresh budget, operating window, maximum run duration, error/429 backoff and stop policy, and monitoring ownership. A separate explicit maintenance authorization is required before changing the official config or touching Consumer PID 21216 / port 18766. Issue #22 must remain open until live GETs verify fresh KOSPI and KOSDAQ snapshots and their quality/freshness evidence.

