# Issue #22 — grouped offline validation after one-off capture audit

Date: 2026-10-22 KST

## Evidence already verified
- Dedicated one-off capture manifest/SQLite audit: `AUDIT_RESULT=PASS`.
- Six captures persisted with sequences 1..6, SHA-256 and payload sizes matching the manifest, provider return_code=0, session CLOSED.
- Read-only safety flags passed; audit made no provider requests.
- This is persistence evidence only, not proof of live Consumer recovery.

## Critical freshness rule
Consumer ingestion enforces a configurable `received_at` age limit (commonly 300 seconds). The audited capture was created at 2026-10-22 22:03 KST; it is now aged for purposes of a normal freshness-gated Consumer run. Do not attach it to a Consumer to test success, and do not rerun Production capture to refresh it.

## Single grouped local action
Run only in a fresh, isolated validation copy of the exact PR #32 head, checked out directly by SHA without modifying or switching the primary checkout. Use a new target directory that does not already exist. Verify the SHA of these known source blobs before tests:
- PR #32 head: `de6a2fde10f8ac52101d9db2a46e693c6fcecfcd`
- PR #32 comparison base (PR #31 head): `ef438f7d939c1b1e7271ffc9342fa736c8b2789f`
- PR #31 head: `ef438f7d939c1b1e7271ffc9342fa736c8b2789f`
- PR #30 head: `5fe8b35f5d8e911ed38d5fe84e83cb1a193a7265`
- PR #29 head: `476765169e22154c556685df8d3c915120267a1b`
- Market bridge source blob: `44ce9a44bf3aeaf1c0b185e7529de59ac7f4a99c`
- Shared-writer/poller test blob: `1a8eef4316ffbf4fa16fcaea0a2437d50cfc53b3`
- Market REST bridge test blob: `8d3c439f9de1127955f414d45e1692b759182d60`
- Canonical schema blob: `81da0de5e727e8df61a6590558b6d837754018d5`
- Bounded persistent-feed producer source blob: `32a4627154ea907e5e00f739b4e3a9c6906fd82d`
- Bounded persistent-feed producer test blob: `19b36a9b46707fe339c7aac3188181ef9dab41c9`
- Bounded feed CLI entrypoint blob: `7122f11577baaf31127bf3dc65b8f3a31d8f026d`
- Official config blob remains `b285cd9077bd4435a627eb8cdad07ad77c58c061`; verify market capture disabled and both execution/order flags false.

Then run `git diff --check` across the PR #32 change set (`ef438f7d939c1b1e7271ffc9342fa736c8b2789f..de6a2fde10f8ac52101d9db2a46e693c6fcecfcd`) and run the complete focused offline trio. The added bounded-feed producer test module uses fake transport/synthetic inputs; it must not contact the provider:
```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py 08_Tests/unit/consumer/test_issue22_bounded_market_capture_feed.py
```
Set `PYTHONPATH` to the isolated copy's `04_Core/src` for this subprocess and restore the prior value byte-for-byte in a `finally` clause. If any pin mismatches or tests fail, stop and report; do not retry Production requests.

## Explicit prohibitions
- Do not start/stop/restart Consumer or Adapter.
- Do not probe or mutate ports/PIDs 18765, 18766, or 18767.
- Do not issue Production REST requests or run the bounded feed producer.
- Do not write to the audited capture DB or primary runtime DB.
- Do not edit official Ops configuration, main, branches/refs, or merge/close PRs.
- Do not run GitHub Actions.
- No live request budget, cadence, monitoring, or rollout is implied or approved.

## Acceptance criteria
- All pins verified in an isolated, untouched copy.
- `git diff --check=PASS`.
- Focused synthetic/offline pytest passes.
- No live process/config/provider operation occurred.
- Store only a sanitized text summary; do not print credentials or raw payloads.

## Current status
- One-off capture persistence audit: PASS.
- Previous grouped Windows run: 30 passed, 1 warning from the two Consumer bridge/poller test modules; this did not include the new bounded-feed producer tests.
- Expanded three-module verification including the persistent producer's safety/budget tests: **PASS — 57 passed, 1 warning in 1.58s**, exit code 0. Exact commit/base and all eight file pins matched; diff-check passed; isolated tree clean; PYTHONPATH restored.
- Runtime normalization and live Consumer snapshot 404 fix: NOT PROVEN.
- Issue #22 stays OPEN; PR #28-#33 stay draft/open/unmerged; official market capture config stays disabled.


## Expanded grouped validation bundle — 2026-10-22

The updated operator artifact `Issue22_Grouped_PostCapture_Offline_Validation_v4.ps1` has SHA-256 `452830F449083B824AFE7D2B6A2434C7EAA49FB2430074C01654A4679A9DA47F`. It matches the updated tracked runner (Git blob `4786c8def42b2904bfbc220aee3d1edf84d191ca`).

Beyond the prior expanded test bundle, this revision hardens the orchestration: it verifies that the expected PR #32 base is an ancestor of the pinned target commit and treats any generated worktree changes as a validation failure (exit code 1), rather than incorrectly returning success for a dirty isolated tree. It still pins the producer source, producer test module, CLI entrypoint, Consumer bridge/poller tests, config and schema; checks the full PR #32 diff; and runs the three focused offline modules.

**Final v4 operator verification: PASS — 2026-10-22 KST.**

- Script SHA-256: `452830F449083B824AFE7D2B6A2434C7EAA49FB2430074C01654A4679A9DA47F` (`SCRIPT_HASH=PASS`).
- Pinned target / base: `de6a2fde10f8ac52101d9db2a46e693c6fcecfcd` / `ef438f7d939c1b1e7271ffc9342fa736c8b2789f`; exact values matched.
- All eight config/source/test/schema/entrypoint blob pins matched.
- `git diff --check`: PASS.
- Three focused offline modules: **57 passed, 1 warning in 1.47s**.
- `ISOLATED_TREE_STATUS=CLEAN`, `PYTHONPATH_RESTORED=True`, `EXIT_CODE=0`, `GROUPED_OFFLINE_VALIDATION=PASS`.
- Safety flags remain false for live capture enablement, order execution and order authorization.
- No Consumer/Adapter lifecycle action, production API request or GitHub Actions run occurred.
- Sanitized log: `C:\Users\CJE\AIKG-Issue22-offline-final-20261022-230721.txt`.

This final run validates the v4 orchestration guards as well as the pinned offline tests. The script did not invoke the production feed runner and did not contact Kiwoom. This closes the grouped offline-validation stage only; the current live KOSPI/KOSDAQ/diagnostic 404 state remains unverified as fixed. Issue #22 remains open. The next operational acceptance gate requires an owner-approved request/token budget and a separate live-maintenance authorization, a reviewed feed lifecycle/rollback and monitoring plan, and then fresh live diagnostic and KOSPI/KOSDAQ snapshot checks. Do not run the production feed, change official config, or restart Consumer/Adapter until these approvals exist.
