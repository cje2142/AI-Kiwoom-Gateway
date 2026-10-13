# AI-Kiwoom-Gateway — GitHub Review Backup (2026-10-14)

## Scope

Additive backup of the GitHub connector source review and the operator's latest local offline regression evidence. This document does not authorize source/runtime behavior changes or a live test.

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Branch: `test/stock-ingestion-runtime-20261013`
- Current reviewed HEAD before this docs-only commit: `39ca811ac3b03920797fdef1d4fd0cb536615d69`
- Branch comparison at review: 112 commits ahead, 0 behind `main`; merge base `9e54f43635755af4313607a24f01db46265c1901`.
- No PR mutation, merge, `main` change, GitHub Actions run, source-code change, build, or live runtime operation occurred in this checkpoint.

## Operator-provided local verification

At local HEAD `39ca811ac3b03920797fdef1d4fd0cb536615d69`, operator ran the focused 12-file Python regression suite from the authorized checkout with session-only `PYTHONPATH=D:\\chatgpr\\AI-Kiwoom-Gateway\\04_Core\\src`.

Result: **49 passed, 0 failed, 1 StarletteDeprecationWarning in 0.61s**.

The warning was emitted from FastAPI/Starlette's test client integration regarding use of `httpx`; it did not fail tests.

Final git metadata supplied by operator:
- Branch: `test/stock-ingestion-runtime-20261013`
- HEAD: `39ca811ac3b03920797fdef1d4fd0cb536615d69`
- Tracked worktree: clean
- `git diff --check`: no output/errors
- Four untracked directories remain present and are protected; they were not opened or modified:
  - `AI-Kiwoom-Gateway-PR6-Validation-HEAD-20261012/`
  - `AI-Kiwoom-Gateway-PR6-Validation/`
  - `AI-Kiwoom-Gateway-local-preserve-20261013/`
  - `_backups/`

This verifies only the selected offline Python tests at the stated HEAD. It does not verify a currently running Kiwoom OCX callback, the deployed Adapter executable's source identity, live stock subscriptions, or production readiness.

## Source review findings

### Adapter source contract vs reported running binary

Current feature-branch source defines read-only GET routes:
- `/stocks/realtime/status`
- `/stocks/realtime/latest`
- `/stocks/realtime/events?after_sequence=N&limit=...`

Source handles GET-only and returns HTTP 200 for those paths. Historical operator-provided runtime observations reported HTTP 404 for those paths. The discrepancy remains **UNRESOLVED**.

Operator-provided metadata for the executable associated with PID 3052:
- Expected in-root path: `D:\\chatgpr\\AI-Kiwoom-Gateway\\05_Adapters\\kiwoom_openapi_windows\\bin\\Release\\net6.0-windows\\win-x86\\AI.Kiwoom.OpenApi.WindowsAdapter.exe`
- Size: 115,712 bytes
- LastWriteTimeUtc: 2026-10-02 03:56:50
- FileVersion/ProductVersion: `1.0.0.0` / `1.0.0`
- SHA-256: `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`
- Reported command line included `--bind 127.0.0.1 --port 18765 --login --research-history-probe`, without `--stock-symbols`.

These facts are operator supplied, not re-collected in this GitHub session. No trusted build artifact/hash was found for comparison. Timestamp is consistent with a potentially stale binary but does not prove source/binary mismatch. Binary-to-source identity remains **UNPROVEN**. Do not execute, replace, rebuild over, restart, or reconfigure the live Adapter as a diagnostic shortcut.

### Stock bridge continuity behavior

The source and tests characterize:
- default start-at-latest versus optional replay-retained startup;
- empty overflow response preserving `RESET_REQUIRED` without fabricating an event;
- forward sequence gap detection even when the explicit overflow flag is false;
- duplicate/out-of-order sequence rejection;
- malformed/poison event and runtime-ingest exception blocking cursor advancement until explicit retry;
- fetch failure diagnostics and cursor retention.

Known unresolved policy point: a `RESET_REQUIRED` event can still be accepted under the current shared `DEGRADED` quality policy and advance the latest stock snapshot, while readiness may expose continuity as `HOLD`. The test `test_gap_event_can_advance_snapshot_under_current_degraded_policy` documents current behavior. This is not approved as a universal product policy.

The continuity recovery/reseed proposal is design-only. Decision A (what evidence clears reset) and Decision B (whether latest observation should be separated from continuity-safe snapshot/features) require explicit policy-owner approval. Do not modify continuity latch, snapshot advancement, common 0B/0D quality policy, DQ weights, canonical v0.1 schema, or Consumer entrypoint without approval.

### FID status

Core stock trade/orderbook mappings are documented against the inspected official Kiwoom OpenAPI+ manual. Extra FIDs 9081, 1030, 1031, and 1314–1316 were not confirmed in the inspected manual section. Do not infer semantics for FIDs 1314–1316. KOA Studio installed-registry metadata still requires operator verification if needed; this does not require a stock subscription.

## Next safe work unit

1. In the authorized local checkout only, re-check current branch, HEAD, git status and diff-check; compare local HEAD to this updated remote branch.
2. If tracked worktree remains clean, pull only with `git pull --ff-only origin test/stock-ingestion-runtime-20261013`. If tracked modifications appear, stop before pulling.
3. Because this is a docs-only update, the recorded 49-test result remains valid for the pre-documentation source HEAD. After fast-forwarding this docs-only commit, no Python rerun is technically required for documentation content alone; re-run the 12-file suite before any further source/test modification.
4. Next valuable local gate is an isolated Windows x86 Adapter build/self-test with output strictly separated inside the authorized repository. Do not collide with active binary output or the four protected directories. If a safe path cannot be established without opening or modifying protected content, ask before creating it.
5. For route 404, obtain fresh, sanitized GET-only output from the existing process only after confirming the routes are documented in the intended runtime contract. Do not guess endpoints, start a second Adapter/Consumer, alter HTTP.sys, login, subscribe, run TR/capture, or restart processes.
6. A local structural build/self-test is offline validation only; it is not authorization for market-time subscription or production validation.

## Safety invariants

- Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`.
- No GitHub Actions (usage exhausted).
- No PR state/comment/review mutation; no `main` update/merge/force-push.
- No live Adapter/Consumer process control, restart, relogin, stock subscription, TR or Production capture.
- Only authorized local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`; do not access other paths without explicit permission.
- Preserve the four protected untracked directories; do not open, enumerate, move, delete, or write into them.
- This GitHub backup commit was not locally tested and does not change product code.
