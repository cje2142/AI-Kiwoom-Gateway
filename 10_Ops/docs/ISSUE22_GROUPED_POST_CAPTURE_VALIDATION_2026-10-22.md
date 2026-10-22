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
- PR #31 head: `ef438f7d939c1b1e7271ffc9342fa736c8b2789f`
- PR #30 head: `5fe8b35f5d8e911ed38d5fe84e83cb1a193a7265`
- PR #29 head: `476765169e22154c556685df8d3c915120267a1b`
- Market bridge source blob: `44ce9a44bf3aeaf1c0b185e7529de59ac7f4a99c`
- Shared-writer/poller test blob: `1a8eef4316ffbf4fa16fcaea0a2437d50cfc53b3`
- Market REST bridge test blob: `8d3c439f9de1127955f414d45e1692b759182d60`
- Canonical schema blob: `81da0de5e727e8df61a6590558b6d837754018d5`
- Official config blob remains `b285cd9077bd4435a627eb8cdad07ad77c58c061`; verify market capture disabled and both execution/order flags false.

Then run `git diff --check` and only these offline tests:
```powershell
python -m pytest -q 08_Tests/unit/consumer/test_issue22_shared_writer_poller.py 08_Tests/unit/consumer/test_market_rest_bridge.py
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
- Offline synthetic test result: pending grouped Windows execution.
- Runtime normalization and live Consumer snapshot 404 fix: NOT PROVEN.
- Issue #22 stays OPEN; PR #28-#33 stay draft/open/unmerged; official market capture config stays disabled.
