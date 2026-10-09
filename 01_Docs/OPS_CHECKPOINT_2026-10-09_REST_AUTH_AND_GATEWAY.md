# 운영 체크포인트 — 2026-10-09

## 목적
Kiwoom OpenAPI+ 로그인/Adapter, Gateway Consumer API, Kiwoom REST OAuth 인증을 확인한 결과를 기록한다. 이 문서는 운영 상태의 증거와 아직 검증되지 않은 범위를 구분하며, 인증정보를 포함하지 않는다.

## 확인 완료

### 1. Kiwoom OpenAPI+ / Gateway Adapter
사용자가 실행한 로컬 점검 결과:
- Adapter health: `ok=True`
- Adapter state: `READY`
- OCX created: `True`
- Connected: `True`
- Server type: `PRODUCTION`
- Front future: `A016C000` / `F 202612`
- Realtime registration: `True`
- Execution enabled: `False`
- Adapter sequence: `0`
- Last realtime timestamp: 비어 있음
- Last error: 비어 있음

2026-10-09은 대한민국 한글날 공휴일이므로, sequence 0 및 실시간 수신 시각 공백은 이 점검만으로 장애라고 판정하지 않는다. 다음 거래일에 실시간 수신 여부를 별도 확인한다.

### 2. Consumer API
사용자가 확인한 `http://127.0.0.1:18766/health`:
- status: `READY_NO_DATA`
- read_only: `True`
- execution_enabled: `False`
- raw_market_stream_exposed: `False`
- feature_usage_class: `RESEARCH`

Adapter/Consumer 포트 TCP 연결은 로컬 점검에서 성공했다. `READY_NO_DATA`는 API 프로세스가 응답하지만 해당 시점에 소비 가능한 데이터가 없다는 의미이며, 시장 데이터 수집 성공을 뜻하지 않는다.

### 3. Kiwoom REST OAuth
임시 테스트에서 기존 프로젝트 모듈 `KiwoomTokenIssuer`, `EnvironmentSecretProvider`, `HttpxRestTransport`를 사용해 운영 토큰 엔드포인트 `https://api.kiwoom.com/oauth2/token`에 인증 요청을 1회 보냈다.
- 결과: `RESULT=SUCCESS`
- 토큰 발급: 성공
- 토큰 유형: `Bearer`
- 만료 시각: `2026-10-10T22:50:56+09:00`
- 토큰 값은 화면/저장소에 기록하지 않았다.
- 임시 테스트 파일은 `%TEMP%\kiwoom_rest_token_smoke_test.py`에서 삭제했다.
- 해당 PowerShell 세션의 `PYTHONPATH` 설정도 제거했다.

토큰 발급 성공은 OAuth 인증 단계만 입증한다. 시장 데이터 API 요청, payload 검증 및 저장은 아직 실행하지 않았다.

## 현재 안전 상태
- Config mode: `READ_ONLY`
- `execution_enabled=false`
- `orders_authorized=false`
- 주문 API 호출/주문 전송은 수행하지 않았다.
- 토큰 및 App Key/App Secret 값은 GitHub, 문서, 로그에 기록하지 않는다.
- 운영 토큰은 임시이며 만료 후 재사용하지 않는다.

## 미완료 검증
1. 다음 거래일에 Adapter realtime sequence/timestamp 증가 여부 확인.
2. 명시적으로 승인된 시점에만 production read-only market snapshot 실행.
3. 읽기 전용 조회 응답의 HTTP/provider return code, schema, freshness, DQ 및 저장 manifest 검증.
4. Consumer의 `READY_NO_DATA`가 실제 데이터 수신 후 정상 데이터 상태로 전환되는지 확인.

## 다음 단계
1. 기존 Gateway 세션을 유지하고 불필요한 재로그인/재시작을 피한다.
2. 다음 거래일 장중에 Adapter `/health`, `/status`, Consumer `/health`를 확인한다.
3. REST 데이터 조회는 OAuth 테스트와 분리된 단계로 실행한다. 기존 `run_combined_production_shadow.ps1`는 REST와 Shadow 관측을 함께 수행하고 기본 1800초 실행하므로 단순 토큰 테스트 목적으로 실행하지 않는다.
4. 검증 결과는 토큰/자격증명 및 불필요한 원시 데이터를 제외한 요약만 기록한다.

## 연계 프로젝트
- [AI-Futures-Trading-Master](https://github.com/cje2142/AI-Futures-Trading-Master): Gateway는 수집/정규화/DQ/시퀀싱 계층이며, 전략은 별도 Paper/Shadow 경계에서 검증한다.
- [AI-Trading-Market-Master](https://github.com/cje2142/AI-Trading-Market-Master): 국내 데이터는 Gateway의 Kiwoom REST/OpenAPI+ 경로를 사용한다. Market Master 3.2 규칙은 별도 권한 없이 변경하지 않는다.

## 근거 범위
이 기록은 2026-10-09 사용자가 PowerShell에서 실행해 공유한 상태 출력과 토큰 테스트 결과에 근거한다. 이 문서는 독립적인 외부 재검증 또는 시장 데이터 캡처 완료를 주장하지 않는다.
