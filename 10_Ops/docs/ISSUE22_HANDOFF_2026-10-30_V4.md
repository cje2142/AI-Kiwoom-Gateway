# AI-Kiwoom-Gateway — Issue #22 단계별 진행 인계 V4

- 기준일: 2026-10-30 (KST)
- 저장소: `cje2142/AI-Kiwoom-Gateway`
- GitHub main 관찰 HEAD: `9e921fbba3a134a692769378b24232cb67d0ee25`
- 문서 브랜치: `docs/issue22-stepwise-plan-20261026`
- 지정 로컬 경로: `D:\chatgpr\AI-Kiwoom-Gateway`
- Issue: [#22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
- 판정: Issue OPEN / 운영 복구 NOT PROVEN

## 1. 이번 진행에서 완료한 작업

### Stage 2 — Local Runtime Identity & Config Inventory
**상태: COMPLETE (read-only inventory)**

사용자가 실행한 읽기 전용 PowerShell 확인 결과:

- Branch: `tooling/safe-offline-local-validation-20261014`
- HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`
- Tracked 변경 항목: 1개
- Untracked 항목: 3,162개
- 이 기존 상태는 변경·정리·삭제하지 않았다.
- Consumer PID: `15760`, `python.exe`, 실행 시각 2026-10-30 08:38:25
- Listener: `127.0.0.1:18766`, 소유 PID `15760`
- 실행 인자 검사: market-capture-db / max-age / start cursor / poll interval 모두 없음
- local config: READ_ONLY, execution_enabled=false, orders_authorized=false, market_capture_enabled=false
- DB path / max-age / start cursor 미설정
- 결과 JSON 저장 확인: `D:\chatgpr\Issue22-Stage2-ReadOnly-20261030-120757-c86c9ff5\stage2-runtime-inventory.json`
- Transcript 종료 확인: `D:\chatgpr\Issue22-Stage2-ReadOnly-20261030-120757-c86c9ff5\stage2-transcript.log`

PowerShell 대화형 실행 중 if/else 블록이 분리되어 일부 `else` 오류가 발생했지만, 개별 조회 결과와 최종 JSON 저장, Transcript 종료는 별도로 확인되었다. 오류가 난 분기의 출력은 성공으로 간주하지 않는다.

### Local Git reference comparison

- Current checkout HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`
- Local `main`: `1a0bf835b62666ef189fe60dc90795ca4d437d23`
- Cached `origin/main`: `a7f46f31b32f0980ead008942174011cc0d6bd74`
- `git rev-list --left-right --count main...origin/main`: `0 26`
- Meaning: cached origin/main is 26 commits ahead of local main; this is a local cached ref, not a live GitHub lookup.
- Actual GitHub main observed via GitHub tree API: `9e921fbba3a134a692769378b24232cb67d0ee25`.

No fetch, checkout, pull, reset, clean, local modification, or test was performed. Canonical checkout remains untouched.

## 2. Stage 4A — Snapshot serving / readiness source review
**상태: COMPLETE (static GitHub source and test review only)**

Reviewed on GitHub `main` at `9e921fbba3a134a692769378b24232cb67d0ee25`.

### Confirmed source facts

1. `04_Core/src/ai_kiwoom_gateway/consumer/readiness.py`
   - `evaluate_readiness()` receives only `asset`, `snapshot`, and `quality_state`.
   - It checks snapshot existence, required event presence, gate actions, continuity, and market/sector component statuses.
   - No current-time input, timestamp parsing, age calculation, or time-based expiration gate is present.

2. `04_Core/src/ai_kiwoom_gateway/consumer/runtime.py`
   - Snapshots are held in in-memory maps such as `_market`.
   - `market_snapshot()` returns the stored snapshot copy when present.
   - `bundle()` calls `evaluate_readiness()` and includes the stored snapshot.
   - The inspected code contains no elapsed-time eviction or expiration in these accessors.

3. `04_Core/src/ai_kiwoom_gateway/consumer/app.py`
   - `GET /v1/markets/{market}/snapshot` returns the Runtime snapshot directly and responds 404 only when the Runtime returns None.
   - It does not perform a timestamp/freshness check before returning the payload.
   - `GET /v1/bundle/{asset}/{symbol}` returns the Runtime bundle; no additional time gate is present in the route.
   - `/v1/ws/{asset}/{symbol}` sends `current_payload` when present; `/v1/ws/bundle/{asset}/{symbol}` sends the current bundle. No route-level age gate is present in the inspected code.
   - `/health` reports READY when `consumer.has_data` is true, which means any consumer data exists; it does not prove KOSPI/KOSDAQ completeness, Capture Poller health, or freshness.
   - `/v1/diagnostics/market-ingest` returns DISABLED with reason `market_capture_db_not_configured` when Poller/Ingestor are absent.

4. `04_Core/src/ai_kiwoom_gateway/snapshot/market.py`
   - Snapshot `snapshot_time` is selected from the latest event clock.
   - Event clock uses `source_time or received_at`.
   - The built Snapshot exposes one aggregate `snapshot_time`; the reviewed builder does not preserve separate per-component source-time and received-time provenance fields.
   - A received-time fallback cannot prove source freshness.

### Test contract reviewed (source only; tests NOT executed)

- `08_Tests/unit/consumer/test_readiness.py`: tests READY / DEGRADED / HOLD based on required events, gates, continuity; no elapsed-time or stale-age test.
- `08_Tests/unit/consumer/test_bundle_runtime.py`: verifies a blocked later event changes readiness to HOLD while retaining the previously built snapshot. This is a quality-gate scenario, not a time-expiration test.
- `08_Tests/integration/test_market_consumer_api.py`: verifies a PARTIAL market snapshot is returned as HTTP 200 and bundle readiness DEGRADED; no stale timestamp case.
- `08_Tests/integration/test_consumer_api.py`: verifies unknown snapshot 404 and invalid symbol 400; no age-expiration case.

No tests were run during this review. These are code/test inspections, not runtime acceptance evidence.

## 3. Confirmed Capture start/restart wiring discrepancy

At GitHub main:

- `09_Validation/tools/run_consumer_api.py` supports optional Capture DB, max-age, cursor, and poll interval arguments and starts the Poller when DB is supplied.
- `10_Ops/scripts/start_gateway.ps1` reads opt-in Capture configuration, validates it, appends the Capture arguments, and sets `PYTHONPATH` for `04_Core/src`.
- `10_Ops/scripts/restart_consumer.ps1` constructs only runner + `--bind` + `--port`; it does not apply the Capture configuration argument construction or the same PYTHONPATH setup.
- The current default configuration remains Capture disabled with DB path blank and max-age/cursor unset.

Therefore the restart path can silently omit Capture ingestion even when a valid Capture configuration is enabled. This is a confirmed static wiring defect/candidate for a separate PR. No code was changed.

## 4. Stage 4 full status and limits

Stage 4 is **PARTIAL**, not fully complete. Stage 4A static serving/readiness review is complete. Still required:

- Locate and inspect the Poller/Ingestor implementation and exact `received_at` age-gate behavior.
- Trace source_time through capture response, persisted row, normalized event, ingestor, Runtime, and API payload.
- Map 300-second freshness, capture cadence, poll cadence, request budget, cursor, restart/replay semantics.
- Distinguish receipt freshness from source freshness. Missing source_time remains UNVERIFIED; do not substitute receipt time as source proof.
- Do not adopt 240-second cadence or change the 300-second policy without explicit review/approval.

## 5. Next ordered stages

| Stage | Scope | Status |
|---|---|---|
| 1 | GitHub diagnosis and staged plan | COMPLETE |
| 2 | Local runtime identity/config inventory | COMPLETE (read-only) |
| 3 | Five bounded loopback GETs on existing PID only | BLOCKED — separate explicit approval |
| 4A | API/Runtime/Readiness static freshness review | COMPLETE |
| 4B | Poller/source-time/cadence/cursor contract audit | NEXT — GitHub-only source review |
| 5 | BWU-17 one-shot six Production captures | BLOCKED — approved session/time, credentials, isolated DB and separate authorization |
| 6 | BWU-18 source timestamp/cursor audit | BLOCKED — Stage 5 evidence required |
| 7 | BWU-19 isolated Consumer acceptance | BLOCKED — Stage 6 pass and separate authorization |
| 8 | BWU-20 E2E acceptance and Issue closure decision | NOT READY |

Stage 3 is not automatically authorized by this plan. Do not execute HTTP requests until the user separately approves the exact five GETs. Do not start/restart Consumer if listener is absent.

## 6. Local work grouping and safety boundaries

Canonical local path: `D:\chatgpr\AI-Kiwoom-Gateway`.

- Preserve the existing tracked modification and 3,162 untracked entries.
- Do not run tests or modify files in the canonical checkout.
- Group local work by major stage into one PowerShell block, preferably using a fresh isolated clone and a unique evidence folder.
- No GitHub Actions.
- No main modification, PR merge/retarget, or Issue close.
- No Consumer/Adapter lifecycle action without separate explicit authorization.
- No Provider/OAuth, Production Capture, DB content access, or config writes without separate explicit authorization.
- Keep READ_ONLY, `execution_enabled=false`, `orders_authorized=false`, official Capture disabled, P1–P10 and 300-second freshness policy unchanged.
- Do not delete or overwrite historical logs, DBs, worktrees, or run folders.

## 7. Independent review request / Claude

Claude review is not required to establish the static facts above; they are directly supported by GitHub source and test files. Before implementing a code change, request an independent review of:
- shared Capture argument builder design for start/restart parity,
- whether adding a serving-time freshness gate changes existing API/WebSocket contracts,
- timestamp provenance and behavior when source_time is absent.

The review must be read-only and must not modify branches, files, config, runtime, or PRs.

## 8. Current conclusion

The static source review confirms two distinct concerns:
1. Capture arguments are omitted by the restart script.
2. Snapshot serving paths inspected do not enforce elapsed-time freshness, while readiness tests do not cover staleness.

These are separate problems and should be addressed independently. Neither static finding proves the current live Consumer's complete root cause. Issue #22 remains OPEN; production recovery remains NOT PROVEN.
