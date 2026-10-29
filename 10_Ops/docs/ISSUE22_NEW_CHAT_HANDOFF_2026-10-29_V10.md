# AI-Kiwoom-Gateway — 새 채팅 인계/백업 V10

Date: 2026-10-29 KST  
Repository: `cje2142/AI-Kiwoom-Gateway`  
Tracking branch: `docs/issue22-stepwise-plan-20261026`  
Canonical local path: `D:\\chatgpr\\AI-Kiwoom-Gateway`  
Primary issue: [Issue #22 — Investigate Consumer market snapshot 404 for KOSPI/KOSDAQ](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)  
Issue status: **OPEN**  
Overall state: **STATIC WIRING FINDINGS RECORDED; LIVE MARKET INGEST, ROOT CAUSE AND RECOVERY NOT PROVEN**  
Latest completed major work unit: **BWU-06O — market-ingress source decision brief prepared**  
Latest decision state: **Option C RECOMMENDED; NOT YET APPROVED BY USER**

## 1. Purpose and authority model

Use this V10 as the current handoff; V9 remains retained history and must not be overwritten.

This is a personal project jointly run by the user and the assistant. The assistant is the accountable project lead/manager/executor and directly owns ordinary investigation, design, permitted implementation, relevant tests, documentation, work-unit records and read-back verification. Important direction/risk/operational decisions are made jointly. For a consequential decision, present a concise recommendation with evidence, effect/risk and alternatives. A recommendation is not approval.

Continue one major work unit at a time. After each stage, record the actual result in the tracking branch and Issue #22, then fetch back and verify the persisted result. Do not re-ask questions that are answered in the repository. Do not repeat completed diagnostics without a new evidence question. Keep local work grouped into one PowerShell batch per explicitly approved major stage.

Project responsibility does not permit inventing evidence about the live process, loaded modules, effective configuration, DB ownership, or operating environment.

## 2. Objective and current technical understanding

Objective: explain and safely recover the Consumer API's KOSPI/KOSDAQ market snapshot 404, establish current runtime/source/config identity and accepted market-data ingress, then adjudicate E1–E12 only when evidence supports each gate.

The tracked source at `docs/issue22-stepwise-plan-20261026` shows:
- `09_Validation/tools/run_consumer_api.py` constructs the OpenAPI stock and futures bridges by default.
- Those default bridges handle stock/futures event families; they do not generate the three market aggregate event types needed by `ConsumerRuntime`.
- The market aggregate path is separate and optional: `consumer/market_rest_bridge.py` maps persisted capture endpoints `ka90005`, `ka20001`, `ka10051` to `PROGRAM_FLOW`, `MARKET_INDEX_BREADTH`, and `MARKET_INVESTOR_FLOW`.
- The SQLite market-capture poller is only constructed/started when `--market-capture-db` is supplied with explicit positive `--market-capture-max-age-sec` and non-negative `--market-capture-start-after-sequence`.
- `ConsumerRuntime` constructs market snapshots from accepted market aggregate events. The snapshot endpoint returns 404 if the in-memory market snapshot is absent.

This makes a missing/unconfigured/unstarted market-capture ingestion path a strong source-design hypothesis, but it does **not** prove that the user's current runtime uses these exact tracked files or that its launch command omitted the poller options.

## 3. Latest completed work units

### BWU-06K — next-step adequacy review
Record: [BWU-06K Next-Step Adequacy Review](ISSUE22_BWU06K_NEXT_STEP_ADEQUACY_REVIEW_2026-10-29_V1.md)  
Conclusion: repeating the PID-only BWU-06J query is low-value and cannot prove loaded modules/effective config; keep deferred under the current prohibition.

### BWU-06L — user-provided Gateway/OpenAPI login screenshot reviewed
Record: [BWU-06L Screenshot Evidence Review](ISSUE22_BWU06L_GATEWAY_LOGIN_SCREENSHOT_EVIDENCE_REVIEW_2026-10-29_V1.md)  
The later diagnostic showed `OPENAPI_CONNECTED`, Gateway `READY`, `RealtimeRegistered=True`, return code 0, raw callback count 5, and execution disabled. Consumer health showed `READY`, `read_only=true`, `execution_enabled=false`, `raw_market_stream_exposed=false`, and `feature_usage_class=RESEARCH`. The screen does not prove KOSPI/KOSDAQ aggregate events were accepted by Consumer or that snapshots are fresh. Its actual capture time is not independently established; the displayed `LastRealtimeAt=2026-10-28T23:56:26.7658378+00:00` is not proof of compliance with the 300-second ceiling.

### BWU-06M — screenshot-to-source evidence-chain reconciliation
Record: [BWU-06M Market-Ingress Evidence-Chain Reconciliation](ISSUE22_BWU06M_MARKET_INGRESS_EVIDENCE_CHAIN_RECONCILIATION_2026-10-29_V1.md)  
Conclusion: connectivity evidence and market-ingress evidence are different. Live event acceptance, snapshot freshness/completeness and live source identity remain unproven.

### BWU-06N — static OpenAPI-to-market event bridge trace
Record: [BWU-06N Static Bridge Trace](ISSUE22_BWU06N_STATIC_OPENAPI_TO_MARKET_EVENT_BRIDGE_TRACE_2026-10-29_V1.md)  
Source blob pins reviewed:
- Consumer runner: `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd`
- Stock bridge: `4aff7bc88451084282e07fbe167600f9d144aba7`
- Futures bridge: `ca17b18b0fe61c77decb219335b4bfb32ba57316`
- ConsumerRuntime: `fcd6b4dd2fbf9c11fd30b98f6bc1efdb8ef6cd2a`
- Market REST bridge: `4114662d8a9710a722aff8b6dbc66c7225c17495`
- Consumer API app: `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1`

Conclusion: the optional persisted-capture path is the tracked-source path for the three market aggregate event types. This is static source evidence only, not live-runtime attribution.

### BWU-06O — market-ingress source decision brief
Record: [BWU-06O Market-Ingress Source Decision Brief](ISSUE22_BWU06O_MARKET_INGRESS_SOURCE_DECISION_BRIEF_2026-10-29_V1.md), blob SHA `d3eb4a762a06a503334b5f6bf918ef6dbaa0d8c9`.  
Issue record: [comment #6484229777](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6484229777).  
The brief gives three options:
- **A — use existing persisted Raw capture source:** only if exact environment/source path, provenance, approved read-only metadata scope, explicit cursor, positive max age, timestamp/freshness semantics, operating/session calendar, request/OAuth/error budgets, monitoring owner and review record are evidenced. Currently BLOCKED; no approved real DB path/cursor/max-age is recorded.
- **B — design a direct Adapter-to-Consumer market-event bridge:** this is new source/contract engineering, with separate design, frozen-contract review, offline tests, pinned release, and explicit approval; currently NOT DESIGNED / NOT AUTHORIZED.
- **C — preserve current restriction and avoid operational changes:** continue only useful GitHub-only work, with no local/runtime/HTTP/DB/process operations.
- **Project-manager recommendation: C for now. This recommendation remains NOT YET APPROVED by the user.** Do not silently treat it as approved.

## 4. Earlier evidence that must not be repeated or overstated

- BWU-05G-R's bounded local packet already ran and was read back: 9 fixed-path inventory rows, `PARTIAL_WITH_RECORDED_ERRORS`; stdout/stderr hashes failed with `WriteErrorException`, the fixed market bridge path was `NOT_FOUND_OR_NOT_VISIBLE`, and no hash-shaped identity markers were captured. Do not rerun that packet.
- BWU-06B bounded inventory/search covered 67 candidates and did not find PID 4116/start token in that searched scope. This is not a global absence proof.
- BWU-06C checked five manifests; each still failed PowerShell JSON parsing. Exact cause and relation to the active Consumer path remain unresolved. This diagnostic is closed; do not continue manifest parsing without new causal evidence.
- Historical record: PID 4116, start timestamp `2026-10-28T08:37:30.5997923+00:00`. Do not assume that PID still exists.
- Historical launcher SHA and repository HEAD identify on-disk files/repository state only; they do not prove loaded module bytes or effective runtime configuration.
- The previous five-GET HTTP authorization is consumed. Do not retry it.
- Historical `events_rejected=198` remains unexplained absent original per-event evidence.
- The last recorded preflight observed no listener on `127.0.0.1:18766`; this is historical and is not a current-state query.

## 5. Current authoritative gate states

- I-11: **B — DEFER SOURCE ACCESS**.
- E1 source/runtime identity: **BLOCKED / UNKNOWN**.
- Market aggregate delivery/acceptance: **NOT PROVEN**.
- KOSPI/KOSDAQ snapshot presence, completeness and freshness within 300 seconds: **NOT PROVEN**.
- Consumer snapshot 404 root cause: **NOT PROVEN**.
- End-to-end recovery: **NOT PROVEN**.
- BWU-07 E1–E12 integrated adjudication: **BLOCKED**.
- BWU-08 final acceptance/handoff and Issue disposition: **NOT READY**.
- Issue #22: **OPEN**.

Do not mark recovery PASS from screenshots, static source review, repository hashes, capabilities metadata, callback count, offline tests, or historical observations.

## 6. Next task and exact resumption sequence

1. Read this V10 handoff, the latest work ledger, BWU-06O decision brief, and the newest Issue #22 comments.
2. Confirm whether the user has made a decision on BWU-06O options. The present durable record recommends Option C but records no user approval. If no decision has been made, present the narrow decision again with A/B/C effects and risks; do not treat general “continue the project” as approval.
3. Under Option C, continue only bounded GitHub-only work with real value; do not repeat BWU-05G-R, BWU-06B/C, or other closed diagnostics. If the remaining work cannot progress without prohibited live evidence, state the exact gap and avoid speculative changes.
4. If Option A is chosen later, first require the exact existing source/environment, path provenance, read-only permission, cursor, max-age, timestamp semantics and operational budget/stop rules. Never guess a path or cursor. DB content access still requires separately approved scope.
5. If Option B is chosen later, prepare a new engineering proposal first; do not create a PR, alter source, build, configure, or restart a process without the corresponding exact approvals.
6. For every completed major stage, save a dated checkpoint to the tracking branch and Issue #22, fetch back, verify the file/commit/comment, then report done/blocked/next stages.

## 7. Local-work policy

Canonical path: `D:\\chatgpr\\AI-Kiwoom-Gateway`.

No local command is currently authorized or required. Do not modify the canonical checkout or existing worktrees/logs/runtime artifacts. If a future major stage is specifically approved and genuinely requires local work, group all commands for that stage into one PowerShell batch, pin exact inputs, write only to an approved isolated output location, redact secrets, record output/hash, and stop on missing/mismatched evidence. Do not start/restart/kill services to create an observation opportunity.

## 8. Non-negotiable constraints

- No GitHub Actions.
- No `main` changes; no PR merge/retarget/state changes; no branch cleanup; no Issue closure.
- No additional HTTP/provider/OAuth requests; the bounded five-GET authorization is consumed.
- No DB content access/copy/dump; no process memory/handle/debugger inspection; no process/service lifecycle action.
- No local file writes, repairs, deletions, runtime/config changes, source instrumentation, or capture activation under the current scope.
- Preserve official P1–P10, `READ_ONLY`, `execution_enabled=false`, `orders_authorized=false`, capture disabled, and the maximum freshness ceiling of 300 seconds.
- 600-second cadence is incompatible with 300-second freshness. 240-second cadence remains unapproved.
- Preserve all existing worktrees, logs, runtime artifacts, and canonical checkout.

## 9. New-chat first message

`@GitHub AI-Kiwoom-Gateway 프로젝트를 V10 인계서와 최신 작업 원장 기준으로 이어서 진행해줘. 먼저 Issue #22의 새 증거와 BWU-06O 옵션에 대한 내 결정이 기록됐는지 확인해줘. 현재 추천은 C(기존 안전 제한 유지)이며 아직 승인으로 기록되지 않았으니 임의로 승인 처리하지 마. 일반 조사·설계·문서화·허용된 검증은 프로젝트 책임자인 네가 직접 수행하고, 중요한 선택만 근거·추천값·영향·대안을 제시해 나와 공동 결정해. 완료된 BWU-05G-R, BWU-06B/C 진단은 반복하지 말고, 각 큰 작업은 한 단계씩 완료·기록·재조회 검증한 뒤 남은 큰 작업단계를 알려줘. 로컬 작업은 지정 경로 D:\\chatgpr\\AI-Kiwoom-Gateway를 기준으로 승인된 각 단계의 PowerShell 명령을 한 번에 묶어 제시해줘. GitHub Actions, main/PR 변경, 추가 HTTP/provider/OAuth, DB 내용 접근, 프로세스·서비스 조작, 로컬 변경, 캡처 활성화는 금지하고 P1–P10 및 300초 신선도 상한을 유지해줘.`
