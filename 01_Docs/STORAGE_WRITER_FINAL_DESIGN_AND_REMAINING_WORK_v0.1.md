# Central Storage Writer — Final Design and Required Work

작성일: 2026-12-02 (KST)
기준 저장소: `cje2142/AI-Kiwoom-Gateway`
기준점: `main@69d64c5fbb0e1043c42a9cee2b4d873b720350a3`
관련 보존 대상: PR #179 — Draft / Open / Unmerged
작업 브랜치: `feat/central-storage-writer-p1-20261202`

## 1. 목적과 범위

Gateway v0.1의 Raw-first 저장 계약을 운영 Runtime에 연결한다. 이 작업은 새 Writer daemon을 추가하거나 Consumer Stock Bridge를 저장 Writer로 바꾸는 작업이 아니다. 단일 in-process ingestion Runtime이 공통 Queue와 Writer 수명주기를 소유하고, REST/system Raw 및 Realtime Raw를 목적지 Backend로 분기하는 작업이다.

## 2. 최종 구조 — 확정

```text
Collectors
  -> Raw Capture Builder
  -> bounded Central Storage Queue
  -> one in-process StorageWriter worker
       -> SQLite backend: REST/system Raw
       -> Realtime NDJSON backend: append-only Raw segments
            + SQLite raw_segment catalog
  -> StorageAck
```

- StoreSequenceAllocator는 Gateway 저장 파이프라인에서 단일 소유하며, 모든 capture에 대해 공통 Writer가 정확히 한 번 할당한다.
- REST와 Realtime은 같은 queue, worker, global sequence ordering, ACK/failure contract를 사용한다.
- Realtime backend는 NDJSON append와 segment catalog 갱신을 수행하지만, 별도 sequence allocator나 독립 Writer queue를 소유하지 않는다.
- 동일 SQLite DB에 독립적인 두 writer를 동시에 운용하지 않는다.
- 별도 OS daemon/process는 요구하지 않는다. Runtime composition root가 store, allocator, backend(s), queue, writer, collector lifecycle을 소유한다.
- Consumer Stock Bridge는 Adapter HTTP -> in-memory ConsumerRuntime 경로를 유지한다. Writer DB와 결합하지 않는다.

## 3. 저장·내구성·순서 계약

- `store_sequence`는 DB allocator에서 원자적으로 예약하고, 단조 증가·unique·never-reuse를 보장한다. 실패로 생긴 gap은 허용한다.
- Queue가 full이면 sequence를 할당하지 않는다. 즉시 `COLLECTED_NOT_PERSISTED`를 반환하고 overflow/rejection 원인을 진단 가능하게 한다.
- SQLite 저장 성공은 commit 성공 이후에만 `PERSISTED`로 ACK한다.
- NDJSON append 성공은 현재 구현의 write + flush 완료를 의미한다. 이는 `fsync` 또는 power-loss durability 보증과 동일하지 않다. 성능·내구성 검증 전 fsync 의무를 암묵적으로 추가하지 않는다.
- 저장 payload 실제 bytes 기준 hash, closed segment의 event count / first·last sequence / size / SHA256을 유지한다.
- replay는 `store_sequence ASC` 기준이고, corrupt/미검증 segment는 정상 replay 대상이 아니다.
- retention/deletion은 사용량과 처리량을 측정하기 전 비활성 상태를 유지한다.

## 4. 실패·복구 정책

- Sequence allocation 실패, SQLite commit 실패, NDJSON append 실패는 저장 실패 ACK와 health/metric/audit 증거를 남긴다. 이미 할당된 sequence는 재사용하지 않는다.
- NDJSON append 후 catalog progress 실패 등 결과가 모호한 경우 자동 append 재시도 금지. 동일 capture 중복 기록을 만들지 말고 recovery-required 상태로 남긴다.
- 파일 append와 SQLite commit은 원자적 단일 트랜잭션이 될 수 없다. recovery scanner는 read-only로 JSON line shape, capture_id, sequence, payload hash, event count, file size, segment hash를 대조한다. 잘린 마지막 line과 metadata mismatch를 구분한다.
- v0.1 schema의 `raw_segment.status` CHECK에 없는 `RECOVERY_REQUIRED`를 추가하지 않는다. 우선 기존 status와 `storage_audit.details_json`, Runtime health를 이용한다. 스키마 변경은 v0.1로 표현 불가능하다는 테스트 증거가 확보된 경우에만 별도 v0.2 설계로 다룬다.
- Catalog progress/close는 대상 row 수가 정확히 1인지 검사한다. 상태전이는 OPEN에서만 허용하고, 누락·이미 닫힌 row를 성공으로 취급하지 않는다.
- `close_all`은 catalog close 성공 전에 active segment tracking을 제거하지 않는다. close 실패 시 handle/tracking을 보존하고 shutdown 실패를 상위 Runtime에 전파한다.
- Worker가 예기치 않게 중단될 경우 현재 처리 중인 요청과 대기 요청의 Future를 빠짐없이 settle하고, worker health를 FAILED로 기록한다.
- shutdown은 intake/collector 중지 -> accepted queue drain -> realtime segment close -> capture_session finalize -> store close 순서를 따른다. close 오류를 정상 종료로 위장하지 않는다.

## 5. 구현 단계 — 남은 필수작업

### P1 — Storage Backend / SQLite catalog 안전성
1. Backend protocol 및 backend 결과/ACK 경계를 정의한다. Writer가 sequence와 request lifecycle을 소유한다.
2. SQLite catalog progress/close에 rowcount=1 및 OPEN 상태전이 검증을 추가한다.
3. storage_audit 기록 API와 성공 상태변경에 대한 transactional audit 경계를 설계·구현한다. 실패 audit는 catalog rollback 이후 별도 기록 경로를 제공하되 audit 실패가 원래 저장 실패를 감추지 않도록 한다.
4. 신규 단위 테스트: missing row, duplicate close, invalid transition, audit insert/commit failure, rollback.

### P2 — Generic StorageWriter lifecycle
1. bounded queue와 명시적 intake lifecycle(NEW/RUNNING/CLOSING/CLOSED/FAILED).
2. start/stop 동시 호출, submit during close, queue full, cancellation/timeout, duplicate stop을 결정적으로 처리.
3. 각 dequeued item에 task_done을 보장하고, worker fatal failure 때 현재·대기 Future를 모두 완료.
4. queue full은 sequence 미할당, 즉시 COLLECTED_NOT_PERSISTED를 보장.

### P3 — Realtime backend 통합
1. RealtimeSegmentStorageWriter에서 독립 allocator/sequence 발급 제거.
2. Central Writer가 준 sequence와 backend context만 사용.
3. append -> catalog progress 실패를 ambiguous/recovery-needed로 기록하고 자동 재append 금지.
4. close 실패 시 active segment tracking 유지.
5. read-only reconciliation 검사 및 failure-injection 테스트 구현.

P3 구현 메모(2026-12-03):
- RealtimeSegmentStorageWriter에서 StoreSequenceAllocator 의존성과 독립 async submit()/StorageAck 생성 경로를 제거하고 `append(capture, store_sequence=...) -> storage_location` backend contract로 변경.
- Central StorageWriter에 선택적 realtime backend dispatch를 추가. `RAW_REALTIME_EVENT`는 Realtime backend, 기타 Raw는 기존 SQLite raw_capture backend로 전달되며 sequence 할당 및 StorageAck는 Central Writer가 소유.
- Realtime backend boundary에서 endpoint, capture_type, symbol, positive store_sequence를 검증.
- NDJSON append 뒤 catalog progress 실패는 `AmbiguousStorageCommitError`로 분리하고 해당 segment key를 quarantine. 후속 append/close를 차단하여 자동 재append/정상 close를 금지.
- NDJSON 파일 append 예외 시 segment writer를 failed로 전환하고 backend active key도 quarantine하여 같은 파일에 추가 기록하지 않도록 한다.
- close catalog 실패 시 기존 active segment tracking 유지.
- collector source를 대조한 결과 Realtime Collector는 이미 `storage_submitter(capture)` callback을 받고 REST Collector는 `StorageWriter.submit(capture)`를 사용한다. Collector 변경 및 runtime composition wiring은 P4 범위로 남겨두며 이번 P3에서 Ops/collector 실행 경로는 수정하지 않음.
- P3 synthetic failure injection 추가: catalog progress failure 이후 append/close 차단, NDJSON append failure 이후 segment quarantine, close failure tracking retention. Central Writer mixed SQLite/Realtime/SQLite submission 순서가 공통 sequence 1/2/3 및 올바른 backend routing을 유지하는 테스트 추가.
- Read-only `reconcile_session(session_id)`를 Realtime backend에 추가. catalog의 `file_path`를 읽어 JSON line shape, capture_id 존재, store_sequence 유효성/단조성, event count, first/last sequence, file size, closed segment SHA-256을 대조하고 `CLEAN`/`MISMATCH` 및 issue 목록을 반환. 파일 및 DB를 수정하지 않는다. Synthetic clean/tamper test는 파일 byte 불변성을 검사한다.
- 사용자 Windows 검증(2026-12-03), exact HEAD `10d7896127f71e60ce32ac8ff29221e7f88e57c0`: compileall PASS, P3 targeted 15 passed / 2 failed. 실패는 (a) AmbiguousStorageCommitError 문구에 대한 테스트 regex 불일치, (b) Central Writer stop에서 Realtime backend close가 자동 호출된다고 가정한 테스트 기대 오류였다. 두 테스트 기대를 source contract에 맞게 수정했으며, 그 이후 변경과 reconciliation 추가분은 아직 Windows 재실행되지 않았다. 상태는 **IMPLEMENTED — WINDOWS VALIDATION PENDING**이며 P3 PASS로 간주하지 않는다.

### P4 — Runtime composition root
1. 하나의 ingestion Runtime이 store/allocator/backends/writer/collectors lifecycle을 구성·소유.
2. REST/system 및 Realtime collector 모두 공통 submit contract 연결.
3. Consumer Stock Bridge, Adapter HTTP ingress, existing in-memory ConsumerRuntime과 분리 유지.
4. Ops 실행은 이 구성과 synthetic integration validation이 통과한 뒤에만 별도 검토. 지금 단계에서는 Ops 시작 경로를 변경하지 않는다.

### P4 — Runtime composition root

P4 implementation note (2026-12-03):

- Added `runtime/storage_ingestion.py` with an explicit `StorageIngestionConfig`, `StorageIngestionComponents`, and `StorageIngestionRuntime`.
- The composition root owns exactly one `SQLiteStore` connection, one `StoreSequenceAllocator`, one `RealtimeSegmentStorageWriter`, and one `StorageWriter`. The allocator receives `store.connection` by identity; it must not open or own a second SQLite connection.
- The existing REST collector injection point receives the single `StorageWriter` instance. The existing realtime collector callback receives the bound `StorageWriter.submit` method. Both families therefore enqueue into the same bounded queue, worker, sequence allocator, backend dispatcher, and ACK contract.
- Existing collectors/transports are constructed outside this composition root and passed in explicitly. The root does not create TokenManager, acquire OAuth tokens, instantiate network transports, connect/reconnect WebSocket sessions, send subscriptions, or start/stop collector runners. Existing runner/network lifecycle remains with its current host.
- All database/schema/realtime paths, session metadata, queue capacity, and sequence range size are explicit config inputs. There is no environment/config autodiscovery and no production defaults.
- Startup is explicit: schema initialization -> capture_session creation -> allocator/backend/writer construction -> writer start -> collector submitter injection. Collector injection points are validated before opening the database.
- Shutdown is a single shared task: replace collector intake callbacks with rejecting submitters -> drain/stop Central Writer -> close realtime segments only if writer closed cleanly -> finalize capture_session CLOSED or CRASHED -> close the one Store connection. A failed drain does not close realtime segments.
- Startup failure attempts writer stop, realtime close only after a clean writer stop, CRASHED session finalization, and Store close. Errors are propagated; no success state is returned.
- Consumer Stock Bridge, Adapter HTTP ingress, and ConsumerRuntime are not imported or modified. Ops scripts, production startup paths, live process state, and order/execution paths are not wired.
- Added synthetic integration coverage for one-writer injection, same-connection allocator ownership, a persisted Raw capture, idempotent/concurrent stop and session finalization, invalid injection-point rejection before DB open, and startup writer failure cleanup. These tests are source additions only until Windows execution is reported.
- User Windows validation (2026-12-03 KST), exact P4 HEAD `8bb4d955563d41fe769fe7a3b449dd81bfda43bf`: `compileall` PASS; P4 composition + P2 writer lifecycle + P3 realtime catalog targeted set **22 passed / 0 failed (0.85s)**. Same Worktree P1 regression set (`test_sqlite_segment_catalog_safety.py`, `test_realtime_segment_catalog.py`, `test_storage_failure.py`, `test_raw_first_pipeline.py`, `test_capture_session_finalization.py`) **21 passed / 0 failed (0.96s)**. The pytest-asyncio fixture loop scope deprecation warning was non-failing. P4 state: **PASS — TARGETED WINDOWS VALIDATION**. This is not a full-suite or Ops/live runtime validation; P5 acceptance coverage remains required. Do not enable Ops or production collector startup from this result alone.

### P5 — 수용 테스트 및 운영 게이트

Required acceptance matrix:
- REST SQLite success/failure and Raw-first contract.
- Realtime NDJSON append, rotation, close, catalog consistency and read-only reconciliation.
- Mixed REST/Realtime captures through one Runtime, bounded queue, one Worker and one Global Sequence stream.
- Queue saturation: immediate `COLLECTED_NOT_PERSISTED`, `StorageQueueFull`, and no Sequence allocation for the rejected item.
- NDJSON append success + catalog progress failure: ambiguous ACK, quarantine, no automatic duplicate append.
- Close failure: active tracking/catalog OPEN preservation and Runtime shutdown failure propagation.
- Worker fatal failure: settle current and queued Futures, queue accounting completed, session CRASHED.
- Start/stop race, submit-during-close, cancellation isolation, concurrent stop callers.
- Restart with a reserved Sequence range: unused values are skipped, never reused.
- Corrupt/trailing-partial segment: read-only reconciliation returns MISMATCH and does not mutate evidence. Production replay remains gated on verified segment status; this phase does not implement a new replay command.

P5 implementation note (2026-12-03):
- A dedicated branch `feat/storage-acceptance-p5-20261203` was created from P4 validated/documented HEAD `fb0101e97bda9a7c7ecfbd9ee8739fb1554bb24f`.
- Added `08_Tests/integration/test_storage_acceptance_p5.py` for system-level mixed routing/global sequence, queue saturation/no sequence for rejected work, sequence reservation gap across Runtime restart, fatal Worker Future settlement, and realtime catalog close failure/session CRASHED.
- Hardened `StorageIngestionRuntime.writer` to be unavailable outside RUNNING and serialized Runtime submit admission against the lifecycle state lock. This prevents new Runtime API submissions from crossing the STOPPING transition; collector-facing callback replacement still forms the intake stop gate.
- Existing P1/P2/P3/P4 tests remain the regression suite; no production/ops path or Consumer/Adapter boundary is modified.
- P5 status: **IMPLEMENTED — WINDOWS ACCEPTANCE VALIDATION PENDING**. Execute only against an isolated temporary DB/path. A full acceptance pass is not established until user Windows runs compileall, P5 acceptance tests and the combined P1-P4 regression set.


## 6. 단계별 완료 기준과 진행 게이트

- 각 P단계는 변경 범위·blob SHA·테스트 수용 기준을 기록한다.
- 사용자 Windows 환경 검증이 필요한 단계는 전용 worktree에서 사용자가 명령을 실행하고 결과를 제공한다. 원격 GitHub 소스 반영만으로 Windows PASS를 주장하지 않는다.
- P1/P2/P3/P4는 각각 독립 검토 가능한 변경 단위로 분리한다. 통합 테스트가 통과하기 전 Ops 활성화 금지.
- 현재 이전에 수행된 baseline 결과는 7개 storage 테스트 파일, 13 passed / 0 failed이며, 이는 기존 구현의 baseline 회귀 확인일 뿐 새 Writer 통합 완료 증거가 아니다.

## 7. 보존·안전 가드레일

- `main` 직접 변경·커밋·병합 금지.
- PR #179 목적에 Storage Writer를 혼합하지 않는다. PR #179는 Draft/Open/Unmerged 유지.
- GitHub Actions 실행 금지.
- Adapter/Consumer 프로세스 제어, 신규 HTTP 진단 GET, relogin 금지.
- 운영 DB/SQLite/WAL/SHM 파일 접근 금지. 신규 구현 검증은 synthetic isolated DB만 사용.
- OAuth/provider credential, 주문·거래 실행, 신규 live realtime capture 금지.
- Branch/worktree/backup/evidence 삭제, reset/clean/stash/prune 금지.
- 사용자 로컬 Windows PowerShell은 사용자가 실행한다. 미실행 작업을 실행 완료로 서술하지 않는다.

## 8. 현재 진행상태
- P5 acceptance implementation is isolated on `feat/storage-acceptance-p5-20261203`, branched from P4 documented/validated commit `fb0101e97bda9a7c7ecfbd9ee8739fb1554bb24f`. Synthetic acceptance tests were added; no Windows execution has yet been reported for P5.

- P3 Windows targeted validation (2026-12-03), exact HEAD `16b58eb73d94a8e939b681b4c6116b6d23127c5b`: compileall PASS and realtime catalog + storage writer lifecycle tests **18 passed / 0 failed (0.71s)**. This closes P3 targeted Windows validation; it is not a full-suite or Ops validation.
- P4 implementation is isolated on `feat/runtime-composition-p4-20261203`, branched from the P3 validated HEAD above. Initial source adds `StorageIngestionRuntime`; targeted tests and design notes are being added. It has not been Windows-validated and does not alter main or PR #179.



- 최종 설계 방향 및 P1~P5 남은 필수작업을 이 문서에 고정.
- 기존 13-test baseline PASS는 이전 사용자 실행 결과이며, 신규 변경 검증과 구분한다.
- P1 초기 변경은 별도 브랜치에 반영됨: SQLite raw_segment progress/close rowcount 및 OPEN 상태 검사, 선택적 atomic audit insert, Realtime audit metadata 전달, close 실패 시 in-memory active tracking 보존.
- 추가한 synthetic tests: segment missing/closed conflict, duplicate close, audit transaction rollback, close tracking retention.
- 사용자 Windows 격리 worktree 실행 증거(2026-12-02): exact HEAD `d60942d6a077909cd1285791ad4983dd94a0ecc7`, `compileall` PASS, 신규 P1 test 및 realtime/storage/finalization 회귀 테스트 16 passed / 0 failed (0.72s). pytest-asyncio의 기본 fixture loop scope 미설정 deprecation warning 1건은 있었지만 실패는 아님. P1 상태는 **PASS — TARGETED WINDOWS VALIDATION**. 전체 테스트 스위트 검증은 아님.
- 현재 P1에 포함하지 않은 사항: backend Protocol/dispatch, bounded queue/lifecycle, allocator 통합, recovery scanner, Runtime composition root.
- Windows 검증 증거는 PR #179 코멘트 `7348026253`에 요약 백업. PR #179의 소스·목적은 변경하지 않았으며, 해당 코멘트는 교차 PR 작업 기록용 evidence note다.
- P1을 닫고 **P2 구현 초안**을 동일 전용 브랜치에 반영했다. Writer lifecycle 상태(NEW/RUNNING/CLOSING/CLOSED/FAILED), bounded queue, queue-full no-sequence rejection, submit cancellation isolation, worker fatal/cancel Future settlement, stop/drain completion event를 구현했다.
- P2 lifecycle 통합 테스트 10개를 추가했다: idempotent start/stop, queue full/sequence 미할당, caller cancellation, worker fatal, submit/stop race, pre-start submit rejection, invalid queue capacity, full-queue graceful stop, worker cancellation settlement, stop/fatal race.
- REST Collector의 `StorageWriter.submit` 호출 및 Realtime Collector submitter callback은 변경하지 않았다.
- 초기 P2 검증용 테스트 실행에서 worker cancellation/fatal 경로의 Future settlement 결함 가능성을 확인하여 수정했다. `_run`은 dequeued current request를 정상 `_persist_request` 완료 전에 해제하지 않고, 예외 경로에서 task_done을 정확히 한 번 처리한다. `_finish_stop`은 worker task 자체의 cancellation을 StorageError로 표준화한다. fatal worker 테스트는 저장 allocator의 일반 예외가 아니라 `_persist_request` 자체에 synthetic fatal exception을 주입하도록 수정했다.
- 수정 HEAD `df838f3941bcc85e82aab34b2a6b406aaee613ae` (테스트 파일 반영 커밋; branch HEAD 기준)에서 원격 정적 재검토 완료. Windows compile/pytest 검증은 아직 미실행이며 현재 상태는 **IMPLEMENTED — LOCAL VALIDATION PENDING**이다. 앞선 멈춘 pytest 실행은 PASS 증거로 인정하지 않는다.
- Windows targeted validation (2026-12-02): exit-signal diagnostic passed and idle `start/stop` regression passed on `2e0f616`; next full P2 run on `34f9f0b` produced 10 passed / 1 failed, while P1 regression suite produced 18 passed. The remaining P2 failure was `test_stop_and_worker_failure_race_completes_without_hanging`: fatal worker exit left the queued `_STOP` control item behind (`queue_size=1`). This is not a P2 pass.
- P2 종료 프로토콜 수정(2026-12-03): bounded Queue에는 `_WriteRequest`만 유지한다. stop()은 submit()과 같은 `_state_lock` 아래에서 intake를 CLOSING으로 전환하고 `_closing_event`를 설정한다. Worker는 `asyncio.wait(queue.get(), closing_event.wait())`로 유휴 상태에서 종료 신호를 받고, 이미 수락된 요청을 drain한 뒤 queue가 비면 종료한다. 종료 sentinel을 제거했다. 추가 fatal 종료 경합 수정으로 `_run()`의 finalizer가 `_state_lock`을 기다리지 않도록 변경해 stop Coordinator와 Worker 간 잠금 대기를 제거했다. lifecycle 테스트 11개에서 queue_size=0 및 `Queue.join()` 완료도 검사한다.
- 사용자 Windows 검증(2026-12-03 KST), 정확한 HEAD `4d24f4a66556ec73fccd4d4681abfad69b54ec64`: `python -m compileall -q .\\04_Core\\src` PASS, `test_storage_writer_lifecycle.py` 11 passed / 0 failed (0.43s), P1 regression 5-file set 18 passed / 0 failed (0.67s). pytest-asyncio fixture loop scope deprecation warning 1건은 실패가 아닌 경고. P2 상태는 **PASS — TARGETED WINDOWS VALIDATION**이며 전체 테스트 스위트 검증은 아니다.
- P2 Windows 검증 전에는 P3~P5 및 Ops wiring으로 확장하지 않는다.

- 사용자 Windows 검증(2026-12-03 KST), P5 branch HEAD `afc649a65e16bd49f13a40914f8282b5ad31194f`: P5 acceptance test **5 passed / 0 failed**. Combined P1-P4 regression set reported **1 failed, 36 passed**; the only failure was the pre-existing P4 assertion in `test_storage_ingestion_runtime.py` expecting `"not started"`, while the P5 runtime's intentional RUNNING-only writer accessor raises `"not available"` in NEW state. This is a stale test expectation, not a runtime behavior failure. Updated that assertion on the P5 branch; rerun compileall, P5 acceptance, and the full combined regression set at the new HEAD before declaring P5 PASS. Pytest-asyncio fixture loop scope warning is non-failing.

- 사용자 Windows 최종 검증(2026-12-03 KST), exact P5 source HEAD `4f92dccec158814af2c2a311fbb2558cf2b258d6`: `python -m compileall -q .\\04_Core\\src` PASS; `test_storage_acceptance_p5.py` **5 passed / 0 failed (0.29s)**; combined P1-P4 regression set (`test_storage_ingestion_runtime.py`, `test_storage_writer_lifecycle.py`, `test_realtime_segment_catalog.py`, `test_sqlite_segment_catalog_safety.py`, `test_storage_failure.py`, `test_raw_first_pipeline.py`, `test_capture_session_finalization.py`) **37 passed / 0 failed (1.27s)**. The pytest-asyncio fixture loop scope deprecation warning appeared in both pytest invocations but was non-failing. P5 status: **PASS — TARGETED WINDOWS ACCEPTANCE VALIDATION**. Scope remains synthetic isolated-path acceptance only; this does not authorize Ops wiring, live collectors, production DB access, or real trading operations.

## 9. 운영 연결 검토 및 승인 경계 (2026-12-03 KST)

### 9.1 검토 판정

**P1~P5 Storage Pipeline 구현 및 합성 Windows 검증은 PASS. 운영 프로세스 연결은 아직 승인되지 않음.**

근거:
- P5 exact source HEAD `4f92dccec158814af2c2a311fbb2558cf2b258d6`: compileall PASS, P5 acceptance 5 passed, P1~P4 regression 37 passed. 이 검증은 synthetic capture와 isolated temporary DB/path를 사용한 targeted acceptance다.
- `StorageIngestionRuntime`은 이미 생성된 REST/Realtime Collector 객체에 `_storage_writer` / `_storage_submitter`를 주입하지만 Collector/Runner의 start/stop을 소유하지 않는다.
- `RealtimeSubscriptionRunner.run()`은 별도의 장기 수신·재연결·재구독 루프이며 composition root와 lifecycle coordination이 없다.
- `10_Ops/scripts/start_gateway.ps1`는 Adapter와 Consumer만 시작한다. StorageIngestionRuntime 구성/기동/상태감시는 구현되어 있지 않다.
- `stop_gateway.ps1`는 Consumer와 Adapter를 중지할 뿐, Collector intake stop -> Writer drain -> Realtime segment close -> session finalize -> Store close의 순서를 소유하지 않는다.
- `status_gateway.ps1` 및 `stable_ops_readiness.ps1`는 StorageWriter/Runtime health, active session, queue depth, segment reconciliation 또는 disk pressure를 판정하지 않는다.
- 현재 Ops config에 storage runtime의 경로·queue·sequence/session 설정과 운영 활성화 gate가 없다.
- `BaseRestCollector.collect()`는 REST 호출 이후 persistence ACK를 기다린다. Realtime runner는 계속 frame을 수신하며, 저장 submitter 교체만으로 runner가 정지하거나 in-flight frame 처리가 끝났다고 증명되지 않는다.

### 9.2 승인된 범위 — Host Integration 준비 작업만

전용 브랜치 `feat/storage-ops-host-integration-gate-20261203`에서 다음 설계·구현·합성 검증을 진행할 수 있다.
1. **Lifecycle-owning host:** collector/runner start, intake gate, in-flight task drain, runner close를 명시적으로 소유하는 host/composition contract.
2. **Atomic shutdown order:** new intake 차단 -> REST/Realtime 수집 runner 중지 -> in-flight capture submit 완료 -> Central Writer drain -> Realtime segment close -> session finalize -> Store close. 중간 단계 실패 시 later success 단계로 진행하지 않고 FAILED/CRASHED와 evidence를 남긴다.
3. **Startup rollback:** Storage Runtime이 RUNNING/healthy가 되기 전 collector/runner가 네트워크 수집을 시작하지 않게 한다. 부분 기동 실패 시 안전한 역순 cleanup.
4. **Ops fail-closed gates:** 별도 storage config 및 explicit disabled-by-default activation switch, startup preflight, Runtime health/queue/session/disk evidence, stop integration을 설계한다. 기존 Ops 스크립트의 동작 변경은 synthetic tests와 diff review 후에만 별도 승인.
5. **Adapter/Consumer boundary:** Consumer Stock Bridge, Adapter HTTP ingress, in-memory ConsumerRuntime은 기존대로 독립 유지. 주문/실행 경로, OAuth/login, production adapter process, live subscription은 변경 금지.
6. **Failure injection:** storage startup fail, collector startup fail, runner failure, queue saturation, writer fatal, ambiguous append/catalog failure, close failure, disk/path/permission failure, concurrent stop/cancellation, process termination simulation.
7. **Operational observability:** StorageRuntime lifecycle status, queue depth/capacity, accepted/rejected/persisted/failed counts, worker health, session status, open/quarantined segment counts, reconciliation result, free disk space. Secret/raw payload를 Ops status/log에 노출하지 않는다.
8. **Isolation:** 우선 in-process fake transports/collectors와 synthetic DB/path만 사용. No production DB/WAL/SHM, no OAuth token, no real Adapter/Consumer process, no Kiwoom network/login, no live realtime subscription. No GitHub Actions.

### 9.3 승인되지 않은 범위

다음은 이번 승인에 포함되지 않는다.
- 운영 Gateway에서 Storage Runtime 활성화 또는 `ops_config_v0.1.json`에 enable=true 설정
- `start_gateway.ps1`, `stop_gateway.ps1`, `status_gateway.ps1`의 production behavior 변경
- production path/DB open, migration 또는 기존 runtime data touch
- Adapter/Consumer 기동·중단, OpenAPI+ login, token acquisition, live REST/Realtime request/subscription
- 실제 운영 market data ingestion, retention/delete/replay apply, recovery automation
- 주문/매매/execution, PR merge, main update, GitHub Actions
- 검증 없는 READY 또는 production-ready 판정

### 9.4 운영 연결을 다시 심사하기 위한 종료 기준

모든 조건을 동일한 feature-branch HEAD에서 입증해야 한다.
- Collector/Runner/Host lifecycle ownership과 in-flight drain 테스트 PASS.
- Startup/stop/failure/cancellation/race failure-injection tests PASS.
- Ops start/stop/status integration tests가 StorageRuntime을 fail-closed로 감시.
- Runtime health와 disk/queue/session/segment state가 sanitized evidence에 나타나며 health blind spot 없음.
- Existing Consumer/Adapter isolation and read-only execution-disabled invariants 회귀 테스트 PASS.
- Windows isolated validation: compileall + 신규 host/Ops tests + P1~P5 regression PASS.
- 운영 경로 수정은 해당 증거·diff 검토 후 별도 명시 승인을 받아야 한다. 이 섹션 자체는 production activation approval이 아니다.

**결론:** 현재 StorageWriter는 synthetic acceptance를 통과했으나 Ops host가 lifecycle owner가 아니다. 지금 승인하는 것은 운영 연결을 위한 격리된 Host Integration Gate 작업뿐이다. 실제 운영 enable/수집 개시는 후속 검토 및 별도 승인 전까지 BLOCKED다.


### REST Scheduler 연결 작업 (2026-12-03 KST; Windows validation pending)

전용 브랜치: `feat/storage-ops-host-integration-gate-20261203`

- Added `scheduling/rest_scheduler.py` with immutable `RestSchedule`, `RestScheduleResult`, and bounded `RestScheduler`.
- Scheduler accepts explicit request factories and submit callbacks. It does not construct `CollectorRequest`, transports, token managers, or endpoint policy; it does not perform any live request at construction/import time.
- Trigger loops enqueue into a bounded queue. Queue-full triggers are rejected and counted; they are not silently expanded into an unbounded backlog.
- One worker processes queued items; work for a given collector is serialized. `min_interval_sec` enforces a minimum start interval per collector. This is a single-worker queueing contract, not a parallel scheduler.
- Request-factory and collector exceptions are surfaced as sanitized `RestScheduleResult` status/error type values; exception text, tokens, payloads, and credentials are not included in scheduler health.
- `StorageIngestionHost.rest_schedule()` binds each schedule to the exact registered collector through `rest_submitter_for()`; Host's `attach_rest_scheduler()` takes lifecycle ownership.
- Host shutdown first stops attached Scheduler trigger loops and drains their accepted queue, then rejects new Host operations, stops generic runners, waits for remaining Host operations, and finally stops Storage Runtime. Context-scoped drain admission is used so only callbacks routed through the attached scheduler can enter while that queue drains.
- Added `08_Tests/integration/test_rest_scheduler.py` (6 tests) and two Host/Scheduler composition tests in `test_storage_ingestion_host.py`. These cover bounded queue saturation, minimum spacing, duplicate schedule IDs, request-builder failure, scheduler stop cancellation shielding, Host-bound callback admission, queued operation persistence, and post-stop rejection.
- Current source implementation is NOT Windows-validated. A source review identified an important semantic constraint: one worker means no concurrent same-collector execution; overlap is prevented by serialization, not by running multiple workers and rejecting simultaneous requests.
- Current Scheduler is a generic periodic trigger layer only. No endpoint catalogue / production schedule table / application factory has been wired. Any actual cadence, request body, endpoint enablement, and live collection still require separate explicit configuration/review.
- No Ops scripts/config, production transport, endpoint registry, token manager, Adapter/Consumer, DB or network behavior was changed.

### Windows 검증 실패 기록 (2026-12-03 KST)

사용자 실행 exact HEAD `c141e9dfa4301787f8b91b6951723ed4bbb0a5aa`:
- `compileall`: PASS
- REST Scheduler + Host + Runtime + P5 integration set: **6 failed / 25 passed**
- Host preflight policy: **9 passed**
- Worktree: clean

실패:
- Scheduler 실행 진입 전 timeout 4건 (`test_scheduler_uses_host_submitter_and_drains_before_close`, collector serialization/min-interval, queue saturation, stop waiter cancellation).
- Host operation gate rejected-operation contract 1건.
- Host-owned Scheduler shutdown state/drain contract 1건.

이 결과는 REST Scheduler PASS가 아니다. 수정 커밋은 Windows 재검증 전 source-only 상태로 구분한다. P1~P5는 영향받은 기존 regression tests를 함께 통과해야 한다.

**REST Scheduler status: IMPLEMENTED IN FEATURE BRANCH — WINDOWS VALIDATION FAILED AT c141e9d; FIXES PENDING REVALIDATION — NO PRODUCTION ACTIVATION.**

## 10. Host Integration 작업 기록 (2026-12-03 KST)

전용 브랜치: `feat/storage-ops-host-integration-gate-20261203`

### 구현 반영
- Added `runtime/storage_ingestion_host.py` with `StorageIngestionHost` and named `StorageRunnerBinding`.
- Host starts StorageIngestionRuntime first and launches runner tasks only after Runtime reaches RUNNING.
- Host shutdown rejects new Host lifecycle activity, cancels and awaits runner tasks, invokes explicit runner close hooks in reverse registration order, then requests Runtime shutdown.
- Runtime stop now accepts `force_crashed`; Host passes it when runner cancellation/close reports an error so capture_session is finalized as CRASHED instead of falsely CLOSED.
- Added synthetic Host integration tests for startup ordering, persisted raw before orderly shutdown, runner-close failure, and storage-start rollback.
- Added `10_Ops/config/storage_ingestion_host_v0.1.json`; enabled=false, activation_authorized=false, SYNTHETIC_ONLY, production/network/OAuth/live subscription/execution/orders all prohibited. This file is policy-only and is not consumed by the existing Gateway start script.
- Added `10_Ops/scripts/test_storage_host_preflight.ps1`; it reads and validates only the policy file and reports POLICY_VALID_DISABLED. It intentionally does not inspect or open a DB, process, or network endpoint.
- Added Windows PowerShell policy tests under `08_Tests/unit/test_storage_host_preflight_policy.py`, including unsafe flag/path/capacity/disk-floor rejection. These are source additions pending user Windows execution.

### Host Windows 검증 완료 (2026-12-03 KST)

- User-run PowerShell validation at exact HEAD `28f71844849259c5f50e1bd736f7b6875bb1ed8d`: `python -m compileall -q .\\04_Core\\src` PASS; Host + Runtime + P5 integration tests **23 passed / 0 failed**; Host preflight policy tests **9 passed / 0 failed**; `git status --short` clean.
- This exact HEAD includes the two additional Host race/lifecycle tests: cancellation of one stop waiter does not cancel the shared shutdown task; startup failure is terminal and does not retry Runtime.start().
- The pytest-asyncio fixture loop-scope deprecation warning was non-failing; no test failure was reported.
- This validates the source and targeted synthetic tests at this exact feature-branch HEAD only. It does not establish production transport behavior, concrete REST Scheduler/Factory integration, Ops readiness, or production activation.

### 추가 검증 반영 (source-level; Windows 재실행 필요)

- REST Host registration is now explicit: REST collectors are registered by a unique non-empty `_collector_id`, and `collect_rest()` accepts only the exact registered object. The previously unused `rest_collectors` constructor argument is now validated and consumed.
- Added synthetic tests for registered REST collection held in-flight across concurrent Host.stop() callers, persistence before Writer shutdown, rejection of unregistered collectors and calls after stop gate closure, and duplicate/invalid registration.
- The existing collector `collect()` method is not monkey-patched. External scheduler callers must route operations through `Host.collect_rest()`; direct calls to `collector.collect()` remain outside Host ownership. No REST Scheduler implementation/factory exists yet, so production scheduling remains gated.
- Added fake-transport integration coverage using the actual `RealtimeSubscriptionRunner`: startup connect/register, blocked receive, Host cancellation/close, no frame processing, and close-failure CRASHED finalization. The transport is synthetic and performs no network I/O.
- This test exercises the existing runner's cancellation and `close()` contract but does not establish a graceful protocol-level unsubscribe or production transport behavior.


- User Windows validation (2026-12-03 KST), exact Host HEAD `9c472a4a6630661dca1b59a29a540bd96bc09677`: compileall PASS; Host + Runtime + P5 integration tests **21 passed / 0 failed**; Host preflight policy tests **9 passed / 0 failed**; worktree clean. This validates Host REST registration/drain additions and the prior Realtime fake-transport tests at that exact HEAD only.
- Additional Host cancellation/race tests were added after that validated HEAD and are pending user Windows execution; they must not be included in the 21-test PASS claim.

### 아직 미완료 / 검증 전
- Host implementation and the earlier Host/REST/Realtime synthetic tests were Windows-validated at exact HEAD `9c472a4a6630661dca1b59a29a540bd96bc09677` (compileall PASS; 21 integration tests and 9 policy tests passed). New cancellation/race tests added afterward still require Windows validation.
- Existing RealtimeSubscriptionRunner blocked-receive cancellation/close behavior and close-failure CRASHED finalization were exercised with fake transport and passed in the same 21-test Windows validation at `9c472a4a6630661dca1b59a29a540bd96bc09677`. Protocol-level unsubscribe and real transport behavior remain unproven.
- Host currently supports generic runner bindings, not a production factory for REST schedules, realtime subscriptions or existing runner orchestration.
- The Host cannot by itself prove REST in-flight HTTP call quiescence if external tasks invoke collector.collect() outside registered runner tasks. A concrete REST scheduler/host registration contract or explicit collector operation gate is still needed before operating use.
- Preflight is policy-shape validation only. It does not measure free disk, validate target path ACL, inspect runtime health or prove storage session state. It must not be treated as Ops readiness.
- Existing start/stop/status scripts and ops_config_v0.1.json remain unchanged.
- No production paths, existing runtime data, OAuth credentials, Adapter/Consumer processes, WebSocket sessions, live requests, or order/execution paths were touched.
- No GitHub Actions, main change, PR merge or PR #179 modification occurred.

### Current step status
1. Lifecycle-owning Host: generic bindings plus REST Collector registration/operation gate implemented; initial synthetic Windows validation PASS at `9c472a4a6630661dca1b59a29a540bd96bc09677`.
2. Atomic shutdown coordination: REST in-flight drain, concurrent stop, and actual RealtimeSubscriptionRunner fake-transport tests passed at `9c472a4a6630661dca1b59a29a540bd96bc09677`; new caller-cancellation/startup-terminal-state tests are pending. REST Scheduler/factory remains unimplemented; direct collector.collect() bypass remains external.
3. Startup rollback: storage-start failure prevents runner task start; synthetic test added; Windows validation pending.
4. Ops fail-closed policy/preflight: disabled config and no-side-effect policy validator added; Windows PowerShell execution pending.
5. Failure injection and sanitized runtime health: not complete.
6. Existing Adapter/Consumer isolation regressions: not yet rerun on this branch.

**Status: PARTIAL IMPLEMENTATION — TARGETED WINDOWS VALIDATION PASS AT `9c472a4a6630661dca1b59a29a540bd96bc09677`; NEW RACE TESTS PENDING — PRODUCTION BLOCKED.**


### REST Scheduler / Host Gate deterministic start-stop correction (2026-12-03)

The Windows evidence at `c02bb19ad88b85c27791b7550c4f4d5eacd83e8c` showed 5 integration failures: four Scheduler tests timed out waiting for the initial request, and the Host/Scheduler drain-state test observed Host STOPPING before Scheduler STOPPING. The REST Scheduler now enqueues one bounded initial request per configured schedule synchronously inside `start()` and schedules subsequent periodic ticks at interval boundaries. Queue saturation remains bounded and counted. Host `stop()` now closes normal operation admission and calls each attached Scheduler's `begin_drain()` in the same transition that sets Host STOPPING, before spawning asynchronous shutdown. The later shutdown phase only drains accepted work. These are source changes only; no Windows verification has yet been run against the resulting commits. Ops activation remains unapproved.


### Follow-up correction after HEAD 8928a75 (2026-12-03)

The Windows run at `8928a75a844c80f54bf86ef4a6fac5f018b370eb` reproduced 5 failures (4 Scheduler initial-submit timeouts and 1 Host/Scheduler stop-state ordering assertion); policy tests remained 9/9 PASS and compileall passed. Source inspection showed the first correction still let the worker be scheduled independently from first-request creation, and Host exposed STOPPING while Scheduler's begin_drain remained inside asynchronous shutdown. The new source change builds each initial request before worker startup, then puts requests on the bounded queue before returning RUNNING. Host now closes ordinary intake synchronously and the shared shutdown coordinator publishes Scheduler drain state immediately as it begins, before waiting for worker drain. Windows validation is pending; no production activation is authorized.


### Third correction after Windows run at HEAD 6cde48f (2026-12-03)

The second Windows execution still reported 5 failures / 26 passes and 9/9 policy tests passing. The initial submit timeouts persisted even though the queue was populated before worker start, so the cause is not yet proven. The Host/Scheduler ordering assertion identified an explicit state-publication gap: Host became STOPPING before Scheduler's asynchronous shutdown path changed its state. Host.stop() now calls the Scheduler intake/drain transition synchronously under the Host stop lock, before creating the shutdown task. The Scheduler has a synchronous `mark_stopping()` state publication used by that transition. This is a contract correction, not a validated fix for the four initial-submit timeouts. Windows re-test is required; Ops remains disabled/unapproved.


### Fourth correction after Windows run at HEAD 7a00070 (2026-12-03)

The third Windows execution improved the integration suite from 5 failures / 26 passes to 4 failures / 27 passes; the Host/Scheduler STOPPING ordering assertion now passed. Four Scheduler tests still timed out before the first submit callback was entered. Source review showed that pre-populating the queue and separately creating a worker did not satisfy the tests' start contract on the Windows event loop. Scheduler.start() now invokes the first scheduled submission inline through the common execution path before it returns; the bounded worker remains responsible for all later periodic ticks. This is intended to provide a deterministic first execution point. This code change has not yet been tested on Windows, and the suite cannot be declared passing. Ops activation remains blocked.


### Fifth correction after the Windows stall at HEAD 4e8e270 (2026-12-03)

The latest PowerShell output showed `FFF.F...............` and then no further output for more than five minutes. The scheduler source explained the stall: `RestScheduler.start()` awaited the first `_execute()` inline, while test submitters intentionally waited on a release Event that the test could only set after `start()` returned. This is a deterministic startup deadlock. The first-request inline execution has been removed. Initial requests are now enqueued to the bounded queue and the worker executes them asynchronously; `start()` returns without waiting for collector completion. The prior four initial-submit failures are expected to be addressed by this, but only a fresh Windows run can confirm. The Host/Scheduler stop-state correction remains in place. Ops activation is still not authorized.


### Sixth correction: explicit worker readiness handshake (2026-12-03)

The Windows run against `85fdd065b9d5135a21118ccee8191e10026c46ea` produced 4 Scheduler initial-submit timeouts / 27 passes in the combined integration set; policy tests passed 9/9. The current code path enqueued the initial request immediately after `create_task(_worker())`, with no explicit hand-off indicating the worker had begun awaiting the queue. The Scheduler now waits for a readiness Event set by the Worker immediately before its first queue receive, then enqueues initial items. This wait is only a task-start handshake and does not await Collector completion, so it avoids the prior startup deadlock. This correction is source-only pending Windows validation.


### REST Scheduler start contract and first-submission observation API (2026-12-03)

Windows validation at exact HEAD `b0dddf2898c0fefb207c4e2f1626591204539a03` confirmed four TimeoutError failures: tests waited for submitter-local `entered` events after `start()`, while `worker_ready` only confirmed worker task startup immediately before queue receive. It did not establish submit-callback entry. An earlier inline-submit approach was removed because it deadlocked when a submit callback awaited a test-controlled release Event that could only be set after `start()` returned.

The corrected contract keeps `start()` non-blocking with respect to collector I/O: build initial requests, start the worker, wait only for worker task startup, enqueue initial ticks, then return. A new `wait_for_first_submission(schedule_id, timeout=...)` observation API is signalled immediately before that schedule's first submit callback is invoked. It does not imply request completion or StorageAck/persistence. The four Scheduler tests now synchronize through this explicit API and retain callback-owned Event checks; the Host/Scheduler drain integration test uses the same lifecycle signal before verifying collector entry. This aligns tests to the actual asynchronous contract rather than making production startup wait on a potentially long-running REST call.

This change is source-only until the user reruns the exact feature-branch HEAD on Windows. No live endpoint, transport, token, Adapter/Consumer process, production database, Ops switch, GitHub Actions, main branch, or PR #179 state is changed. Production activation remains BLOCKED.


### REST Scheduler submit callback signature correction (2026-12-03)

Windows validation at exact HEAD `fabe8874805c4fce18ade5d78ebe38a7e2c5888f` again showed four submit-entry timeouts while Host/Runtime/P5 (25/25) and preflight policy (9/9) passed. A decisive source-level cause was identified: `RestScheduler._execute()` called every callback as `schedule.submit(request, allow_drain=...)`, but the declared public test callbacks and `RestSubmitter` consumer pattern accept one positional `request` argument. This raised `TypeError` before the callback body, so callback-owned `entered` Events were never set. The first-submission observer was also set before callback invocation, creating a misleading positive signal.

Correction: the scheduler now invokes its public submit callback using the one-argument `schedule.submit(request)` contract. Host-generated callbacks already accept an optional drain keyword internally via closure/default argument, and the Host controls admission of drain work through its own state. The first-submission observer is signalled only after the callback task has been scheduled onto the event loop. This maintains asynchronous non-blocking startup and avoids inline-await deadlock. Exact-head Windows validation is required before declaring fixed; no production activation is approved.


### REST Scheduler / Host drain and Collector rate-limit contract correction (2026-12-03)

Windows owner validation at exact HEAD `9a7727ac49b187474f420825d3d3bbbd28920355` reported:
- REST Scheduler tests: **1 failed / 5 passed**; per-Collector minimum start spacing assertion failed.
- Host + Runtime + P5 regression: **1 failed / 24 passed**; accepted queued REST request was not persisted during Host shutdown.
- compileall PASS; preflight policy 9/9 PASS; worktree clean.

Source diagnosis:
- A Host submitter callback was invoked with its public one-argument signature after correcting the earlier unexpected-keyword TypeError. However, the callback defaulted `allow_drain=False`; the second accepted queue item therefore hit the ordinary Host admission gate after Host had entered STOPPING and was rejected.
- Scheduler's rate limit was sourced from the dequeued schedule's `min_interval_sec`, allowing two schedules for one Collector to declare conflicting values. The execution interval contract must be collector-scoped.

Source-only correction on this feature branch:
- Host-created submitters retain the public `submit(request)` signature. During the Host-owned Scheduler drain window only, calls through the registered Host callback can enter the tracked drain path; normal calls after intake closes remain rejected.
- Scheduler construction now rejects conflicting `min_interval_sec` values for schedules sharing a Collector ID and uses the single collector-scoped interval for every execution.
- Scheduler rate-limit test now uses a consistent 0.05-second collector policy and adds a regression test for conflicting Collector policy.

These changes are unvalidated until the owner runs the exact new feature HEAD on Windows. Do not infer a PASS from source review. Keep Ops/live collection disabled; no main changes, GitHub Actions, merges, production services, databases, credentials, or PR #179 changes.


## 11. Existing Consumer / Adapter ↔ Storage Host boundary review (2026-12-03 KST)

Review basis: feature branch source at the prior Scheduler/Host Windows-validated HEAD `49d4f89624704689abc2d531551de62b88c4eaf5`, followed by a narrow Host drain-capability hardening and regression-test addition on this same feature branch.

### Confirmed existing runtime boundaries

1. **Windows Adapter** remains the upstream owner of Kiwoom OCX/OpenAPI+ callbacks and its local HTTP event/cursor interface. The Consumer Stock/Futures Bridges poll this localhost interface. They do not open a Kiwoom session.
2. **ConsumerRuntime** is an in-memory Final Event → latest state/snapshot/feature/quality/bundle engine. `consumer/app.py` exposes read-only HTTP/WebSocket views. Its `/health` response reports Consumer data readiness and read-only/execution flags; it does not report StorageIngestionRuntime health.
3. **Consumer bridge lifecycle** is started and stopped by `09_Validation/tools/run_consumer_api.py` FastAPI startup/shutdown hooks. It owns OpenAPI Futures/Stock bridge tasks and optional Market Capture Poller task.
4. **MarketCaptureConsumerIngestor / SQLiteMarketCapturePoller** read an already existing market-capture DB in read-only URI mode, with an explicit `start_after_sequence` cursor. They are not the new StorageIngestionRuntime Writer path and have no durable restart checkpoint.
5. **StorageIngestionRuntime** composes one SQLiteStore connection, StoreSequenceAllocator, RealtimeSegmentStorageWriter and StorageWriter, then injects `_storage_writer` into supplied REST collector objects and `_storage_submitter` into supplied Realtime collector objects. It does not create, start or stop those collectors/bridges.
6. **StorageIngestionHost** currently owns its supplied RunnerBinding tasks and explicitly registered REST collector operations plus attached REST Schedulers. It does not automatically discover or own the Consumer bridge tasks created by the Consumer launcher.
7. Existing `start_gateway.ps1`, `stop_gateway.ps1`, `status_gateway.ps1`, `ops_config_v0.1.json` do not compose, start, stop or report StorageIngestionHost/Runtime. The separate storage host policy remains disabled, `activation_authorized=false`, `SYNTHETIC_ONLY`, and is explicitly not consumed by the existing Gateway launcher.

### Architecture decision / don't-cross boundaries

- Keep Adapter HTTP ingress, Consumer Stock Bridge, Consumer Futures Bridge, in-memory ConsumerRuntime and Consumer HTTP/WebSocket API independent from the Raw StorageWriter lifecycle.
- Do not make ConsumerRuntime or SnapshotHub write Raw records. Do not point the Consumer MarketCapturePoller at the new Writer database by reusing a read-only DB reader configuration without a separately specified replay/retention/checkpoint contract.
- The Storage Writer remains owned by StorageIngestionRuntime. REST and Realtime collector Raw capture routing uses the Runtime-injected StorageWriter interfaces and Host-tracked Collector lifecycle. Consumer API serving remains a separate read-only process boundary.
- If later product requirements require persisted Consumer-normalized events, design a separately named and versioned Consumer-event capture adapter with explicit event schema, source identity, idempotency, ordering, backpressure, restart cursor and replay semantics. That adapter is NOT implemented or authorized by this review.

### Confirmed open blockers before any operational transition

| Gate | Current evidence | Required before transition |
|---|---|---|
| Consumer/Host lifecycle ownership | Consumer launcher starts its own bridge tasks; Host has no registration of them | Decide one lifecycle owner and add synthetic start/stop/failure rollback tests without duplicating tasks |
| Writer Collector composition | Runtime injects existing collector instances but no production application composition/factory supplies those instances | Explicit application factory and exact REST/Realtime collector inventory; prove Writer injection occurs before each runner starts |
| Consumer isolation | Consumer API integration tests use in-memory ConsumerRuntime; no test proves no accidental Writer DB dependency through launcher | Regression test confirming Adapter → Consumer HTTP/WebSocket path remains independent and read-only |
| Realtime persistence | Host tests use FakeTransport for RealtimeSubscriptionRunner; Consumer Adapter Bridges are different HTTP-polling tasks | Do not equate fake transport lifecycle PASS with Adapter → Consumer bridge lifecycle or Writer persistence |
| Ops integration | Existing launcher/status/stop path only understands Adapter + Consumer; storage host policy is disabled and not consumed | Separate approved Ops design, disabled-by-default config consumption, startup preflight, health/status evidence, reverse shutdown and rollback tests |
| Storage readiness | Current preflight validates policy shape only; Host/Runtime health is in-process and not wired into Ops status | Prove path/ACL/free-space, Writer/queue/worker, session, segment open/quarantine/reconciliation and sanitized health at the operating boundary |
| Live/source evidence | No new approved Adapter/Consumer session or direct live callback proof in this review | Separate operator-approved live acceptance, no assumptions from synthetic tests |

### Narrow Host drain admission hardening

The Host previously allowed any `collect_rest(registered_collector, ...)` call made while the Host-wide Scheduler drain boolean was active to enter as drain work. That was broader than the attached Scheduler capability boundary.

The Host submitter now sets a private ContextVar only around its own callback invocation, and `collect_rest(..., allow_drain=True)` requires that capability plus Host STOPPING and active Scheduler drain. Ordinary direct Host calls continue through the normal intake gate and are rejected after STOPPING. A targeted regression test was added for direct/forged drain attempts.

This is a source-only follow-up. The prior Windows PASS at `49d4f89624704689abc2d531551de62b88c4eaf5` does **not** validate these latest changes. Exact-head Windows validation is required for the Host + Runtime + P5 integration set and the Host preflight policy test.

### Current disposition

**Consumer / Adapter isolation retained. Storage Host integration is NOT WIRED to existing Gateway Ops. No operational transition, real Collector/Runner activation, Consumer bridge handoff, or production DB use is approved.**

The next justified work is limited to: (1) validate this drain-capability hardening on Windows; (2) inventory the concrete REST/Realtime collector composition and confirm the intended single Writer injection point; (3) prepare an isolated fake-bridge ownership regression only if a real lifecycle overlap is demonstrated. Do not modify launcher, Adapter, Consumer, or production Ops paths in this phase.


### Windows verification follow-up: drain capability v1 result and v2 correction (2026-12-03)

At exact HEAD `c88c9759fd9b3de4731706cf7238c8bf6dd172c8`, user Windows run reported:
- Compileall PASS.
- REST Scheduler 7/7 PASS.
- Host + Runtime + P5: 2 failed / 24 passed.
- Host Preflight Policy 9/9 PASS.
- Failure A: the Host Scheduler callback never entered FakeRestCollector.collect(); its `entered` Event timed out. The Scheduler's `wait_for_first_submission` did fire, but that observer is not proof of callback success.
- Failure B: direct post-stop call was rejected with `Host drain admission is not active` while the test expected the normal `not accepting` gate error. This was an API error precedence/contract mismatch, not a safety bypass.

The v1 capability used a ContextVar set inside the Host submitter coroutine. The submitter is itself scheduled via Scheduler `asyncio.create_task`; a ContextVar is task-context scoped and its propagation across task creation did not establish the required capability in the execution task. That is the reason to replace this design, not add sleeps or relax the drain test.

Source-only v2 correction on the same feature branch:
- Replace the ContextVar/boolean capability with an opaque per-Host object identity token stored privately by Host.
- Host-generated submitter closure passes that exact token to `collect_rest`.
- `collect_rest` accepts drain execution only if token identity matches and Host is in the active Scheduler drain window.
- An arbitrary public `allow_drain=True` keyword is no longer accepted; a regression test confirms a caller cannot forge that capability by setting a boolean.
- The direct post-stop call still passes through ordinary Host admission and is rejected.

These latest commits are not Windows-validated. Exact-head re-run is required; the prior `c88c975` PASS claims for Scheduler and policy remain evidence for those unchanged files/tests only. Host integration remains BLOCKED until the new drain capability and Host + Runtime + P5 tests pass.


### Host drain admission follow-up — isolated branch (2026-12-03)

Branch: `fix/storage-host-drain-accepted-work-20261203`, created from exact source HEAD `30dee569198616128d4e539b0a5189e77ba83ecd`.

The public Host API `collect_rest()` now has no caller-supplied drain token/override and always uses ordinary Host intake. Only the callback returned by `rest_submitter_for()` reaches a dedicated internal method with the per-Host identity capability. That internal method allows normal RUNNING operations and accepts STOPPING operations only while the Host-owned Scheduler drain window is open. After the window closes, even that callback is rejected. Direct public calls cannot obtain drain admission by passing a boolean or arbitrary keyword.

Validation state remains source-only until the owner runs this exact branch HEAD on Windows. The previous run at `30dee569198616128d4e539b0a5189e77ba83ecd` remains 3 failed / 23 passed for Host+Runtime+P5, Compileall PASS, Scheduler 7/7, Preflight 9/9. These prior results do not validate this branch. Consumer / Adapter separation, disabled Ops policy, and all production restrictions remain unchanged. No Actions, main, merge, PR #179, live endpoints, DB or credential changes.


## Writer admission lease — G1/Gate A follow-up (2026-12-26)

A source-level follow-up introduces a dedicated Windows admission lock file adjacent to the approved DB (<database>.writer.lock). It is intentionally separate from SQLite DB/WAL/SHM files so SQLite may continue to open and manage WAL sidecars while the lease is held.

- WindowsStorageWriterAdmissionLease opens the lock file with CreateFileW(OPEN_ALWAYS, FILE_SHARE_NONE, FILE_FLAG_OPEN_REPARSE_POINT), rejects reparse points/directories and maps sharing violation to a fail-closed StorageError.
- The existing-DB Factory acquires the lease before opening SQLite, then transfers ownership to SQLiteStore. Store close closes the SQLite connection first and releases the lease only after successful connection close. If SQLite close fails, the lease remains held and the failure propagates.
- Synthetic Windows tests cover competing lease holders, Factory-to-Store lease lifetime, WAL use while the separate admission lease is held, and failed SQLite close retaining the lease.

Security boundary: this is a cooperative admission protocol for processes using the reviewed Factory. It does not by itself block a process that has Storage directory write permission and ignores the lock file. Production Gate A still requires restrictive effective ACL proof for the Storage root, service identity, an inventory of every process/script with write access, and an explicit exclusion of legacy direct SQLiteStore.open() usage for this DB. No claim of machine-wide non-cooperative writer exclusion is made.

Integration status: the production Storage Host EntryPoint has not yet been rewired to require this lease, pending exact-HEAD Windows validation and review of lock-file ACL/creation policy. The generic SQLiteStore.open() legacy path is unchanged. This branch must not be used for production activation until those gaps are closed.

Validation: source-only until the Owner runs the exact Windows branch HEAD. No production DB, WAL/SHM, Cursor/Raw, services, SCM, Adapter, Actions, or orders were accessed.
