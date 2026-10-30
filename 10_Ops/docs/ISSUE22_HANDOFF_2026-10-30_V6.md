# AI-Kiwoom-Gateway — Issue #22 단계별 진행 인계 V6

- 기준일: 2026-10-30 KST
- Repository: `cje2142/AI-Kiwoom-Gateway`
- Current GitHub main HEAD: `c96ac618646731ac2b006132d78612f9b7ae39ef`
- Latest main commit: `docs: replace operating guide with concise common summary` (operating-guide documentation only)
- Documentation branch: `docs/issue22-stepwise-plan-20261026`
- Documentation parent before this update: `19d715614a5248750d950e49a045e531c2bdf148`
- Canonical local path: `D:\chatgpr\AI-Kiwoom-Gateway`
- Issue: [#22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22), OPEN
- Production recovery: NOT PROVEN

## 1. Current main vs candidate PR separation

The latest GitHub main HEAD is now `c96ac618646731ac2b006132d78612f9b7ae39ef`. Its commit changes only the common project operating guide. The main branch still does not contain `consumer/market_freshness.py`; the PR #61 freshness implementation remains a Draft candidate on a branch stacked on PR #57, not deployed/main code.

Current PR states:
- PR #61 freshness candidate: Draft / Open / Unmerged; head `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`; base branch `feat/issue22-consumer-api-only-diagnostics-20261025`, base SHA `4fedf5ae0f31824c2015cac4400dcec65c3c9df5`.
- PR #62 fresh-input capture harness: Draft / Open / Unmerged; head `12518117cc8cace8dd8a2676a504ffdc946c5a81`; child of PR #61 candidate.
- PR #63 numeric manifest return-code hardening: Draft / Open / Unmerged; head `83c9c7f97f02aebcf8805272fe3d0b09189aebe0`; child of PR #62.
- PR #55, #56, #57 and related PRs remain open/draft as previously recorded.
- No PR was merged, retargeted, closed, or edited in this review.

## 2. Stage 4C — candidate freshness design review
**Status: PARTIAL — source review complete; independent review and candidate corrections pending.**

### 2.1 PR #61 implementation scope and prior evidence

Reviewed all 11 changed paths in PR #61 and its exact candidate HEAD:
- Adds `MAX_MARKET_DATA_AGE_SECONDS = 300`.
- Rejects invalid, non-finite, non-positive, Boolean, and >300-second max-age values.
- Rejects missing, malformed, naive, future, and stale timestamps.
- Carries per-component `source_time`, `received_at`, and timestamp basis into the built market snapshot.
- Makes stale snapshots unavailable through `market_snapshot()`; receipt-time-only and source-unverified snapshots remain visible but not decision-eligible.
- Adds readiness freshness reasons and runtime market diagnostics.
- Focused offline validation previously recorded as 79 passed / 5 warnings on exact HEAD `448a83c...`; this review did not rerun tests.

This is an isolated candidate only. It is not on main and does not establish live Consumer recovery.

### 2.2 Candidate review findings

**Finding A — Snapshot WebSocket queued-payload freshness bypass (must resolve before candidate acceptance).**

- Initial snapshot for `/v1/ws/{asset}/{symbol}` is obtained through `current_payload()`, which delegates market reads to `market_snapshot()` and therefore applies the freshness check.
- However, the market ingestion path publishes the newly built snapshot directly to the SnapshotHub topic after event ingestion. The Snapshot WebSocket loop sends queued hub payloads directly; it does not re-evaluate freshness at send time.
- The Poller ingestion gate is based on `received_at`, not provider source_time. A capture can therefore have a recent received_at but an old source_time. Such an event can be ingested and its raw snapshot published to the WebSocket even though a subsequent Runtime read would classify it stale.
- The current PR #61 diff does not modify this direct publish / queued send path.

Required design correction: centralize the freshness-aware publish/read boundary for market Snapshot WebSockets. Test both the initial connection and a queued event whose source_time is >300 seconds old while received_at is recent. Do not change non-market WebSocket behavior.

**Finding B — REST snapshot exposes UNVERIFIED payload without an eligibility envelope (contract decision required).**

- `market_snapshot()` returns a snapshot for `UNVERIFIED` freshness and hides only `STALE`.
- This preserves visibility for diagnostics, but `GET /v1/markets/{market}/snapshot` returns the raw snapshot payload without an explicit decision_eligible/freshness envelope.
- Bundle/readiness and diagnostics can report HOLD/UNVERIFIED, but a snapshot-only consumer may not inspect those separate endpoints.

Required design correction: preserve backward-compatible snapshot fields, but define a clear contract so consumers can reliably distinguish display-only/unverified data from decision-eligible data. Options to evaluate: additive freshness metadata in the snapshot response, or a separate versioned metadata endpoint. Do not silently change 200/404 semantics without compatibility review.

**Finding C — start/restart Capture configuration parity remains unresolved.**

- `start_gateway.ps1` validates the opt-in Capture config, resolves the repository-relative DB path, passes DB/max-age/cursor/poll arguments, and temporarily sets PYTHONPATH.
- `restart_consumer.ps1` still passes only bind/port and does not use the same Capture config builder.
- This remains a separate launcher-wiring candidate. Do not enable Capture as part of fixing argument parity. Keep default disabled.

**Finding D — Timestamp eligibility remains intentionally strict.**

- ka20001 and ka10051 currently have no source_time and remain UNVERIFIED for source freshness.
- ka90005's derived source time does not independently prove provider freshness; Production series evidence remains required.
- A recent received_at must never promote an event to source-time VERIFIED.
- 300 seconds remains the maximum; no 240-second cadence or policy relaxation.

### 2.3 Stage 4C disposition

PR #61 is a useful partial implementation, not yet an acceptance-ready freshness contract. Before implementation changes or moving a candidate toward acceptance:
1. Add the WebSocket queued-payload freshness gate and exact stale-source/recent-receipt regression tests.
2. Define and test the snapshot-only REST contract for UNVERIFIED payloads.
3. Keep the launcher start/restart parity correction in a separate small PR to avoid coupling lifecycle/config wiring with timestamp semantics.
4. Verify the freshness evaluator's behavior for malformed component maps and all required component identities; fail closed on missing/malformed required component records.
5. Keep the existing 300-second policy and read-only flags unchanged.

No code or PR was modified in this stage.

## 3. Independent Claude review

An independent Claude review is recommended before the next candidate code edit because Finding A affects the WebSocket delivery contract and Finding B affects downstream consumer compatibility.

Request a read-only review of:
- PR #61 exact HEAD `448a83c698b6a4da117aee67a7e5f867aaf7c2ee`;
- SnapshotHub direct publish and queued WebSocket delivery;
- REST snapshot-only behavior for UNVERIFIED payloads;
- malformed/missing component handling;
- separation of freshness work from start/restart launcher parity.

Claude must not edit files, branches, PRs, config, runtime, or run production actions. The review should return concrete file/function/test references and compatibility risks. This is an independent design review only; no approval to merge or activate Capture.

## 4. Other workstream status

### Stage 2 — Local Runtime Identity & Config Inventory
COMPLETE (read-only; previously documented in V4/V5).
- Canonical checkout: branch `tooling/safe-offline-local-validation-20261014`, HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`.
- Existing tracked modification: 1; untracked entries: 3,162. Preserve unchanged.
- Existing Consumer PID 15760 owned `127.0.0.1:18766`; no Capture args in process; local Capture config disabled.
- Do not repeat inventory unless state materially changes. No current runtime GET is authorized.

### Stage 3 — five bounded loopback GETs
BLOCKED pending separate explicit user authorization. No HTTP request made in this review.

### Stage 5 — BWU-17 one-shot six Production captures
BLOCKED / NOT EXECUTED.
- 2026-10-30 attempt was outside approved 09:05–09:10 KST window and both credential environment variables were absent.
- `CAPTURE_EXECUTED=False`; no Provider/OAuth request or DB operation.
- Do not retry outside the approved window. Requires a confirmed KRX regular session, both credentials in the isolated process environment, exact PR #63 head offline self-test, fresh isolated checkout and unique DB/manifest, and separate explicit authorization.

### Stage 6 — BWU-18 source-time / cursor audit
BLOCKED until a new Stage 5 capture exists. Use only that fresh run-scoped evidence; never inspect/reuse historical stale/partial DBs.

### Stage 7 — BWU-19 isolated Consumer acceptance
BLOCKED until Stage 6 passes and a separate authorization is provided. Never restart shared Consumer.

### Stage 8 — BWU-20 E2E acceptance / Issue closure decision
NOT READY. Require KOSPI and KOSDAQ, source freshness <=300 seconds, completeness/readiness, runtime identity, and read-only/execution-disabled evidence.

## 5. Updated ordered plan

| Stage | Work | Status |
|---|---|---|
| 1 | GitHub diagnosis and staged plan | COMPLETE |
| 2 | Local runtime identity/config inventory | COMPLETE |
| 3 | Five bounded loopback GETs | BLOCKED — explicit approval |
| 4A | API/Runtime/Readiness source review | COMPLETE |
| 4B | Poller/source-time/cursor/cadence audit | COMPLETE |
| 4C | PR #61 candidate review and freshness contract | PARTIAL — Claude review + corrections pending |
| 4D | Corrected freshness candidate offline validation | NOT STARTED |
| 4E | Separate start/restart config parity candidate | NOT STARTED |
| 5 | BWU-17 fresh six-item Production capture | BLOCKED |
| 6 | BWU-18 source-time/cursor audit | BLOCKED |
| 7 | BWU-19 isolated Consumer acceptance | BLOCKED |
| 8 | BWU-20 E2E acceptance / closure decision | NOT READY |

## 6. Local work policy

Canonical path remains `D:\chatgpr\AI-Kiwoom-Gateway`. No local command is required for Stage 4C source review. Do not run tests or modify the canonical checkout.

When Stage 4D/4E local validation becomes necessary, group each major stage into one PowerShell block using a fresh isolated clone pinned to the exact candidate HEAD and base. Include ref/ancestry/scope checks, diff check, required focused tests, exact exit code, and preserved evidence folder. Do not use Actions.

## 7. Safety invariants

- No GitHub Actions.
- No main changes, PR merges/retargets, or Issue close.
- No Consumer/Adapter start, stop, restart, or process lifecycle action.
- No loopback HTTP GET without separate approval.
- No Provider/OAuth call, Production Capture, DB content access, or credential output without separate approval.
- Official Capture remains disabled.
- READ_ONLY; `execution_enabled=false`; `orders_authorized=false`.
- Keep the 300-second maximum unchanged; 240-second cadence is not approved.
- Preserve canonical checkout's existing tracked/untracked changes, logs, databases, worktrees, and run folders.

## 8. Current conclusion

The candidate freshness work is materially advanced but not yet safe to treat as a complete serving-time gate: the Snapshot WebSocket queued-payload path appears to bypass the freshness check, and the snapshot-only REST contract for UNVERIFIED data needs an explicit compatibility decision. The start/restart Capture configuration mismatch is a separate concern.

Issue #22 remains OPEN. Production recovery remains NOT PROVEN.
