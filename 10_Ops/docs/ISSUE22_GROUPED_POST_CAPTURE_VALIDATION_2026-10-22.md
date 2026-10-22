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
Run only in a fresh, isolated validation worktree/copy. Do not operate on the primary working tree, which is known to contain user work.

1. Verify repository path, target branch and exact expected commit/blob pins for PR #29/#30/#31/#32 and the source/tests under validation. Fail closed if they differ.
2. Verify configuration source remains default-off, `execution_enabled=false`, `orders_authorized=false`. Do not read credentials.
3. Run `git diff --check`.
4. Run only the focused offline tests:
   ```powershell
   python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py
   ```
   Set `PYTHONPATH` to the isolated worktree's `04_Core/src` for this subprocess and restore the prior value byte-for-byte in a `finally` clause.
5. If a test fails, do not retry Production requests. Emit only sanitized test names/counts and the failure summary; no credentials, payload content, or local environment secrets.
6. Preserve command output in one sanitized text summary and report the target path, expected/actual pins, diff-check status, test result, and exit code.

## Explicit prohibitions
- Do not start/stop/restart Consumer or Adapter.
- Do not probe or mutate ports/PIDs 18765, 18766, or 18767.
- Do not issue Production REST requests or run the bounded feed producer.
- Do not write to the audited capture DB or primary runtime DB.
- Do not edit official Ops configuration, main, branches/refs, or merge/close PRs.
- Do not run GitHub Actions.
- No live request budget, cadence, monitoring, or rollout is implied or approved.

## Acceptance criteria
- Pinned source/test base verified.
- Isolated tree remains unmodified.
- `git diff --check=PASS`.
- Focused synthetic/offline pytest passes.
- No live process/config/provider operation occurred.

## Current status
- One-off capture persistence audit: PASS.
- Offline synthetic test result: pending grouped Windows execution.
- Runtime normalization and live Consumer snapshot 404 fix: NOT PROVEN.
- Issue #22 stays OPEN; PR #28-#32 stay draft/open/unmerged; official market capture config stays disabled.
