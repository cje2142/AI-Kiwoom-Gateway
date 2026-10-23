# AI-Kiwoom-Gateway Issue #22 — 새 채팅 인계 요약 (2026-10-23 KST)

## 1. 프로젝트 목표와 작업 방식
- 저장소: https://github.com/cje2142/AI-Kiwoom-Gateway
- Gateway 역할: Kiwoom REST/OpenAPI+ 공용 연결·세션 관찰, Adapter 수명주기, localhost API, 이벤트 수신/버퍼링, 공통 정규화/계약, 인프라 진단 및 승인된 복구.
- 하위 프로젝트 스케줄·전략·대시보드 소유자가 아님.
- 원칙: 가장 낮은 실패 계층부터 복구; Adapter가 정상일 때 임의 재시작·재로그인·두 번째 OCX 금지.
- 사용자 요구: 원인 추측이 아니라 저장소 소스·Issue #22 기록·PR·실행 로그에 근거해 결론; 복잡한 구조나 무한 작업 확장 배제; 로컬 실행은 가급적 한 번의 그룹 작업; GitHub Actions 금지; main 수정/병합 금지; 공식 설정과 안전 플래그 유지.

## 2. 현재 결론 — 원인과 해결 가능성
**문제는 기술적으로 해결 가능하다.** 다만 현재 운영 런타임에서는 아직 해결 완료가 아니다.

### 증거로 확정된 내용
1. Issue #22는 2026-10-19 생성, 현재 OPEN. 404 자체는 라우트 부재가 아니라 스냅샷 객체가 없는 경우 발생한다. `GET /v1/markets/{market}/snapshot`은 ConsumerRuntime에서 snapshot이 `None`이면 404를 반환.
2. 2026-10-20 operator 승인 후 수행된 제한된 일회성 REST 캡처와 별도 테스트 Consumer에서 종단 간 성공 기록이 있음:
   - 시장 REST 6건 캡처, persisted/return_code 0, freshness gate 통과.
   - Poller `rows_seen=6`, stale/integrity reject 0, ingestor capture failure 0.
   - KOSPI/KOSDAQ snapshot, bundle, quality 모두 HTTP 200.
   - 원 기록: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6272452714
   - 이는 통합 경로가 구현 가능함을 입증하지만, 지속 공급/재시작 복구/현재 live Consumer 해결까지 증명하지는 않음.
3. 2026-10-23 live GET-only probe:
   - Consumer health READY/read_only=true였지만 KOSPI/KOSDAQ quality events 비어 있고 snapshot/bundle은 404.
   - 실행 중 Consumer PID 21216, command line은 `D:\chatgpr\AI-Kiwoom-Gateway\09_Validation\tools\run_consumer_api.py --bind 127.0.0.1 --port 18766`; `--market-capture-db` 관련 인자 없음.
   - 실행 트리는 branch `tooling/safe-offline-local-validation-20261014`, HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`; 작업 트리는 전반적으로 dirty/untracked 항목 보존 필요.
   - 실제 live OpenAPI에는 `/v1/diagnostics/market-ingest`가 없음. 이 working tree의 `consumer/app.py`도 해당 route를 포함하지 않아, diagnostics 404는 실행 소스 버전 불일치로 설명된다. 단, snapshot 404는 데이터가 없기 때문에 발생하는 별도 현상.
   - 기록: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6345327584 및 https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6345463629
4. Adapter는 18765에서 READY/Connected/PRODUCTION 및 futures realtime 상태로 관측됐고, HTTP.sys request queue는 Adapter 실행 파일 PID 17308로 매핑됨. 따라서 Adapter 전체 장애라는 증거는 없음.
5. Adapter stock realtime은 별도 opt-in이며 현재 disabled/empty지만, 이는 주식 실시간 스냅샷 경로에 관한 별도 문제다. KOSPI/KOSDAQ 집계 스냅샷의 직접 원인은 REST 시장 aggregate 이벤트 공급이 ConsumerRuntime에 들어오지 않는 것임.
6. Current main에는 opt-in `market_rest_bridge.py`와 Consumer poller가 존재하나, poller는 `--market-capture-db`를 전달한 경우에만 시작된다. 공식 main Ops config에서는 `consumer.market_capture.enabled=false`, `database_relative_path=""`; 따라서 기본 운영 Consumer는 자동으로 시장 REST event를 받지 않는다.
7. Adapter는 futures/stock realtime queue를 노출하지만 KOSPI/KOSDAQ `PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, `MARKET_INVESTOR_FLOW` 이벤트 공급자가 아니다. 이 이벤트들은 REST 캡처→정규화→ConsumerRuntime ingest 경로를 필요로 한다.
8. 과거 shadow ingest에서 `events_rejected=198` 관측. 200개 가량의 `ka90005` 후보 중 최신 market별 이벤트만 받아들이고 과거 행을 monotonic guard가 거부했을 가능성이 높지만, 각 행의 정확한 거부 사유는 기록으로 입증되지 않았다. 당시 모든 198개가 특정 이유로 거부됐다고 단정하면 안 됨.

## 3. 현재 GitHub 작업 상태
- Issue #22: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22 — OPEN
- PR #28 [진단 문서]: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/28 — Draft/open/unmerged
- PR #29 [durable feed contract]: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/29 — Draft/open/unmerged, 주로 계약/설계 문서
- PR #30 [writer/poller synthetic tests]: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/30 — Draft/open/unmerged
- PR #31 [reason-specific ingest diagnostics]: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/31 — Draft/open/unmerged
- PR #32 [bounded persistent read-only feed]: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/32 — Draft/open/unmerged. Known head `de6a2fde10f8ac52101d9db2a46e693c6fcecfcd`; base `ef438f7d939c1b1e7271ffc9342fa736c8b2789f`.
- PR #33 [grouped offline validation docs]: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/33 — Draft/open/unmerged.
- PR #34 realtime stock 0D probe is separate from KOSPI/KOSDAQ REST snapshot Issue #22.
- PR #35 stock guard offline test fix is separate/adjacent Ops work; SafeOffline PASS applies only to the two offline-test fixes.
- PR #36 [bounded feed finalization and acceptance]: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/36 — Draft/open/unmerged. Latest known head `a2dafe0d10863fdbd5ac4f41aa3c32ba6f11d314`; validation target `d21f626b17c5e6ffa765e75c39be285001491c8d`; feed source blob `eecd4ddaeec1431c8bb8da2e69bd0351a310807d`; tests blob `f7ae30712b2f888ed5e34a29c12bc7d1be93b540`; grouped script blob `2cbd6362a9d2f0d839221f9883d8fa3d0419e2fb`; acceptance doc blob `b06f4009f7c81ae4806d415fb868c3d2228f0c28`.
- No PR merged as per current records; main must remain unchanged. GitHub Actions prohibited.

## 4. Test status and security gate
- Historical offline tests passed:
  - 2026-10-20 integrated bridge selected tests: 57 passed, 1 warning.
  - 2026-10-22 PR #32 bounded-feed grouped offline tests: 57 passed, 1 warning.
  - 2026-10-23 PR #35 SafeOffline: 483 passed plus focused gates; this is not live market recovery evidence.
- These validate synthetic/offline code only, not current live Consumer data delivery.
- PR #36 has important finalization-consistency fix (atomic manifest writing; FINALIZATION_PENDING fail-closed; PASS run-state only after successful final manifest) with seven synthetic lifecycle tests, **but latest updated target has not yet had Python tests, PowerShell parse or SafeOffline execution**.
- Major security gate: Windows Defender flagged earlier downloaded PowerShell validation script as `Trojan:Win32/MalUri.A!cl` and removed it. Quick scan 0 threats is not enough; full scan/offline result and Protection History review were not yet confirmed in last record. **Do not redownload, restore, exclude, bypass ExecutionPolicy/Defender, or run that script until the security event is investigated and full scan/Protection History is clean.** The `-ConfirmFullScanCompletedNoThreats` parameter does not mean Microsoft has judged it a false positive.
- Do not claim new PR #36 test pass. Local validation was NOT run.

## 5. Remaining blockers — prioritized, not a new endless workstream
1. **Runtime-source mismatch:** existing Consumer loads old local checkout missing `/v1/diagnostics/market-ingest`; observed process also lacks capture DB flags.
2. **No durable live capture producer:** prior DB is one-shot and now stale. Existing poller only reads DB; it never calls REST itself. Current normal series script creates per-probe DBs and isn't an appropriate persistent source.
3. **Feed lifecycle gate:** persistent producer needs finite request/token budgets, hard deadline, no automatic retry, sequence/integrity/freshness checks, cooldown/lock and consistent final manifest/run state. PR #36 improves this but current version remains untested.
4. **Ops approval:** explicit max requests/token budget, permitted time window, run duration/stop policy and monitoring/rollback owner.
5. **Host security gate:** Defender alert must be resolved before running downloaded validation PS1.
6. **198 rejected events:** exact per-event historical reasons are unrecoverable from old aggregate count alone; new reason-specific counters help future runs, but don't overbuild historical logging.
7. **One-time passing consumer run isn't durable:** no persistent checkpoint on poller; cursor is explicitly supplied and resets on new process. Do not introduce a full distributed service, DB server, queue or multi-service architecture unless new evidence requires it.

## 6. Recommended smallest solution
No need to split the shared Kiwoom Adapter/OCX Gateway into a second gateway. Splitting would add login/session/port/lifecycle coordination risks and does not solve the root gap unless the new gateway also owns a real market REST producer.

Preferred minimal shape:
`bounded market REST producer (6 allowlisted requests/pass) → one persistent SQLite Raw DB/shared sequence writer → existing read-only Consumer poller/ingestor → ConsumerRuntime → KOSPI/KOSDAQ Snapshot/Quality/Bundle`
- Reuse existing `StorageWriter` / `StoreSequenceAllocator` and canonical schema; no new database technology.
- Producer is separate from Adapter's OCX realtime callback path but does NOT require a second OCX or a second gateway session.
- Keep Producer and Consumer separate responsibilities only at code/process boundaries if needed; avoid introducing additional broker session.
- Start with one bounded capture pass only; no always-on high frequency loop until necessity is established. Existing proposed conservative baseline from Issue #22 comment: 6 market requests total, at most 1 token request, max 60s runtime, freshness gate ≤300s, stop/no retries. This is proposed only, not approved authorization.
- For operation that requires periodic freshness, approve an explicit rate only after one-pass acceptance; avoid 90 requests/hour based on 240-second interval. Reuse a single shared capture for both downstream consumers.

## 7. Next actions (ordered and bounded)
**Stage A — Safe host gate, no GitHub changes first**
1. Confirm Windows Defender full scan completes with no active threats; review Protection History and confirm flagged file remains removed. If flagged again, stop and investigate, no bypass.
2. Do not run scripts until Stage A clean. Preserve dirty primary repository/worktree; never reset/clean/switch/pull the original `D:\chatgpr\AI-Kiwoom-Gateway` folder.
3. In a fresh isolated clone, pinned exact PR #36 head, verify hashes, PowerShell parse, focused synthetic pytest and SafeOffline. This is local-only, no Actions, no Production feed run and no live endpoints. If security gate not clear, defer validation and retain BLOCKED.

**Stage B — minimal design/validation cleanup on existing PR #32/#36 only**
4. Review PR #32 and PR #36 head-to-head and retain only the bounded Producer + existing Poller + atomic finalization changes. Avoid creating any new PR/stage.
5. Ensure acceptance tests cover: 6 market×endpoint combos; successful and failed HTTP/return_code; token/request caps; stale timestamps; payload SHA/size tamper; monotonically increasing sequence; DB writer/reader concurrency/WAL visibility; stop/deadline/error/429; lock contention; atomic manifest/state consistency; no config auto-enable; no orders.
6. Resolve the old 198 issue only for future runs using reason counters; don't try to invent historical row reasons.
7. Once focused/safe offline validation passes AND Defender gate is cleared, one grouped local result can be recorded.

**Stage C — operator-approved bounded runtime acceptance**
8. Keep official config disabled until fresh capture acceptance and explicit approval. Confirm max request/token budget. Proposed pilot only: six read-only data calls, max one token request, ≤60 sec duration, ≤300s input age, no retries and no periodic loop.
9. Use fresh capture DB in a clean isolated Consumer port, not current shared Consumer 18766; no Adapter restart/relogin or second OCX. Validate diagnostic route, cursor, row counts, stale/integrity/capture failure counters, all three events per market, `source_time/received_at` timezone-aware, quality state, both snapshots/bundles HTTP 200. Ensure snapshot not just HTTP 200 but fresh and fit-for-purpose.
10. Explain event rejections, especially if large 198-like count recurs. Fail closed if any unexplained integrity/freshness/request/manifest error.
11. Only after isolated acceptance, plan one separate explicit Consumer maintenance operation if needed. This must use official Gateway Ops, check protected checkpoints and active downstream consumers, preserve old process/checkout/logs, define rollback. No ad hoc process kill; Adapter should remain untouched unless proven lowest failed layer. User/owner approval required before live config or restart.
12. Issue #22 stays OPEN until post-change live KOSPI/KOSDAQ Snapshot, Quality, Bundle + diagnostics/freshness are all verified.

## 8. Non-negotiable invariants
- `main` unchanged; no PR merges.
- Do not run GitHub Actions.
- Keep `consumer.market_capture.enabled=false` and database path empty until explicit approval.
- `execution_enabled=false`; `orders_authorized=false`; read-only; localhost only; manual login only.
- Never expose app keys/secrets/tokens or raw private payloads.
- Do not touch port/PIDs or restart Consumer/Adapter without explicit authorization and confirmed operating window.
- Do not mutate, reset, clean, switch, or overwrite dirty primary checkout and untracked backups.
- Do not use the stock 0D realtime probe PR #34 as evidence of KOSPI/KOSDAQ REST snapshot resolution; it's separate.
- Work only from exact pinned commits/blobs and cite tested HEAD plus exit codes.
- Keep work bounded. If new acceptance work reveals another optional observability feature, defer unless it blocks proving one of the explicit gates.

## 9. Useful links
- Issue #22: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22
- Successful one-time end-to-end delivery: https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6272452714
- Integrated poller commit: https://github.com/cje2142/AI-Kiwoom-Gateway/commit/0925c64d4edab206b783d97ae1f3b9a40344bf97
- Latest handoff doc: https://github.com/cje2142/AI-Kiwoom-Gateway/blob/docs/issue22-grouped-postmarket-validation-20261023/10_Ops/docs/HANDOFF_AI_KIWOOM_GATEWAY_2026-10-23.md
- PR #32: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/32
- PR #36: https://github.com/cje2142/AI-Kiwoom-Gateway/pull/36
