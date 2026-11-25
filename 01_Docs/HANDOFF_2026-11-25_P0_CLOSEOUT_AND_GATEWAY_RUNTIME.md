# AI-Kiwoom-Gateway — 새 채팅 인계 및 운영 상태 백업 (2026-11-25 KST)

> 목적: P0 Source-Time 작업 종료 결과와 2026-11-25 Gateway DEGRADED 관찰을 보존하고 새 채팅에서 안전하게 이어간다. 이 문서는 현재 운영 상태를 자동 갱신하지 않는 시점 기록이다.

## 1. 저장소 및 기준점

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Canonical local checkout: `D:\chatgpr\AI-Kiwoom-Gateway`
- Backup branch: `docs/handoff-20261125-runtime-recovery`
- Backup base Main SHA: `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`
- Backup file: `01_Docs/HANDOFF_2026-11-25_P0_CLOSEOUT_AND_GATEWAY_RUNTIME.md`
- Main은 수정하지 않았다. 별도 문서 브랜치에만 이 인계 문서를 추가한다.

## 2. 고정 작업 규칙 — 반드시 준수

- GitHub Actions 실행 금지.
- Main 직접 수정 금지.
- PR merge, retarget, promotion 금지.
- PR #111 및 #112는 Open / Draft / Unmerged 유지.
- Adapter / Consumer 임의 종료·시작·재시작·재로그인 금지. 개별 작업 승인 전 프로세스 lifecycle 변경 금지.
- 운영 SQLite DB 및 WAL/SHM 접근·복사·조회 금지.
- REST/OAuth/token/credential 사용 및 새 Provider/TR 호출 금지. 별도 명시 승인 전 인증정보를 읽거나 사용하지 않는다.
- 주문/실거래/Execution 금지. `ExecutionEnabled=false`, `orders_authorized=false` 유지.
- Gateway 설정·운영 환경 변경 금지. Market Capture 기본 OFF 유지.
- Canonical local checkout은 사용자 소유/dirty 가능성이 있으므로 reset/clean/stash/checkout/수정 금지.
- 기존 worktree, 프로세스, 로그, DB, WAL/SHM, RunRoot, 캡처 산출물 보존.
- 로컬 작업은 사용자가 실행할 PowerShell 명령으로 제시한다. assistant가 로컬 명령을 실행했다고 표현하지 않는다.
- 검증은 exact SHA, 실행 명령, exit code, 결과 경로, 제한을 함께 기록한다. 증거가 없으면 PASS가 아니라 NOT PROVEN/BLOCKED/PARTIAL로 유지한다.
- 영어 전문용어는 필요한 경우 한글을 함께 표기한다.

## 3. 2026-11-25 P0 Source-Time 작업 — 종료 결과

### OPT10080 단건 Probe
- 별도 격리 x86 OCX Probe 사용, Samsung Electronics `005930`, `opt10080`, 1분봉, 조정주가 플래그 1.
- `dotnet restore`, `dotnet build -c Release`: 성공, 경고/오류 0.
- `--self-test`: `SELF_TEST_PASS_NO_OCX`.
- 실제 요청 제출 true, request_ret 0, 최초 페이지 900행, continuation `"2"`; 후속 페이지는 요청하지 않음.
- 900/900 `TradeTime`이 14자리 `YYYYMMDDHHMMSS` 형식.
- 첫 시각 `20261125133600`, 마지막 시각 `20261123195900`.
- 파일 SHA256: `30eb8d662e25648f53fdd64cdacf978d8529adc9c0c37a5539f2ab6699fcf74f`.

### OPT10081 일봉
- `005930`, `000660` 모두 최신 일봉 날짜 `20261125`.
- 각각 5개 날짜 반환.
- Read-only, REST/DB/account/order/execution 사용 없음.

### A+B 60초 실시간 관찰
- 산출물 폴더: `D:\chatgpr\P0-Source-Time-Validation\20261125-session-01\`
- `collector_summary.json`, `events_source_time.jsonl`, `poll_log.jsonl`.
- 60초, 2,045 events, polls 59, gaps 0, overflow polls 0, HTTP errors 0, incomplete false.
- UTC: `2026-11-25T00:52:35.158436+00:00` ~ `2026-11-25T00:53:35.828787+00:00`.
- sequence 153171–155215.
- 초기 ring buffer full(4096), dropped-through 149074: 전체 세션 완전성 증거가 아님.
- 0B trade 1,642; 0D orderbook 403; Samsung 1,513; Hynix 532.
- FID20/FID21은 HHMMSS만 제공. Adapter ReceivedAt은 PC 수신시각(UTC)이다. 둘의 초 단위 비교는 Provider latency/clock accuracy를 증명하지 않는다.
- Raw SHA256: `197afe5c605576c83f5c784a523ee927b5b3f4d35946c1ed92c1451288528dd0`, 519,129 bytes, 2,045 parsed, 0 parse errors.

### Offline temporal join
- Samsung A+B FID20 events 1,314/1,314이 기존 OPT10080 분봉 키와 매핑됨.
- 09:52 bucket: 469 events, 09:52:35–09:52:59.
- 09:53 bucket: 845 events, 09:53:00–09:53:34.
- Unmatched minute keys 없음.
- A+B 캡처에 가격/수량 필드가 없어 OHLC/volume 대조는 불가능.
- 결론은 두 개의 부분 분봉 구간에 대한 시간 bucket 일관성일 뿐, Provider 날짜/시계 정확성, 지연시간, 전체 완전성 증명이 아님.

### P0 최종 판정
- **PARTIAL / EVIDENCE PRESERVED** — PASS로 승격하지 않음.
- P0 sub-track 종료. Issue #113 자체는 원래 Consumer stock quality diagnostics 목적이 남아 있으므로 Open 유지.
- Issue #113 기록:
  - A+B source analysis comment: `7153418648`
  - Offline join comment: `7153463561`
  - Final evidence table comment: `7153516081`
  - Closeout acknowledgement: `7154402766`
- 어떠한 Main 변경/PR merge/Actions도 하지 않음.

## 4. 2026-11-25 Gateway 운영 상태 — 사용자 실행 결과

사용자는 다음을 실행했다.
```powershell
$Repo = 'D:\chatgpr\AI-Kiwoom-Gateway'
$Script = "$Repo\10_Ops\scripts\status_gateway.ps1"
Get-ExecutionPolicy -List
powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Script -Json
```

ExecutionPolicy 목록은 MachinePolicy/UserPolicy/Process/CurrentUser/LocalMachine 모두 Undefined. 첫 직접 실행은 PSSecurityException이었고, 별도 powershell.exe의 Process-scoped Bypass로 1회 실행 성공.

결과 요약:
- `overall=DEGRADED`
- reason_codes: `ADAPTER_PROCESS_STALE_PID`, `CONSUMER_PROCESS_STALE_PID`
- Adapter PID record: 9228; `STALE_PID`; health `PROCESS_NOT_RUNNING`; Connected false; RealtimeRegistered false.
- Consumer PID record: 17320; `STALE_PID`; health `PROCESS_NOT_RUNNING`.
- Safety: read_only true, execution_enabled false, runtime_execution_safe true, orders_authorized false, localhost_only true.
- REST mode `ON_DEMAND_READ_ONLY`; credential_env_present false.
- Retention days 7; apply_enabled false.

### 의미 및 한계
- Main `10_Ops/scripts/Ops.Common.ps1`의 `Get-ManagedProcessState`는 PID record를 읽고 `Get-Process -Id`를 호출한다. PID에 해당하는 프로세스가 없으면 `STALE_PID`; 프로세스는 있으나 marker 검증이 안 되면 `PID_MISMATCH`.
- 현재 증거는 기록된 PID 9228/17320이 실행 중이지 않다는 것만 지지한다. 실제 서비스가 완전히 종료됐는지, 다른 PID로 실행 중인지, 임시 Gateway 테스트가 원인인지, PID 파일만 오래된 것인지는 미확인.
- 사용자는 이전 테스트에서 임시 Gateway를 사용했다고 알렸다. 임시 Gateway가 현재 실행 중인지/정식 Gateway와 충돌하는지 아직 확인되지 않았다.
- 임시 Gateway가 stale PID의 원인이라고 단정하지 않는다.
- 이번 상태는 운영상 DEGRADED이며 Adapter 연결/실시간 등록/Consumer READY를 확인할 수 없다.

### 매우 중요한 Ops 스크립트 주의사항
- `status_gateway.ps1`은 순수 read-only가 아니다.
- `Initialize-OpsRuntime`은 Runtime 디렉터리를 만들 수 있고 `Write-OpsLog`는 일일 Ops 로그에 상태를 추가 기록한다.
- 이번 1회 실행은 사용자가 수행했다. 같은 확인을 위해 반복 실행하지 말 것.
- 이후 1차 확인은 Ops script를 재실행하지 않고 Windows 프로세스/포트/PID record의 읽기 전용 조사로 한다.

## 5. 직전 논의 — 임시 Gateway 정리 및 정식 Gateway 재실행 여부

사용자가 질문: 이전 테스트에서 임시 Gateway를 사용했는데 종료하고 Gateway를 재실행할지?

권장 결론:
- 임시 Gateway 테스트가 종료된 것이 확인되면 임시 프로세스만 종료하고 정식 Gateway를 재실행하는 방향은 합리적일 수 있다.
- 그러나 현재는 프로세스 인벤토리 결과가 아직 없으므로 즉시 일괄 종료/재시작하지 않는다.
- 먼저 실제 Adapter/Consumer 프로세스, 실행 경로/명령행, 포트 18765/18766 listener PID, Ops PID record를 구분한다.
- 임시와 정식 프로세스 식별 전에는 어떤 프로세스도 종료하지 않는다.
- 실제 프로세스가 다른 PID로 살아있으면 그 프로세스가 임시인지 정식인지 경로와 marker로 확인한다.
- 포트 점유와 서비스 PID가 모순되면 그 상태를 보존하고 원인 조사부터 한다.
- 정식 Gateway 재실행은 사용자가 명시적으로 승인한 뒤 단계별로 진행한다. 수동 OpenAPI+ 로그인 필요할 수 있다.

### 다음 로컬 진단 — 읽기 전용 PowerShell
사용자가 실행할 명령(프로세스/포트/PID record 조회만 수행, 프로세스 종료나 설정 변경 없음):

```powershell
$ErrorActionPreference = 'Continue'
$Repo = 'D:\chatgpr\AI-Kiwoom-Gateway'

Write-Host "`n=== ADAPTER / CONSUMER PROCESS SEARCH ===" -ForegroundColor Cyan

Get-CimInstance Win32_Process |
    Where-Object {
        $_.Name -match 'AI.Kiwoom|python' -and
        (
            $_.CommandLine -match 'AI.Kiwoom' -or
            $_.CommandLine -match 'run_consumer_api'
        )
    } |
    Select-Object ProcessId, ParentProcessId, Name,
                  ExecutablePath, CommandLine |
    Format-List

Write-Host "`n=== GATEWAY PORTS ===" -ForegroundColor Cyan

Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalPort -in 18765,18766 } |
    Select-Object LocalAddress, LocalPort, OwningProcess |
    Format-Table -AutoSize

Write-Host "`n=== OPS PID RECORDS ===" -ForegroundColor Cyan

$PidDir = Join-Path $Repo 'runtime_data\ops\pids'

foreach ($Name in 'adapter.json','consumer.json') {
    $Path = Join-Path $PidDir $Name
    if (Test-Path -LiteralPath $Path) {
        Write-Host "`n--- $Name ---"
        Get-Content -LiteralPath $Path -Raw
    } else {
        Write-Host "$Name : NOT FOUND"
    }
}
```

사용자가 결과를 새 채팅에 제공하면 임시/정식 프로세스를 식별한 후, 승인된 최소 정상화 단계만 제안한다.

## 6. GitHub 상태 및 주요 이슈

### Main
- 2026-11-25 확인된 Main HEAD: `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`.
- Commit message: `fix(consumer): enforce exact Provider Source-Time before delivery`.
- Source-Time: Provider Source-Time이 정확하고 300초 이내인 경우에만 전달. `received_at`을 Source-Time 대체로 쓰지 않는다. `ka90005` Source-Time을 요청 날짜 + row `cntr_tm`으로 유도하지 않는다.

### PR #111
- Title: `feat(n2e): bind read-only Consumer to Writer SQLite identity`.
- Open / Draft / Unmerged.
- HEAD: `ba22b8138a1fc92cb71f06069b5cc4726498955b`.
- Windows Python 3.13.15 focused offline tests 60 passed, py_compile/diff check PASS.
- Offline temporary DB identity tests일 뿐 운영 DB identity는 NOT PROVEN.
- Production capture 실행 안 됨. REST/OAuth/credential/운영 DB/Market Capture 활성화 안 됨.
- PR은 승인/운영 적용으로 간주하지 말 것.

### PR #112
- Title: `config: opt in Samsung and SK hynix stock realtime`.
- Open / Draft / Unmerged.
- 단일 설정 파일 제안: stock_symbols [] -> [005930,000660].
- 적용하려면 Adapter 재시작이 필요하나 실행/적용되지 않았고 별도 승인도 없음.
- Runtime registration/return code/live event 생성은 미검증.
- 이 PR의 설정을 로컬 또는 Main에 반영하지 말 것.

### Issue #113
- Open. 제목: Read-only Consumer stock quality diagnostics — expose source report and 0D depth/latency.
- 원래 목적: 005930/000660의 0B/0D quality PARTIAL/DEGRADED 원인을 좁히되 frozen quality contract와 production process를 변경하지 않는 진단.
- Main source 확인: `PENDING_DIRECT_RUNTIME` verification cap으로 0B PARTIAL은 의도된 상한. 0D는 10개 호가 레벨 누락 여부와 level-1 bid/ask 필요성, missing_fields 등으로 PARTIAL 가능.
- transient `quality_report` 상세가 runtime GET quality response에 보존되지 않는 경로 확인.
- 사용자 제공 시점 API payload는 quality_report/normalization metadata를 포함하지 않았음.
- P0 Source-Time 하위 작업이 종료되었어도 Issue #113 자체는 Open으로 유지.

### Issue #87 — 통합 Gateway handoff / N0–N6
- Open. 최신 업데이트 2026-11-24.
- N0 PASS.
- N1 후보 구현 존재; exact-head operational acceptance 재확인 필요.
- N2-C/D 과거 정적/격리 검증 PASS 기록 있음.
- N2-E live Writer–Consumer physical DB identity NOT PROVEN/BLOCKED.
- N3 Gate A–E 미완료. Gate A는 제한을 포함해 PASS 기록, Gate B NOT PROVEN. Gate B 증거 확인은 2026-11-17부터 optional/non-blocking 1회 bounded check.
- N4 not run/not accepted; N5 not proven; N6 partial.
- 전체 통합 Gateway 상태 PARTIAL — 완료 아님.

### Issue #82 — Source-Time endpoint policy
- Open.
- 300초 Source-Time freshness 기준 고정.
- `ka20001`, `ka10051`은 검증된 source timestamp 부재.
- `ka90005`의 `cntr_tm`은 time-of-day only; 수신시각을 source time으로 대체하거나 요청 날짜와 임의 결합 금지.

### Issue #22 / #23
- Issue #22: historical Consumer GET probe에서 health/capabilities 200, diagnostics 및 market snapshot 404. 원인 확정 아님. 임의 재시작/디버거/재시도 금지.
- Issue #23: `opt50011` / `opt50029` continuation 후속 페이지 처리 미완료. offline 후보와 live OCX continuation acceptance를 혼동하지 말 것.

## 7. Ops 설정 — Main에 존재하는 baseline
Main의 `10_Ops/config/ops_config_v0.1.json`에서 확인한 값:
- mode READ_ONLY, auto_start false, openapi_login MANUAL_INTERACTIVE.
- safety execution_enabled false, orders_authorized false.
- Adapter enabled, localhost 127.0.0.1:18765, request_login_on_start true.
- config stock_symbols [].
- Consumer enabled, localhost 127.0.0.1:18766.
- Consumer market_capture enabled false, database_relative_path empty.
- REST ON_DEMAND_READ_ONLY; env var names KIWOOM_APP_KEY / KIWOOM_APP_SECRET.
- retention 7 days, apply false.
- monitor auto_recovery false; shadow automatic_recovery false.
주의: 위는 Main config 파일의 baseline이다. 사용자 로컬 실제 config나 현재 runtime의 실효 상태를 확인한 것으로 표현하지 말 것.

## 8. 새 채팅에서 바로 할 일

1. 이 문서와 Issue #113, #87을 읽고 인계 내용을 기준으로 한다.
2. GitHub current Main/PR #111/#112/Issue 상태는 필요 시 read-only 재확인하되 Main 수정/PR 상태 변경 금지.
3. 먼저 사용자가 제공한 PowerShell 프로세스/포트/PID record 인벤토리를 분석한다.
4. 임시 Gateway 프로세스와 정식 Gateway 프로세스를 정확히 구분한다.
5. 별도 명시 승인 전에는 프로세스를 종료하거나 정식 Gateway를 재실행하지 않는다.
6. 사용자가 재실행을 승인하면, 종료 대상 PID/실행경로/포트/영향을 먼저 명확히 제시하고 승인 범위 안에서 최소 작업만 안내한다.
7. 재실행 이후에도 Adapter/Consumer Health, Production login, realtime registration은 각각 별도 증거로 확인한다. `status_gateway.ps1`은 로그를 쓰므로 반복 실행하지 않고, 허용된 대체 확인 방식을 우선한다.

## 9. 핵심 인계 결론

- P0 Source-Time: PARTIAL / EVIDENCE PRESERVED, sub-track 종료.
- Gateway runtime: 2026-11-25 사용자 실행 status에서 DEGRADED, 두 PID 기록 모두 STALE_PID.
- 임시 Gateway가 원인인지는 아직 확인되지 않음.
- 현재 다음 단계는 임시/정식 프로세스 식별을 위한 읽기 전용 인벤토리.
- 안전 경계 유지: no Main edits, no Actions, no merges, no credentials/provider calls, no operational DB, no orders, no unauthorized process lifecycle changes.
