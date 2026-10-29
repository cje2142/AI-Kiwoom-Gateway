# AI-Kiwoom-Gateway — Issue #22 New-Chat Handoff V2

**Snapshot:** 2026-10-29 19:20 KST  
**Repository:** `cje2142/AI-Kiwoom-Gateway`  
**Tracking branch for documentation:** `docs/issue22-stepwise-plan-20261026`  
**Canonical local checkout (protect):** `D:\\chatgpr\\AI-Kiwoom-Gateway`  
**Issue:** https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22  
**Purpose:** Resume work in a new chat without losing state. This is a status handoff, not permission to bypass existing runtime-operation gates.

## 1. Project goal and work style

- Goal: resolve Issue #22 — missing KOSPI/KOSDAQ market snapshots (HTTP 404) and prove fresh, quality-gated delivery through Consumer.
- ChatGPT is the project lead for technical analysis, design, sequencing, documentation and evidence adjudication. The user authorizes consequential scope changes. Do not invent independent owners/reviewers.
- Complete one large work unit at a time, record evidence in Issue #22 and in a handoff/evidence file, then state the remaining large work units.
- Group local commands into one PowerShell block per authorized large stage. Work on a new isolated temporary checkout/worktree; do not make changes in the canonical checkout.
- No GitHub Actions. Do not merge related PRs or edit `main`. Do not claim an operation/test passed unless the actual result proves it.
- Avoid scope expansion, repeated investigations, and rerunning exact-head tests without a source-ref change or a specific failing result.

## 2. Current status — as of 2026-10-29 19:20 KST

**Issue #22: OPEN. Live root cause: NOT PROVEN. End-to-end recovery: NOT PROVEN.**

### Latest operator-provided read-only runtime evidence

At **2026-10-29 17:51:38 +09:00**, five GET requests to `http://127.0.0.1:18766` returned:

| Endpoint | Result | Meaning |
|---|---:|---|
| `/health` | 200 | `status=READY`, `read_only=true`, `execution_enabled=false` |
| `/v1/capabilities` | 200 | Declares `market_snapshot=AVAILABLE`; declaration is not proof of live payload |
| `/v1/diagnostics/market-ingest` | 404 | This running Consumer did not serve the diagnostic route at that URL |
| `/v1/markets/KOSPI/snapshot` | 404 | No successful KOSPI snapshot response |
| `/v1/markets/KOSDAQ/snapshot` | 404 | No successful KOSDAQ snapshot response |

Local log: `%TEMP%\\AI-KG-Issue22-session-probe-20261029-175137.log`.

At **17:53:58 +09:00**, read-only process provenance showed:
- Listener `127.0.0.1:18766`, PID `9344`.
- Python 3.12 executable; command:
  `D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\tools\\run_consumer_api.py --bind 127.0.0.1 --port 18766`.
- Canonical checkout HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`.
- Branch: `tooling/safe-offline-local-validation-20261014`.
- The command line contains no `--market-capture-db`, `--market-capture-max-age-sec`, or `--market-capture-start-after-sequence` arguments.
- Process/checkout identity was observed through the executable and command line, but the exact imported Python module path and all effective runtime configuration were not proven.

Local log: `%TEMP%\\AI-KG-Issue22-runtime-identity-20261029-175358.txt`.

At approximately **17:59**, source inspection on the canonical checkout confirmed:
- `04_Core/src/ai_kiwoom_gateway/consumer/app.py` registers `GET /v1/markets/{market}/snapshot`.
- The handler returns 404 when `consumer.market_snapshot(value)` is `None`.
- `ConsumerRuntime.market_snapshot()` reads the in-memory `_market` map.
- The runtime builds market snapshots from `PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, and `MARKET_INVESTOR_FLOW` events; it only stores the result if the builder returns a snapshot.
- One accepted/non-BLOCK component can produce a PARTIAL snapshot; all three are needed for COMPLETE.
- The checked-in runner constructs `ConsumerRuntime()` and starts the stock and futures bridges. It does not expose the optional persisted-market-capture poller switches in this local revision.
- `09_Validation/tools/app.py` does not exist; the consumer app source lives under `04_Core/src/ai_kiwoom_gateway/consumer/app.py`.
- The canonical working tree already contains one tracked modification (`M 10_Ops/SAFE_OFFLINE_LOCAL_VALIDATION.md`) and many untracked artifacts/directories. Preserve all of them; never reset, clean or delete.

Source inspection log: `%TEMP%\\AI-KG-Issue22-snapshot-root-cause-20261029-175934.txt`.

### Correct interpretation

- **Confirmed direct condition:** at request time the running Consumer did not return market snapshot payloads for KOSPI/KOSDAQ.
- **Most likely static explanation:** the older/diverged local runner does not wire the optional market-capture ingestion path and was started without capture-DB/max-age/cursor arguments; current GitHub configuration also records market capture disabled, blank DB path, and null max age/cursor.
- **Not proven:** the exact module loaded by PID 9344, effective in-memory configuration, whether source events were absent upstream vs not translated/delivered, and the final live production root cause.
- The diagnostic route 404 is consistent with the older/different route table. The snapshot 404 is consistent with absent in-memory snapshots. Do not collapse these into a single proven cause.
- A `/v1/capabilities` value of `AVAILABLE` is only a feature declaration. It does not establish source ingestion, event acceptance, snapshot existence, completeness, or freshness.

## 3. GitHub records and candidate status

### Issue #22
- Remains OPEN.
- Latest runtime-evidence reconciliation recorded in comment **BWU-16**: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6492673368
- Prior fresh-input harness test update: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6492127762

### PR #61 — freshness hardening candidate
- URL: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/61
- Remains Draft / Open / Unmerged. Do not merge or retarget.
- Candidate HEAD tested: `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`; base was `4fedf5ae0f31824c2015cac4400dcec65c3c9df5`.
- Focused offline tests: **79 passed, 5 warnings** on that exact candidate HEAD. This is candidate evidence only.
- Candidate adds a 300-second freshness ceiling, fail-closed timestamp validation, receipt-time-only snapshots observable but not decision-eligible, stale snapshot expiry/readiness/diagnostics, and preserves PARTIAL/COMPLETE.
- It does not prove the live Consumer loaded that code or that fresh market events are arriving.

### PR #62 — one-shot fresh-input capture harness
- URL: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/62
- Remains Draft / Open / Unmerged. Do not merge or retarget.
- Harness self-test passed on code commit `a3e35aa594dc5e5f4c495dc715a43f4ac927b93f`: `OFFLINE_SELF_TEST=PASS`, test exit 0, process exit 0.
- Verified only synthetic offline mechanics: stdout/stderr separation, preservation of child exit code, valid/incomplete/missing `return_code` manifest handling, and time/calendar/credential guards.
- Later runbook-only commit `12518117cc8cace8dd8a2676a504ffdc946c5a81` records the self-test result; the harness code did not change after the tested commit.
- **Production capture has not been run successfully.** A passing harness self-test is not fresh market input and does not prove freshness.

### Historical capture failure — do not reuse

- An attempt around **16:50 KST** was outside the approved `09:05–09:10 KST` regular-session window; `KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET` were both missing from that attempt's environment.
- A partial file exists at the reported path:
  `%TEMP%\\AI-Kiwoom-Gateway-Issue22-FreshInput-20261029T075009Z\\runtime_data\\validation\\market_snapshot_production_20261029T075039Z\\raw.sqlite3` (reported size 114,688 bytes).
- No valid manifest/capture log was recovered; the original Python exception details are missing. File existence is not evidence of captured rows.
- Do not open/query, reuse, clean or delete this partial DB. Preserve it as failed-run evidence.
- Whether a provider HTTP request was dispatched in that failed attempt remains UNKNOWN.

## 4. Remaining large work units — fixed order

### BWU-17 — Fresh-input gate (BLOCKED; next stage once separately authorized)
Run exactly one six-capture batch using the existing harness, only:
- on a confirmed KRX regular trading day and only in the approved `09:05–09:10 KST` window;
- in a fresh isolated clean temporary checkout pinned to the reviewed candidate/baseline;
- when both required credentials are present in process environment (never print secret values);
- with a brand-new run-scoped DB/output path and explicit read-only acknowledgment;
- for `ka90005`, `ka20001`, `ka10051` × `KOSPI`, `KOSDAQ`;
- no retry, no reuse of the failed partial DB, and no modification of the canonical checkout.

Require the harness manifest to pass its exact six-capture/read-only/exit-code checks before moving on. The last failed attempt must not be counted as fresh input.

**Authorization gate:** prior Issue records retain Option C (GitHub-only static review/docs) until explicitly changed. The user's overall goal is now to resolve Issue #22, but do not infer that this automatically authorizes a production/provider call. If Option C has not been explicitly replaced for this bounded run, do not execute capture.

### BWU-18 — Source-time freshness and cursor review (BLOCKED)
- Validate actual provider/source timestamps independently against the unchanged maximum age of **300 seconds**.
- Receipt time alone is not proof of source-time freshness or decision eligibility.
- Use an explicit cursor only for the newly created run and only after confirming its semantics. Never infer a cursor or backfill old captures.
- Keep the capture DB and manifest read policy limited to the explicitly authorized audit; do not inspect/reuse the failed DB.

### BWU-19 — Isolated Consumer candidate validation (BLOCKED; separate authorization)
- Only after fresh-input and source-time freshness gates pass, validate the candidate in an isolated temporary checkout/runtime using an isolated port and explicit read-only arguments.
- Verify loaded source revision, exact command/flags, diagnostics route, bridge/poller configuration, received market event types/market keys/timestamps/gate actions, snapshot payloads, completeness/quality/readiness, and <=300-second source age.
- Do **not** restart, reconfigure, or attach experimental code to the current PID 9344 Consumer. Do not enable the official capture config by default. Stop only a process launched and owned by the isolated validation command, with logs preserved.
- Any live HTTP/runtime/source/process action must have its own explicit bounded scope authorization. Do not repeat previously consumed probes without a newly authorized plan.

### BWU-20 — Acceptance and closure (NOT READY)
Keep Issue #22 OPEN until evidence proves, for both KOSPI and KOSDAQ:
1. expected loaded source revision and effective flags;
2. market events actually received and accepted (correct market/event type, quality gate not BLOCK, timestamps with timezone and lineage);
3. snapshot endpoints return payloads and diagnostic/quality/bundle data agree;
4. completeness is accurately PARTIAL/COMPLETE; COMPLETE only when all three canonical components are present;
5. source-time freshness is <=300 seconds and readiness is consistent with data quality/freshness;
6. read-only mode stays enabled, `execution_enabled=false`, `orders_authorized=false`;
7. validation process cleanup applies only to the owned isolated process, with evidence retained.

Offline unit tests or `/v1/capabilities` alone cannot satisfy acceptance.

## 5. Non-negotiable safeguards

- No GitHub Actions.
- Do not modify `main`; do not merge PR #56/#57/#61/#62; keep applicable PRs Draft/Open/Unmerged.
- Keep Issue #22 OPEN until all acceptance criteria pass.
- Preserve canonical checkout `D:\\chatgpr\\AI-Kiwoom-Gateway`, branch/HEAD, pre-existing modification, all untracked items and historical logs. Never run `git reset`, `git clean`, or destructive cleanup there.
- Official market-capture config stays disabled unless separately approved and configured with a valid DB/cursor.
- Keep freshness ceiling at 300 seconds; do not silently change the policy or PARTIAL/COMPLETE contract.
- No order/trade execution; keep `execution_enabled=false` and `orders_authorized=false`.
- Never log API keys/secrets. The existence of credentials does not substitute for operation authorization.
- Do not claim live root cause, freshness, source identity, snapshot recovery, or Issue completion without direct corresponding evidence.
- No repeated external-owner interview loop; this is a single-owner project.

## 6. Current evidence / artifacts to reopen first

1. This handoff: `10_Ops/docs/ISSUE22_NEW_CHAT_HANDOFF_2026-10-29_V2.md`.
2. Issue #22 and latest comments: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22
3. BWU-16 reconciliation: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6492673368
4. Freshness hardening PR #61: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/61
5. Fresh-input harness PR #62: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/62
6. Existing V1 handoff (historical checkpoint): https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-stepwise-plan-20261026/10_Ops/docs/ISSUE22_NEW_CHAT_HANDOFF_2026-10-29_V1.md
7. Offline harness runbook: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/tooling/issue22-fresh-input-harness-20261029/10_Ops/docs/ISSUE22_FRESH_INPUT_CAPTURE_HARNESS_2026-10-29_V1.md

## 7. Ready-to-paste new-chat prompt

> Continue `cje2142/AI-Kiwoom-Gateway` Issue #22 using `10_Ops/docs/ISSUE22_NEW_CHAT_HANDOFF_2026-10-29_V2.md` and the latest Issue comments as the source of truth. The goal is to resolve KOSPI/KOSDAQ snapshot 404s, work one large unit at a time, record each actual result in GitHub, and group local PowerShell work into one command block per authorized stage. Confirm the current GitHub refs before acting. Current status: Issue open; service /health and capabilities return 200, diagnostics and both market snapshots return 404; live root cause/recovery are NOT PROVEN. The canonical local process used checkout HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`, with no market-capture DB arguments. PR #61 has focused offline validation 79 passed/5 warnings; PR #62 offline harness self-test PASS, but production capture/fresh input has NOT passed. Next gates: a separately authorized one-shot six-capture run during a confirmed trading day 09:05–09:10 KST with credentials from environment in a clean isolated checkout/new DB; independently validate provider source time <=300 seconds and explicit cursor; then validate the Consumer candidate in an isolated runtime. Preserve the canonical checkout and all artifacts. No GitHub Actions, no main edits/merges, no current Consumer restart/reconfiguration, no official capture activation without separate approval, no DB reuse, and no execution/order authorization. Keep Issue #22 open until both snapshots, source timestamps, quality/completeness/readiness and runtime source identity are proven.

---
End of handoff. Summary and staged plan only; no production/runtime action is authorized by this document.
