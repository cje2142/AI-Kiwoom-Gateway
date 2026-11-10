# Gateway Normalization — 3-Stage Execution Plan

Date: 2026-11-05 (KST)
Status: EXECUTION BASELINE / DOCUMENTATION ONLY
Repository: cje2142/AI-Kiwoom-Gateway
Base: main (read-only; no direct update)
Related: Issue #22, Issue #23, Gateway PR #24, Futures Master PR #25, Gateway PR #71, #74

## 1. Purpose

Organize the remaining minimum work required to establish a healthy, evidence-backed shared Gateway runtime. This plan consolidates the previously identified five work areas into three stages. It does not remove acceptance criteria or authorize live operations.

The project remains a shared connectivity/transport/normalization infrastructure layer. Futures strategy, daily Collector scheduling/artifacts and Futures-specific readiness remain owned by AI-Futures-Trading-Master. Korean-equity analysis, domain persistence, freshness/readiness decisions and dashboard semantics remain owned by AI-Trading-Market-Master. Gateway owns shared session observation, the single Adapter lifecycle, localhost APIs, common event transport/buffering, infrastructure diagnostics and controlled recovery.

## 2. Non-negotiable constraints

- No GitHub Actions.
- No direct main update, PR merge, PR retarget, deployment, or branch cleanup.
- Preserve v0.1 architecture and data-contract freeze; do not change frozen schemas, mappings, strategy logic, or domain thresholds through this plan.
- Keep `read_only=true`, `execution_enabled=false`, and `orders_authorized=false`.
- OpenAPI+ login remains manual. No unattended login, hidden retry, duplicate OCX/Adapter, blind restart or relogin.
- Gateway remains localhost-only. No remote listener or external data/provider expansion.
- Do not enable recurring market capture, change DB/cursor/config, or change scheduler ownership under this plan.
- Reuse healthy shared Adapter session. Recover the lowest failed layer first. Use shared state/guard and controlled lifecycle wrapper. Protected checkpoint windows remain in force.
- No live Consumer probe or live TR merely because this plan exists. Each live operation still requires its own exact scope, immediate preflight and explicit operator authorization where required.
- No retry after an ambiguous timeout where the server-side TR may still be pending.
- Night futures OpenAPI+ callback for A016C000 remains UNSUPPORTED / NOT GUARANTEED per Kiwoom's official reply. Do not add FID/subscription/relogin/restart work for that session.
- Credentials, tokens, account identifiers, raw private market payloads and local databases stay out of GitHub.

## 3. Stage execution register

This is the authoritative progress register for the three-stage plan. Update the stage table and dated log only when new evidence is available. Do not infer PASS from design, source inspection, connectivity, offline tests or an operator intention.

### Current stage status (reconciled 2026-11-10 KST)

| Stage | Status | Evidence-backed completion | Blocking acceptance gates | Next action |
|---|---|---|---|---|
| Stage 1 — Shared Adapter / Consumer path | PARTIAL / BLOCKED | 2026-11-10 BWU-17 capture is retained as the existing evidence: six allowlisted KOSPI/KOSDAQ records persisted with numeric return_code=0, sequences 1–6, and read-only / execution-disabled / auto-promotion-off flags; exact isolated prep checkout, pinned harness, OfflineSelfTest, and Python 3.13 import preflight are PASS | No provider Source-Time in the 2026-11-10 manifest; harness final child-exit/ManifestValidation transcript remains PARTIAL; exact-run BWU-18 and same-run Adapter callback / Consumer identity-delivery proof remain outstanding. Do not repeat the 2026-11-10 capture. Any separate 2026-11-11 approval is not evidence of a need to recapture and must not be invoked merely to duplicate persistence proof; BWU-19 remains separately authorized and BLOCKED | Reuse the 2026-11-10 artifacts; close the harness-transcript evidence gap from existing logs/artifacts only if available. Do not run another capture absent a newly stated current-input acceptance need and separate valid approval. Continue Source-Time contract investigation independently; BWU-19 remains blocked |
| Stage 2 — Source-Time / Freshness / Futures history | PARTIAL / BLOCKED | Issue #82 Steps 13–18 and synthetic contract test at exact HEAD ad41ecefddc7936ceaa8261a5650dfd54987ce81 (46 passed) are recorded; Kiwoom's reply confirms domestic-stock data timezone KST only; first-party schema/SDK survey is complete; 300-second ceiling and fail-closed implementation remain unchanged; PR #24 offline build/Self-Test and paired Futures focused tests are reused | No endpoint currently qualifies for approved Source-Time extraction; ka90005 date/meaning binding unresolved, ka20001 tm_n lacks an absolute provider timestamp contract, ka10051 response timestamp remains unverified/absent from reviewed schema; ALL_MARKETS_FRESH_INPUT_GATE NOT_PROVEN; deployed OCX continuation/callback isolation and Futures Collector live acceptance not run | Do not write an extractor or change freshness. Reopen this track only on new authoritative field-level evidence; keep deployed-OCX acceptance separately gated |
| Stage 3 — Cross-project operational acceptance | BLOCKED / NOT STARTED | Ownership boundaries, single-Adapter rule, localhost transport and recovery policy documented | Stage 1 exit gates; mandatory Stage 2 gates or explicitly excluded provider-unavailable inputs; both downstream Consumer acceptances; continuity and controlled-recovery evidence | Do not start until Stage 1 and Stage 2 prerequisites are accepted |

### Status vocabulary

- PASS: every acceptance item for the stated scope has direct, dated evidence at an exact source/runtime identity.
- PARTIAL: some evidence exists, but one or more required acceptance items remain unproven.
- NOT_PROVEN: evidence is absent or cannot support the claim.
- BLOCKED: execution is held by a prerequisite, authorization boundary, unsupported provider capability or safety stop condition.
- NOT_STARTED: no acceptance work has been performed for that stage.
- OUT_OF_SCOPE: authoritative evidence places the behavior outside the supported product/session scope. This is not a Gateway defect and must not be fixed by workarounds.

## 4. Stage 1 — Shared Adapter and Consumer path normalization

**Goal:** Prove a consistent live runtime identity and a complete Gateway-owned delivery path to the shared Consumer API, without changing the shared runtime lifecycle.

### Work packages and acceptance evidence

| ID | Work package | Required evidence | Current disposition |
|---|---|---|---|
| S1-A | Correlate Adapter UI, Adapter /status, process identity, executable SHA, HTTP.sys request queue and localhost port | Same-run timestamped UI/API/process/PID/path/hash, queue attachment and port evidence | PARTIAL — screenshots show UI READY/Connected/Realtime while Gateway diagnostics report LOGIN_REQUESTED/NOT_CONNECTED and callback count 0; process evidence confirms Adapter PID 12296, executable SHA and HTTP.sys queue attachment, but does not correlate the same live session across UI/API/process |
| S1-B | Distinguish connection, registration, raw callback, parsed event and Consumer ingestion | Supported product/session callback count, LastRawRealtimeAt, LastRealtimeAt, event identity/sequence and Consumer receipt | NOT_PROVEN — UI Realtime=True is not callback evidence; separate diagnostic screenshot reports RawRealtimeCallbackCount=0 and LastRealtimeAt UNKNOWN. No same-run callback/event receipt proof |
| S1-C | Establish exact running Consumer code/config identity | Running process command, imported source SHA, runner path/version, capture DB/cursor/max-age arguments, sanitized config identity | PARTIAL — PID 5924, Python 3.12, runner path and exact command arguments were supplied. Local runner file SHA-256 is recorded below. Imported module/runtime source identity and effective config remain unproven. Command line has no visible market-capture DB/cursor/max-age arguments, so the required market poller configuration is not evidenced in this process invocation |
| S1-D | Prove KOSPI/KOSDAQ Snapshot delivery via existing bounded acceptance packet | Separately authorized fresh one-shot capture; isolated DB/cursor/run identity; five allowlisted GET statuses/reasons; both Snapshot presence, component completeness, timestamps and sequence/cursor | BLOCKED — historical diagnostics are not acceptance; candidate statically pinned to PR #77 HEAD `a24aa722221a76e418b171e6cd7a2899c560f497` (runner blob `117dc71d6f949e431b19db2ff055eed3f939d33e`, Main config blob `b285cd9077bd4435a627eb8cdad07ad77c58c061`); still requires a separately authorized fresh BWU-17 run, exact-run BWU-18 review, and independent BWU-19 execution authorization |
| S1-E | Diagnose/repair only the lowest failed Gateway-owned layer | Exact failing layer and narrow change proposal with offline validation; no child-project ownership transfer | PARTIAL — reconnect argument/PYTHONPATH parity correction in Draft PR #76 (3 focused tests PASS); isolated Consumer bridge opt-out restored in Draft PR #77 (24 tests PASS, compile and diff checks PASS). Both remain Draft/Open/Unmerged; no live reconnect or Consumer acceptance claimed |

### Confirmed architecture and diagnosis boundary

- Adapter HTTP.sys listener PID 4 with the request queue attached to the Adapter process is expected; this does not itself prove successful data Callback.
- Adapter `Connected` and `RealtimeRegistered` are session/registration indicators. Actual callback evidence is `Api_OnReceiveRealData` count/time plus parsed/published event identity.
- Futures/stock Adapter bridges do not create KOSPI/KOSDAQ aggregate market events.
- KOSPI/KOSDAQ Snapshot components are produced by the separate persisted REST Raw SQLite market-capture poller: `ka90005` → `PROGRAM_FLOW`, `ka20001` → `MARKET_INDEX_BREADTH`, `ka10051` → `MARKET_INVESTOR_FLOW`.
- The current Consumer process command line lacks the market-capture DB/cursor/max-age arguments. This is consistent with the previously observed lack of aggregate snapshots, but is not yet a proven live root cause because the running imported source SHA and exact effective config were not established.
- Current-main source defines `/v1/diagnostics/market-ingest` as HTTP 200 / DISABLED when no poller is configured. Historical 404 is not attributable to current main without the running imported source SHA.
- Official OpenAPI+ response places unsupported night futures outside the supported scope. Do not add FIDs, change registration, relogin or restart to force night callbacks. This does not prove supported daytime Callback health.

### Existing evidence to reuse

- PR #71: BWU-19 and REST Source-Time continuation review; historical Consumer bounded observation and REST↔HTS value comparison.
- PR #74: Adapter / Consumer process identity, exact main source trace and official night-session support answer.
- Issue #22: existing BWU-19 Gate A–E / five-GET acceptance packet and all historical observations. Do not duplicate the checklist or repeat historical probes/captures.

### Stage 1 stop / hold conditions

Stop if Adapter identity is ambiguous, shared state is unhealthy, a protected checkpoint is active, a competing TR exists, the endpoint is unavailable, response shape is unexpected, data is stale/missing, or the running source identity cannot be established.

Do not launch another Adapter; restart/relogin; activate recurring capture; alter DB, cursor, config, firewall, port or process lifecycle; or write private payloads to GitHub. A separately scoped runtime authorization is required before any live HTTP observation or capture.

**Stage 1 exit gate:** S1-A through S1-D have direct evidence and any repair needed in Gateway-owned scope has been implemented and validated. Consumer Snapshot HTTP success alone is insufficient; completeness and timestamps must be established.

## 5. Stage 2 — Data semantics, freshness and futures-history continuity

**Goal:** Prove timestamp semantics and bounded history response completeness without weakening fail-closed gates.

### Scope A — Market Source-Time / Freshness

| ID | Work package | Required evidence | Current disposition |
|---|---|---|---|
| S2-A1 | Resolve ka20001 timestamp semantics | Official field-level meaning of tm_n; relation to summary fields; trading date, timezone, precision and cadence | UNVERIFIED — existing official schema/sample/support evidence still does not bind tm_n to an absolute date/time or establish its relationship to the top-level summary |
| S2-A2 | Resolve ka10051 timestamp semantics | Official response observation/aggregation timestamp or authoritative confirmation that none exists; base_dt meaning; date/timezone/cadence | UNVERIFIED — the reviewed response schema has no observation timestamp; base_dt is request context, not source observation time |
| S2-A3 | Prove all-market Freshness Gate | Per-input true source_time, deterministic age calculation and 300-second ceiling; missing source time remains fail-closed | NOT_PROVEN — 2026-11-10 capture confirmed persistence, not source age |
| S2-A4 | Establish endpoint-level Source-Time evidence matrix | Provider-documented source timestamp, date/timezone binding, payload path, precision, and update semantics per endpoint/market | PARTIAL — ka90005 cntr_tm is a candidate time-of-day field only; it is not a proven absolute timestamp or a cross-endpoint freshness contract; ka20001 and ka10051 remain unqualified |

Rules:
- The Kiwoom support reply confirms domestic-stock data are KST only. It does not answer field-level date binding, event-vs-aggregate semantics, summary association, or a 300-second freshness SLA; do not treat the timezone statement as a Source-Time contract.
- Keep provider Source-Time separate from local `received_at`, `capture_completed_at`, `normalized_at`, request `base_dt`, another TR's timestamp, or the computer clock.
- `ka90005.cntr_tm` is only a time-of-day candidate in the reviewed evidence. Do not join it to a date, infer timezone/cadence/summary applicability, or generalize it to `ka20001`/`ka10051` without authoritative field semantics.
- `ka20001.tm_n` HHmmss lacks documented date/timezone association and proven relation to top-level summary; `ka10051` response schema lacks observation timestamp and `base_dt` is a request criterion.
- Do not substitute ka10010, ka20004, ka20005, date-only fields or realtime fields without an authoritative semantic equivalence and exact payload scope.
- Preserve the 300-second all-market ceiling unchanged. A freshness pass requires a true provider Source-Time for every mandatory input and deterministic age calculation against one fixed KST observation time. If any mandatory input lacks a qualified source timestamp, keep the aggregate gate `NOT_PROVEN` and fail closed. A subset/partial status must never be presented as an all-market PASS.
- A new capture cannot establish field semantics merely by repetition. Existing 2026-11-10 artifacts must be reused; no recapture is authorized or required for Source-Time investigation.

### Source-Time evidence work order (non-runtime, minimal path)

1. Reuse the already-completed official field-schema/sample/support audit and exact source-contract audit. Do not resubmit the same generic Kiwoom inquiry or repeat HTS↔REST value comparisons.
2. Build a sanitized endpoint matrix containing only field names, documented types, date/time binding, timezone, precision, semantic scope and authoritative source/reference. No raw customer payload, token, account identifier, or database content is copied to GitHub.
3. For `ka90005`, classify `cntr_tm` as `TIME_OF_DAY_CANDIDATE` until official source confirms its date binding, timezone and relationship to each returned row/summary. Existing `source_time_raw=None` contract is not overridden by inference.
4. For `ka20001`, require official definition of `tm_n`: whether it is observation/update time, its date binding, timezone, precision, which summary/component it describes, and whether it is refreshed on each response.
5. For `ka10051`, request/locate an authoritative response-field definition for an observation timestamp; keep `base_dt` classified as request date unless the provider explicitly documents otherwise.
6. If official materials show a field does not exist, record `PROVIDER_TIMESTAMP_UNAVAILABLE` for that endpoint and do not synthesize a timestamp. The all-market gate remains `NOT_PROVEN` unless the product owner explicitly changes which inputs are mandatory through a separately approved specification change.
7. Only after authoritative semantics exist, propose a separately scoped implementation/test design. Do not change the frozen schema, normalizer, evaluator, 300-second ceiling or runtime behavior under this documentation task.

### Scope B — OPT50011 / OPT50029 history continuity

| ID | Work package | Required evidence | Current disposition |
|---|---|---|---|
| S2-B1 | Offline implementation validation | Exact source SHA, Windows x86 self-contained publish and runtime-free Self-Test | PASS at recorded PR #24 tested head; no live OCX claim |
| S2-B2 | Deployed OCX continuation | Actual page-by-page responses for both TRs; continuation markers through terminal `sPrevNext=0`; bounded row/page counts and ordering | NOT_RUN — separate approval required |
| S2-B3 | Callback isolation | Request identity (request name + TR + screen), late-callback quarantine after timeout and no cross-TR misbinding | NOT_RUN — separate approval required |
| S2-B4 | Futures Collector acceptance | Owning AI-Futures-Trading-Master exact source and real history envelope acceptance | PARTIAL — 18 focused offline tests passed at recorded implementation head; live acceptance pending |

Rules:
- Reuse Gateway PR #24 and Futures PR #25 exact-head evidence; do not rerun tests unless source changes or a concrete failure requires targeted follow-up.
- Actual live continuation must be a separately approved, controlled acceptance on the existing manually logged-in Adapter/OCX session, with immediate preflight, no competing TR and protected-window compliance.
- The existing history-probe endpoint invokes both TRs and is not a discovery endpoint. No exploratory call.
- No blind retry after timeout or ambiguous pending callback. Stop on identity mismatch, unexpected page/count, duplicate/misordered data, missing terminal marker, overflow or protected window.
- Gateway owns shared Adapter/continuation transport; Futures project owns Collector, scheduling, strategy, daily artifacts and its readiness decision.

### Stage 2 exit gate

- Market Source-Time semantics are authoritative per TR, or explicit lack of a provider timestamp is documented and excluded from any claim of source-time freshness.
- The 300-second ceiling remains unchanged and all unresolved inputs fail closed.
- Both TR continuation and callback identity/terminal behavior are proven on the deployed OCX, or their unavailable scope is documented without claiming operational completion.
- Futures Collector accepts the intended complete history envelope in its owning repository.
- All evidence is exact-SHA, dated, and sanitized.

## 6. Stage 3 — Cross-project operational acceptance

**Goal:** Verify that the shared Gateway service is stable and safely consumable by both downstream projects.

| ID | Work package | Required evidence | Current disposition |
|---|---|---|---|
| S3-A | Single shared Adapter ownership | One process/session identity; manual login; localhost-only listener; no duplicate Adapter/OCX | NOT_STARTED |
| S3-B | Continuity and API acceptance | Shared session, Callback/event sequence continuity, Consumer health/diagnostics and no unexplained gaps | NOT_STARTED |
| S3-C | Market Master consumer acceptance | AI-Trading-Market-Master receives intended normalized data and independently validates persistence/freshness/quality/readiness | NOT_STARTED |
| S3-D | Futures Master consumer acceptance | AI-Futures-Trading-Master receives intended futures/history contract and independently validates Collector continuity/quality/readiness | NOT_STARTED |
| S3-E | Controlled recovery acceptance | Existing shared-state/guard/preflight policy; evidence-based lowest-layer diagnosis; post-action verification only if recovery is actually needed and separately authorized | NOT_STARTED |
| S3-F | Final safety and closure | read_only=true, execution_enabled=false, orders_authorized=false; no open severity-1 supported-scope defect; exact issue/PR evidence | NOT_STARTED |

Stage 3 must not start until Stage 1 and Stage 2 prerequisite gates are accepted. Do not cause an artificial restart to test recovery. No process lifecycle action may occur without the established policy and explicit operation-specific approval.

**Final gate:**
- Stage 1 PASS.
- Stage 2 required market and futures gates PASS, or documented provider-unavailable inputs are expressly excluded from readiness without pretending the gate passed.
- Stage 3 PASS.
- No open severity-1 operational defect affecting supported in-scope daytime products.
- Issue #22/#23 and downstream acceptance records updated with exact evidence, ownership and status.
- No full normal-operation claim while a mandatory gate remains `NOT_PROVEN`, `BLOCKED` or unaccepted.

## 7. Evidence index and work ownership

| Record | Role | Handling |
|---|---|---|
| Issue #22 | Consumer / market Snapshot and Source-Time evidence | Keep open until acceptance gates pass |
| Issue #23 | OPT50011 / OPT50029 continuation | Keep open until deployed OCX and Collector acceptance pass |
| PR #24 | Gateway continuation implementation and offline proof | Reuse tested source; live acceptance separate |
| AI-Futures-Trading-Master PR #25 | Futures Collector contract acceptance | Futures-owned; Gateway does not own scheduler/strategy |
| PR #71 | BWU-19 / Source-Time details | Supporting evidence |
| PR #74 | Adapter / Consumer runtime identity and support scope | Supporting evidence |
| PR #75 | Single three-stage execution index | This document is the authoritative stage register |

Ownership:
- Gateway: shared Adapter lifecycle, localhost APIs, shared transport/buffering, common diagnostics and controlled recovery.
- AI-Trading-Market-Master: domestic-equity persistence, market analysis, source freshness/readiness and dashboard semantics.
- AI-Futures-Trading-Master: Futures Collector, history collection, scheduler, strategy, daily artifacts and Futures readiness.
- Operator: manual OpenAPI+ login and explicit authorization for bounded live runtime actions.

## 8. Dated execution log

### 2026-11-05 — Consumer reconnect parity correction proposed

- Source review found `start_gateway.ps1` conditionally forwards the four opt-in market-capture arguments and scopes `04_Core/src` into child `PYTHONPATH`; `restart_consumer.ps1` previously forwarded only bind/port and did not restore that source path.
- Proposed narrow correction in Draft PR #76: validate any enabled capture DB path/max-age/cursor/poll settings before stopping the existing Consumer; forward the same optional arguments; scope and restore `PYTHONPATH`; keep checked-in `market_capture.enabled=false` unchanged.
- Added focused static test asserting launch-path parity and that the default remains OFF. Source-level checks and exact-head Windows SafeOffline validation pass: `git diff --check` PASS, PowerShell AST parse PASS, focused pytest **3 passed in 0.08s**. Test extra `.[test]` installed only in the isolated validation worktree. A pytest-asyncio fixture-loop-scope deprecation warning was emitted; no tests failed. PR #76 remains Draft/Open/Unmerged; this is not live reconnect or Market Capture acceptance.
- This is a latent recovery-path parity defect, not the cause of the currently disabled production poller. No database, cursor, config, capture enablement, process, Adapter, login, HTTP/TR or runtime operation was changed.
- PR #76: `fix/consumer-reconnect-market-capture-parity-20261105` → `main`, exact head `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7`, Draft/Open/Unmerged. Stage 1 remains PARTIAL; S1-D remains BLOCKED pending separate bounded runtime authorization.

### 2026-11-05 — Operator inventory reconciled; no reusable live Consumer DB selected

- New operator read-only transcript confirms Adapter PID 12296 and Consumer PID 5924 were created at 2026-11-05 10:25:47/48 local time (matching managed PID record UTC timestamps 01:25:48/49+00:00). Both still lack a market-capture DB argument. Shared parent PID 22164 is not present in the process snapshot; do not infer current supervisor ownership from this.
- Checked local `ops_config_v0.1.json` output: market capture is disabled; DB path is empty; max-age and cursor are null. No effective poller configuration was established.
- Runtime inventory lists historical per-run DBs/manifests: Issue #22 2026-10-20 captures, REST↔HTS 2026-11-04 capture, and earlier 2026-09-28/10-01 production validation outputs. These are historical run-scoped artifacts, not evidence of an approved active shared Consumer database. Do not repoint the live Consumer at any of them or repurpose a prior validation cursor.
- The runtime directory and its DB/manifests are local-only/ignored; GitHub cannot verify their contents. The filenames alone do not prove schema, row completeness, capture terminal status, KOSPI/KOSDAQ pairing, source-time semantics or sequence cursor. The 2026-11-04 4-call comparison also does not by its filename alone prove the full six-endpoint aggregate Snapshot capture.
- Current Stage 1 conclusion: the production Consumer's KOSPI/KOSDAQ aggregate poller is intentionally OFF under current Ops config, while historical validation DBs exist separately. There is no approved persistent DB/cursor choice in the repository. Stage 1 remains PARTIAL/BLOCKED; no configuration change is authorized under the current frozen scope.
- Local execution time confirms these process IDs have a runtime origin, but the exact local repo checkout commit/source hash is still not tied to the running process. PID 22164 is absent at snapshot. Do not alter or restart the shared session to resolve these uncertainties.

### 2026-11-05 — Canonical Ops configuration confirms poller default-off

- Read current-main `10_Ops/config/ops_config_v0.1.json`: `consumer.market_capture.enabled=false`, `database_relative_path=""`, `max_age_sec=null`, `start_after_sequence=null`; only `poll_sec=1.0` is populated.
- Read current-main `10_Ops/scripts/start_gateway.ps1`: it adds the four `--market-capture-*` arguments only when the config's `consumer.market_capture.enabled` is true. With the checked-in config, the normal Gateway launcher intentionally starts Consumer without the market capture poller arguments. This matches the operator's observed Consumer command line.
- This narrows the diagnosis from a possible Consumer launch omission to an explicit current-main default-off configuration. It is consistent with the project's opt-in/no-automatic-capture boundary and is not, by itself, a defect.
- The canonical config contains no approved DB path, max-age value or start-after cursor. Do not enable capture or guess these values. The existing runtime/local capture DB and cursor must first be identified read-only, and any activation remains a separate explicitly scoped decision because this plan prohibits changing DB/cursor/config or enabling recurring capture.
- Current operational conclusion: Adapter remains untouched; Consumer market poller is intentionally unconfigured by the checked-in Ops baseline. Stage 1 Snapshot acceptance is blocked pending operator-approved capture configuration/acceptance and source-time semantics; no automatic history backfill is implied.
- Additional Ops recovery-path finding: current-main `10_Ops/scripts/restart_consumer.ps1` rebuilds Consumer arguments using only runner, bind and port; unlike `start_gateway.ps1`, it does not read `consumer.market_capture` or restore the optional poller arguments. If market capture is enabled in a future approved configuration, this Consumer-only reconnect path would silently return the Consumer to poller-disabled mode. Record this as a narrow Ops script correction required before enabling capture; do not change it or activate capture in this evidence-only checkpoint.

### 2026-11-05 — Consumer poller configuration source trace

- Read current-main `09_Validation/tools/run_consumer_api.py` directly. Its parser defaults `market_capture_db`, `market_capture_max_age_sec` and `market_capture_start_after_sequence` to `None`; `market_poller` starts as `None` and `SQLiteMarketCapturePoller` is instantiated only when `args.market_capture_db` is truthy.
- The operator-supplied live Consumer command line contains only `--bind 127.0.0.1 --port 18766`. If the running process is executing the current-main runner implementation, this invocation leaves `app.state.market_capture_poller=None` and does not start the KOSPI/KOSDAQ REST Raw SQLite poller. This is now the leading, source-supported explanation for missing aggregate Snapshot ingestion.
- This is not yet a definitive live root-cause finding: the SHA-256 of the local runner file at collection time is recorded, but it does not prove the already-running process imported that exact file contents; the current-main Git blob SHA is a different hash type and is not directly comparable.
- No suitable existing launcher/config entry was established by this source read. Do not invent a DB path, cursor, max-age or poll interval; do not launch/restart Consumer or modify configuration until the existing approved capture DB/cursor and ownership are identified.
- Next bounded step: read-only inspect the currently running Consumer process start time/parent PID and the existing local Consumer launch configuration/log/PID metadata. Do not query localhost, alter runtime, or expose secrets. Once the effective DB/cursor settings are established, prepare a separately authorized Consumer-only recovery/acceptance; Adapter remains untouched unless its own health is proven degraded.

### 2026-11-05 — Stage 1 process identity follow-up

- Operator supplied a new read-only PowerShell transcript from canonical local repository path `D:\\chatgpr\\AI-Kiwoom-Gateway`.
- Process identity reconfirmed: Adapter PID 12296 / parent PID 22164; Consumer PID 5924 / parent PID 22164; Python executable `C:\\Users\\CJE\\AppData\\Local\\Programs\\Python\\Python312\\python.exe`.
- Adapter command line: `AI.Kiwoom.OpenApi.WindowsAdapter.exe --bind 127.0.0.1 --port 18765 --login --research-history-probe`. Adapter SHA-256 remains `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`.
- Consumer command line: `python.exe D:\\chatgpr\\AI-Kiwoom-Gateway\\09_Validation\\tools\\run_consumer_api.py --bind 127.0.0.1 --port 18766`. The invocation has no visible `--market-capture-db`, `--market-capture-max-age-sec` or `--market-capture-start-after-sequence` arguments. Therefore this process command does not evidence configuration of the market REST poller required for KOSPI/KOSDAQ aggregate Snapshots.
- Local runner file `09_Validation/tools/run_consumer_api.py` SHA-256: `9A8F4FC42206913A301E4BFAF4B0217FE10E6282FF50B3A7D4C127C92005184B`. This is the hash of the file at the local path at collection time; it does not prove which bytecode/module version the already-running Python process imported.
- Parent PID lookup in the submitted transcript returned no row because the filter compared ProcessId to the current pipeline object rather than the numeric parent ID. PID 22164 existence/image remains UNKNOWN from this transcript; do not infer missing parent or prove launcher identity.
- These observations improve S1-A/S1-C but do not establish a same-run Adapter UI/API/callback correlation, Consumer imported source identity, effective poller/database/cursor config, or Snapshot delivery/completeness.
- No HTTP/API request, TR, capture, Consumer restart, process lifecycle action, login/relogin, DB/config change or Actions run was performed in this update.

### 2026-11-05 — Stage 1 evidence reconciliation update

- Reconciled Issue #22 comments 6647088951, 6647134148 and 6648283800 with the existing PR #74 source review.
- Operator screenshots show an earlier LOGIN_REQUESTED / Connected=False state, then a separate Adapter UI READY / Connected=True / Realtime=True observation while Gateway diagnostics still reported NOT_CONNECTED, RealtimeRegistered=False and RawRealtimeCallbackCount=0. These are separate observations; they do not establish same-time identity or prove a callback failure in the active UI session.
- Read-only process evidence at 11:43 KST identifies Adapter PID 12296, executable path and SHA-256 1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A; HTTP.sys PID 4 request-queue attachment and Consumer PID 5924 / Python 3.12 listener on 18766 were observed. Parent PID 22164 was absent from the process table.
- Re-read current-main Adapter source: AdapterStatus exposes RawRealtimeCallbackCount, LastRawRealtimeAt and LastRealtimeAt; AdapterStateStore increments callback count only in the callback path. Current-main Consumer runner requires explicit market-capture DB, positive max-age and non-negative start-after-sequence to instantiate the market REST poller. Exact main source blobs: LocalStatusServer 957a0eee9910f67fd3c403f987939eb02a07603b; AdapterStatus 5ab02df5714ae88b0034f9ccd16c33618485c3bd; AdapterStateStore bee744254c9e9b83496b0caa08e90f7c6c5fb57f; OpenApiHostForm 2f5b7e631dafdbf7006dd899d08b01c5da933481; Consumer app.py 6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1; market_rest_bridge.py 4114662d8a9710a722aff8b6dbc66c7225c17495; run_consumer_api.py 1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd.
- Stage 1 diagnosis is narrowed but not closed: same-run Adapter UI/API/process correlation, supported-session callback/event evidence, Consumer imported source SHA and effective poller arguments, and fresh KOSPI/KOSDAQ snapshot acceptance remain missing.
- Remote local-device access was unavailable during this execution; no local process/API observation was performed. No live HTTP, TR, Consumer probe, process lifecycle action, login/relogin, DB/config mutation, capture, Actions, main update or merge occurred.

### 2026-11-05 — baseline and evidence consolidation

- Read current project instructions and operating guide.
- Confirmed PR #75 three-stage plan as the controlling execution baseline.
- Reviewed PR #71 Source-Time/BWU-19 evidence, PR #74 Adapter/Consumer static source trace and official OpenAPI+ night-futures support response, Issue #22 and Issue #23.
- Confirmed PR #24 Windows x86 publish and runtime-free Self-Test PASS at recorded exact head; live OCX continuation remains NOT_RUN.
- Confirmed Futures PR #25 focused 18-test result at recorded implementation head; live Collector acceptance remains pending.
- Confirmed `ka20001` / `ka10051` Source-Time UNVERIFIED; all-market 300-second Freshness Gate NOT_PROVEN.
- Confirmed Consumer Snapshot delivery and running imported source SHA NOT_PROVEN; no runtime authorization.
- No code, config, frozen contract, runtime, database, scheduler, process, Adapter or Consumer setting changed.
- No GitHub Actions, main update, PR merge/retarget or deployment.

## 9. Current execution queue

1. **Stage 1 — Evidence-only preparation:** use existing PR #74 and existing local diagnostics to identify the minimum missing same-run Adapter callback fields and Consumer imported-source/config identity fields. No live HTTP or process operation.
2. **Stage 1 — Bounded acceptance readiness:** the existing BWU-19 Gate A–E packet requires a new separately authorized BWU-17 six-capture run, exact-run BWU-18 review, and a pinned isolated Consumer candidate. PR #77 restores `--disable-openapi-bridges` on a current-main-based branch; exact HEAD `a24aa722221a76e418b171e6cd7a2899c560f497` passed Windows SafeOffline `git diff --check`, Python `compileall`, and focused pytest (**24 passed, 1 warning**). Use that exact candidate pin for any future isolated run only after its PR review/merge policy is separately resolved; do not switch the shared runtime. Then confirm dedicated DB/cursor/port, endpoint allowlist, timeouts/watchdog, response allowlist and teardown. Do not run until separately authorized.
3. **Stage 1 — Runtime acceptance:** after operation-specific authorization and immediate preflight, collect only the authorized evidence. Stop on any hold condition.
4. **Stage 2 — Source-Time:** await the already-submitted REST support inquiry; preserve the reply and evaluate exact field/TR/date/timezone semantics. No mapping change before evidence.
5. **Stage 2 — Futures history:** after separate authorization, execute controlled deployed-OCX acceptance and owning-project Collector acceptance, with no blind retries.
6. **Stage 3 — Integration:** only after prior stage exit gates; verify both child projects and the shared recovery/safety policy.
7. Update this same register with evidence links, exact SHAs, dated results and explicit dispositions. Do not create duplicate checklists or archives.

## 10. Change log

- 2026-11-05: Consolidated prior work areas into three sequential acceptance stages.
- 2026-11-05: Added explicit per-stage work packages, acceptance evidence, current dispositions, blockers, ownership, stop conditions, execution queue and dated evidence log. Existing evidence reused; no duplicate checklist or new runtime authorization created.
- 2026-11-05: Added operator-supplied Adapter/Consumer process command evidence and local Consumer runner file hash; corrected S1-C assessment to distinguish file-at-path hash from already-imported runtime module identity.

### 2026-11-05 — PR #76 exact-head local SafeOffline validation completed

- Operator created isolated detached validation worktree at exact PR head `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7`; canonical checkout was not used for test execution.
- `git diff --check refs/remotes/origin/main...HEAD`: PASS.
- PowerShell AST parse of `10_Ops/scripts/restart_consumer.ps1`: PASS.
- Repository test extra `.[test]` installed successfully in the validation worktree; focused `08_Tests/unit/ops/test_controlled_gateway_action.py`: **3 passed in 0.08s**.
- Worktree remained at the expected HEAD; `git status --short` returned no changes. pytest-asyncio emitted a deprecation warning because fixture loop scope is unset; tests passed and no unrelated config change was made.
- PR #76 description and comment updated with the exact validation evidence. PR remains Draft/Open/Unmerged. No Actions, main update, merge, runtime HTTP/TR, capture, DB/config/cursor mutation, Consumer/Adapter lifecycle operation or login/relogin occurred.
- Disposition: S1-E offline correction validation is complete for the changed scope; Stage 1 overall remains PARTIAL. S1-D still requires the existing five-GET bounded acceptance packet and explicit operator authorization. Do not infer live Consumer delivery or Snapshot completeness from unit tests.


### 2026-11-05 — BWU-19 current-main isolation prerequisite identified

- Re-read the preserved BWU-19 checklist from PR #65's exact historical branch. It requires `--disable-openapi-bridges` for the isolated Consumer so its stock/futures bridges do not poll the shared Adapter; the Market Capture poller must remain independently enabled for the approved run-scoped DB.
- Compared exact runner source pins: historical PR #66 HEAD `e0f5802682e25ce080706d45b3a021317b31cbb1` contains the flag and guards bridge task creation; current main runner blob `1f21c3fdd3b7a06c6107735dc4db6ef73c79d9fd` has no such argument and unconditionally starts both bridges. The old PR #66 is Draft/Open and based on a divergent pre-main branch, so it is not a safe current-main candidate pin.
- Opened current-main Draft PR #77: `fix/consumer-isolated-bridge-optout-20261105`, head `a24aa722221a76e418b171e6cd7a2899c560f497`. It restores the opt-in flag with default behavior unchanged, skips only Adapter-polling stock/futures bridges when explicitly requested, leaves the Market Capture poller independent, and adds two focused tests.
- Operator completed exact-head Windows isolated SafeOffline validation at PR #77 HEAD `a24aa722221a76e418b171e6cd7a2899c560f497`: `git diff --check` PASS; runner `compileall` PASS; focused `test_run_consumer_api_isolation.py` + `test_market_rest_bridge.py`: **24 passed, 1 warning in 1.35s**; detached worktree HEAD verified and `git status --short` empty. Warnings were existing pytest-asyncio fixture-loop-scope and Starlette TestClient/httpx deprecations. PR #77 description and Issue #22 comment updated with results. PR remains Draft/Open/Unmerged. No runtime, HTTP/API/TR, capture, DB/config/cursor, Adapter/Consumer lifecycle, login/relogin, Actions, main update or merge occurred.
- BWU-19 checklist design remains historical evidence; do not execute it against current main until PR #77 candidate is locally validated and pinned. Stage 1 remains PARTIAL; S1-D remains BLOCKED pending new BWU-17 capture, exact-run BWU-18 review and independent BWU-19 authorization.


### 2026-11-05 — PR #77 exact-head SafeOffline validation completed

- Isolated detached Windows worktree: `D:\\chatgpr\\AI-Kiwoom-Gateway-pr77-validation`.
- Exact tested HEAD: `a24aa722221a76e418b171e6cd7a2899c560f497`.
- `git diff --check refs/remotes/origin/main...HEAD`: PASS.
- `python -m compileall -q 09_Validation/tools/run_consumer_api.py`: PASS.
- `python -m pytest -q 08_Tests/unit/consumer/test_run_consumer_api_isolation.py 08_Tests/unit/consumer/test_market_rest_bridge.py`: **24 passed, 1 warning in 1.35s**.
- Worktree remained at exact HEAD and `git status --short` was empty. The one warning summary included pytest-asyncio fixture-loop-scope and Starlette TestClient/httpx deprecations; no failures.
- PR #77 body updated and Issue #22 comment `6656576658` records the validation. PR #77 remains Draft/Open/Unmerged; no Actions, merge, main update, live HTTP/API/TR, capture, DB/config/cursor mutation or process operation.
- Disposition: current-main-based Consumer runner supports the required opt-in bridge isolation flag at the tested candidate SHA. This is offline source/test validation only; BWU-19 runtime acceptance remains NOT_RUN/BLOCKED.


## 11. Current execution checkpoint — 2026-11-06 (GitHub-only reconciliation)

This section supersedes the older "Current stage status (2026-11-05)" and queue wording above where later evidence is available. It does not change frozen contracts or grant runtime authorization.

### Exact current GitHub state

- Main baseline remains `8f06d39a14a193ab9265caaa127bddc88b7a1715`.
- This plan branch remains `docs/gateway-normalization-3-stage-plan-20261105`; plan HEAD `d04d32d0528956e8820b7015476332710d128418`; plan file blob `d2b8ff78da702d1083b37a4663388f0aed54fc25`.
- PR #75, #76, #77, #71, #74 and Gateway PR #24 are Draft/Open/Unmerged.
- Futures PR #25 is also Draft/Open/Unmerged in `cje2142/AI-Futures-Trading-Master`, HEAD `15e69dfa4cd8303f06c82a6e48302073d454dfbc`, base `f7a527648d6fbd09a3923ab3765bc069ef8c30aa`. A prior connector response appeared to associate it with the wrong repository; the repository-qualified query above is authoritative.
- Gateway PR #24 HEAD `5c914c7efd7e91a9ae8da102ce9bbf8376b221f9`; implementation source head `e6cd7b8f01cf891dc914bc161f1530fa9ede3a63`. A GitHub compare confirms five commits ahead and only two documentation files changed. Reuse the already recorded Windows x86 publish/runtime-free self-test at the implementation source pin; do not repeat unchanged tests.
- Futures PR #25 HEAD `15e69dfa4cd8303f06c82a6e48302073d454dfbc`; tested implementation source head `4f8aa6a93f68de187f602d9f88661ef3f091b639`. GitHub compare confirms two commits ahead and only `09_Validation/GATEWAY_HISTORY_CONTINUATION_ACCEPTANCE_2026-10-19.md` changed. Reuse the previously recorded 18 focused tests at the implementation pin; do not claim they ran at the later docs-only head.

### Stage 1 — current disposition

- S1-A: PARTIAL. Existing Adapter PID/executable SHA/HTTP.sys attachment evidence exists, but same-run UI/API/process/session correlation remains incomplete.
- S1-B: NOT_PROVEN. No supported-session same-run callback count/time, event identity/sequence and Consumer receipt proof.
- S1-C: PARTIAL. Process command/path/port observations exist, but imported module identity and effective capture configuration remain unproven.
- S1-D: BLOCKED. 2026-11-06 BWU-17 RunRoot `AI-KG-Issue22-FreshInput-Harness-20261106T012155Z-fbf34789` has valid strict UTF-8 JSON manifest (5662 bytes; SHA256 `FBDC9AD6BF3102A6C531F1245AA8B9A0403580B9C89F460741FF9DF0FC99B63E`), six KOSPI/KOSDAQ × ka90005/ka20001/ka10051 output records with return_code 0, and matching `raw.sqlite3` path. This is manifest/stdout persistence-level evidence only; no independent SQLite raw-row/hash lineage validation.
- BWU-18 exact-run for 2026-11-06 remains BLOCKED: no contemporaneous approval/provenance tying approval ID/window, harness/base SHAs, capture branch and invocation start to this exact RunRoot. PSReadLine history and Downloads/TEMP filename scan did not establish these facts. The 11/02 and 11/04 approvals are not reusable. Do not synthesize an approval sidecar/profile, inspect SQLite, run the verifier or recapture.
- S1-E: offline correction scope validated in existing PRs. PR #76 exact head `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7` has PowerShell AST PASS and 3 focused tests PASS. PR #77 exact head `a24aa722221a76e418b171e6cd7a2899c560f497` has diff-check/compileall PASS and 24 focused tests PASS (1 warning). Both patches were directly inspected: #76 preserves opt-in capture args/PYTHONPATH on Consumer reconnect and validates settings before stop; #77 adds opt-in `--disable-openapi-bridges`, leaves default bridge behavior and independent market poller unchanged. No repeat test is needed without source changes.
- Main configuration still intentionally has `consumer.market_capture.enabled=false`, empty DB path, null max-age and null start-after-sequence. Main runner has no `--disable-openapi-bridges` option, while PR #77 adds it. Therefore do not run a BWU-19 isolated Consumer using Main's unmodified runner and do not turn capture on without approved DB/cursor/parameters and independent action authorization.
- BWU-19 new acceptance NOT RUN; historical 11/04 five-GET diagnostics are not current acceptance. BWU-20 NOT READY.
- Stage 1 remains PARTIAL / BLOCKED.

### Stage 2 — current disposition

- Source-Time for `ka20001` (`tm_n`) and `ka10051` (no documented response observation timestamp; `base_dt` request criterion) remains UNVERIFIED. All-market 300-second Fresh Input Gate remains NOT_PROVEN; preserve fail-closed semantics and do not substitute local timestamps.
- Gateway PR #24 offline Windows x86 publish and runtime-free Adapter self-test are PASS at implementation source SHA `e6cd7b8f01cf891dc914bc161f1530fa9ede3a63`, with later docs-only changes through PR head `5c914c7efd7e91a9ae8da102ce9bbf8376b221f9`. Published EXE SHA256 `1D2B1757FE43A224DFAA35350371EE62B9E8EF8386E963530D62F0E85B75518A`.
- Futures PR #25 focused tests: 18 passed at implementation head `4f8aa6a93f68de187f602d9f88661ef3f091b639`; later changes are docs-only through head `15e69dfa4cd8303f06c82a6e48302073d454dfbc`.
- Deployed OCX page-by-page continuation, terminal `sPrevNext=0`, actual late-callback behavior and live Futures Collector envelope acceptance remain NOT RUN. One history-probe GET runs both TRs serially; it is not a discovery endpoint. Separate operation-specific authorization and contemporaneous preflight are mandatory.
- Stage 2 remains PARTIAL / BLOCKED.

### Stage 3 — current disposition

- NOT STARTED. It depends on accepted Stage 1/2 gates and separate downstream evidence from AI-Trading-Market-Master and AI-Futures-Trading-Master.

### Next work order (do not skip gates)

1. GitHub-only static evidence reconciliation is complete for this checkpoint; reuse exact existing test evidence and PR source pins.
2. If a contemporaneous original 2026-11-06 approval/launch artifact already exists outside the searched locations, review it read-only and verify exact binding to the RunRoot. If no such artifact exists, permanently retain BWU-18 BLOCKED; do not generate replacement proof.
3. The next local task, if proceeding with Stage 1 evidence preparation, is a single read-only PowerShell inventory at the exact canonical repo path to confirm repo identity/branch/HEAD, worktree status without touching changes, current Adapter/Consumer PID/path/command identity, and sanitized Ops config identity. Do not run `shared_gateway_state.ps1` because it writes state/log files; do not call localhost, start/stop/restart, open DB, invoke capture/TR/API, or modify files. Full command follows in the execution handoff.
4. Only after exact runner/PR candidate review, an operator-approved run-scoped DB/cursor/age envelope and independent operation-specific authorization exist may BWU-19 Gate A–E be executed. Keep existing checklist; no duplicate.
5. Await authoritative Kiwoom REST Source-Time clarification. No schema/normalizer/threshold modification before source semantics are established.
6. Deployed OCX and Futures Collector acceptance require a separate coordinated operation approval and protected-window preflight. No exploratory call or retry after ambiguous timeout.
7. Stage 3 only after prior stage exit gates and both downstream repositories' own acceptance.

### Guardrails reaffirmed

No GitHub Actions; no Main changes; no PR merge/retarget/promotion; no deployment; no Adapter/Consumer lifecycle; no login/relogin; no live HTTP/API/TR/capture; no database/config/cursor/scheduler mutation; no orders. Preserve all worktrees, RunRoots, DBs, logs and user changes. Keep `read_only=true`, `execution_enabled=false`, `orders_authorized=false`, default capture OFF, localhost-only and manual login. Protected KST checkpoints remain 10:00, 11:00, 13:00, 14:00, 15:00 and 15:30 ±10 minutes.



## 12. Current execution checkpoint — 2026-11-09 (local evidence reconciliation)

This checkpoint supplements and supersedes the 2026-11-06 local-inventory queue where the operator supplied newer read-only evidence. It does not authorize runtime work or alter the frozen contracts.

### Operating rules re-confirmed
The repository-root `PROJECT_OPERATING_GUIDE.md` is the governing project workflow: preserve project-specific constraints; reuse existing evidence; do not run GitHub Actions; do not update Main, merge/retarget/promote PRs, deploy, or perform destructive cleanup; group unavoidable local work; and distinguish implementation, tests, local runtime and operational acceptance. This checkpoint follows those rules.

### Exact local checkout and preservation evidence
Operator-supplied read-only inventory at `D:\\chatgpr\\AI-Kiwoom-Gateway` reports:
- Branch: `tooling/safe-offline-local-validation-20261014`
- HEAD: `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f`
- `git status --short`: 21 entries (one tracked modification plus 20 untracked entries).
- `git worktree list --porcelain`: 130 record lines; two historical worktree records are marked prunable.
- No matching Adapter/Consumer processes and no TCP listeners on 18765–18767 were observed at the time of this inventory only.
- Local config SHA-256: `DF16C5EB5E1610346194F2AE9DB2D07100A4BE7BB39F04AE426B6D529F63642F`.
- Local Consumer runner SHA-256: `9A8F4FC42206913A301E4BFAF4B0217FE10E6282FF50B3A7D4C127C92005184B`.

All dirty/untracked files, backups, validation outputs, logs and worktrees remain operator data. Do not clean, reset, stash, checkout, prune, overwrite or delete any of them.

### Exact-revision source comparison
GitHub read-only inspection compared local HEAD `090c5c8ac04bc4c7ddb7325d1df31e26abc5338f` with Main:
- Status: DIVERGED; local is 18 commits ahead and 157 behind; merge base `9e54f43635755af4313607a24f01db46265c1901`.
- The local config at that exact commit has no `consumer.market_capture` object. Its `consumer` object contains only enabled, bind_host, port and runner_relative_path. Its `safety` flags are both false.
- Main's config has an explicit `consumer.market_capture` block with `enabled=false`, empty DB path, null max-age and null starting cursor. These are different static configurations; neither proves a running process loaded them.
- The local runner at that exact commit constructs the stock/futures bridges but has no market REST capture poller or bridge opt-out argument.
- Main's runner contains the independent market REST capture poller but does not yet contain PR #77's `--disable-openapi-bridges` opt-out.
- PR #77 exact head `a24aa722221a76e418b171e6cd7a2899c560f497` is the reviewed candidate that adds that opt-out while retaining the market poller. Existing exact-head SafeOffline evidence remains reusable: compileall/diff-check PASS and 24 focused tests PASS (1 warning). PR #76 exact head `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7` retains optional capture args/PYTHONPATH through reconnect; its existing AST and 3 focused tests PASS. The combined #76/#77 candidate's 5 focused SafeOffline tests, AST and diff-check already passed at the recorded four-file candidate; do not rerun unchanged tests.
- PR #78 and #80 remain separate Draft proposals based on the BWU-17 tooling branch; they are not runtime acceptance evidence and do not resolve the missing fresh-input/provenance gates.

### Decision
The canonical local checkout is NOT a valid current-Main runtime candidate. Do not launch Consumer/Adapter from it and do not use its local configuration as proof of the current Main or PR #77 runtime behavior. The observed absence of processes/listeners is only point-in-time and does not authorize starting anything.

Local config extraction is now complete for the displayed fields: `execution_enabled=false`, `orders_authorized=false`, Consumer enabled on loopback port 18766, and no `consumer.market_capture` object. The missing object must not be interpreted as proof that every capture mechanism is disabled; the local runner source itself has no market poller. Main remains the separate static source of truth for the current Main config.

### Updated acceptance status
- Stage 1: PARTIAL / BLOCKED. S1-A identity and S1-B callback/receipt remain unproven; S1-C local checkout identity is now statically understood but no running Consumer identity/effective args exist; S1-D/BWU-19 remains NOT_RUN/BLOCKED; S1-E offline source corrections remain validated at their recorded pins.
- BWU-17: historical 11/02 and 11/04 evidence remains reusable for historical capture/persistence only. No new capture is needed to repeat that proof.
- BWU-18: 11/06 exact-run remains BLOCKED because contemporaneous approval/provenance is absent. Do not retrofit or reuse prior approvals.
- BWU-19: NOT_RUN/BLOCKED. A new current-input acceptance would require a new separately authorized one-shot BWU-17 capture, exact-run BWU-18 review, exact isolated Consumer candidate, dedicated run-scoped DB/cursor/unused loopback port/watchdog and independent operation-specific authorization. General project autonomy is not that authorization.
- Even a successful BWU-19 ingestion/display run cannot prove decision eligibility while `ka20001`/`ka10051` source-time remains UNVERIFIED and the 300-second all-market gate remains NOT_PROVEN.
- Stage 2: PARTIAL / BLOCKED. Stage 3: NOT_STARTED. BWU-20: NOT_READY. Production Recovery: NOT_PROVEN.

### Next work order
1. Reuse existing PR #76/#77 exact-head tests and the existing BWU-19 Gate A–E checklist; no duplicate test/checklist work.
2. Keep work GitHub-only until an operation-specific authorization is supplied. The only permissible next runtime path is the documented fresh-input → exact-run BWU-18 → separately authorized isolated BWU-19 sequence. Do not start shared Adapter/Consumer, call localhost, inspect DB, invoke TR/provider/OAuth, or enable capture under this general instruction.
3. Continue waiting for authoritative field-level Source-Time semantics; keep unresolved inputs UNVERIFIED and the 300-second ceiling unchanged.
4. Do not begin Stage 3 until Stage 1 and mandatory Stage 2 exit criteria are evidenced.

No Actions, Main update, PR merge/retarget/promotion, deployment, process lifecycle, login/relogin, live HTTP/API/TR/provider request, capture, database/config/cursor/scheduler mutation, order action, or destructive local operation was performed.
### 2026-11-10 — REST Source-Time evidence boundary recorded

- Reused the existing Issue #22 evidence; no HTS screenshot request, repeat value comparison, REST recapture, provider request, or duplicate support inquiry.
- Existing paired HTS↔REST displayed-value comparisons remain PASS for the specific 2026-11-04 observation only (Issue #22 comments [6633074528](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6633074528) and [6633093342](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6633093342)). They do not establish timestamp semantics or freshness.
- Official schema and sample-code review establishes ka20001.inds_cur_prc_tm[].tm_n as an HHmmss time label for the time-series table, but does not establish its trading date, timezone, relation to top-level summary fields, or a usable absolute timestamp. The field must not be promoted to source_time.
- The published ka10051 response schema has no observation-time field; base_dt is a request reference date, not a response observation timestamp. The reviewed official support reply did not confirm whether another provider-side timestamp or metadata path exists. Therefore do not claim that no such metadata can ever exist; retain UNVERIFIED until authoritative evidence answers it.
- Main normalizers continue to set source_time=None and source_time_quality=MISSING; local received_at remains receipt time only. No source-time synthesis or cross-TR inference is permitted.
- Disposition: S2-A1 UNVERIFIED; S2-A2 UNVERIFIED; S2-A3 NOT_PROVEN; 300-second ceiling unchanged. ALL_MARKETS_FRESH_INPUT_GATE remains NOT_PROVEN and fail-closed.
- No code/schema/normalizer/quality/freshness/runtime changes. No Actions, Main update, PR merge/retarget/state transition, local commands, live HTTP/API/TR/OAuth, capture, DB/config/cursor/scheduler mutation, process lifecycle, deployment, or order action.
- Supporting Issue #22 records: [official schema review #6683029299](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6683029299), [normalizer/source inspection #6733954187](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6733954187), [official sample review #6735982752](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6735982752), [support reply disposition #6736208694](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6736208694), and [evidence reuse #6754326178](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6754326178).
### 2026-11-10 — Stage 1 isolated Consumer candidate pinned; Gate A–E re-assessed (GitHub-only)

- Reused the existing BWU-19 checklist at `10_Ops/docs/ISSUE22_BWU19_ISOLATED_CONSUMER_ACCEPTANCE_CHECKLIST_2026-10-30.md` (PR #65 branch `docs/handoff-continuation-20261030`, checklist blob `df061e1cbbd286f7c2394215c0d3b254a76051ee`) and existing Stage D/E source review. No duplicate checklist or test run.
- Selected the Main-based isolated-runner candidate PR #77, exact HEAD `a24aa722221a76e418b171e6cd7a2899c560f497`, base Main `8f06d39a14a193ab9265caaa127bddc88b7a1715`; PR remains Draft/Open/Unmerged.
- Exact candidate pins read from that branch: runner `09_Validation/tools/run_consumer_api.py` blob `117dc71d6f949e431b19db2ff055eed3f939d33e`; `10_Ops/config/ops_config_v0.1.json` blob `b285cd9077bd4435a627eb8cdad07ad77c58c061`. The config blob is identical to Main. These are Git blob identities, not runtime-loaded configuration evidence.
- Additional exact-head source pins: `consumer/market_rest_bridge.py` blob `4114662d8a9710a722aff8b6dbc66c7225c17495`; `consumer/app.py` blob `6d482b1fe43884927aecf9c3c7a4b2647ba5d7d1`; `quality/market_rest.py` blob `18051d29586a68bbe7380b829b8226d0340c5d47`.
- PR #77 adds `--disable-openapi-bridges` as opt-in; default behavior remains unchanged. The exact-head operator SafeOffline evidence already recorded in PR #77 is compileall PASS, diff-check PASS, and 24 focused tests PASS (1 warning). No tests rerun because the exact source is unchanged.
- Static source review: runner validates loopback bind and port range; market-capture arguments require DB + positive max-age + explicit non-negative cursor; bridge opt-out does not suppress the separate market poller. Poller opens SQLite with `mode=ro` and `PRAGMA query_only=ON`, but its age gate is `RECEIVED_AT_AGE_ONLY`. The diagnostics endpoint reports DISABLED when no poller is configured; market snapshot routes exist but return 404 when no snapshot exists. Quality evaluator for `ka20001`/`ka10051` requires `source_time=None` and MISSING quality, then yields PARTIAL/DEGRADED rather than a freshness proof.

#### Existing Gate A–E checklist disposition after exact candidate review

| Gate | Updated status | Evidence boundary |
|---|---|---|
| A — runtime identity and safety | PARTIAL / NOT RUN | Exact candidate commit and config blob are pinned; no current runtime process, effective args/config, unused dedicated port, or same-run PID/executable proof exists. |
| B — poller and ingestion | NOT RUN | Poller wiring and read-only DB behavior are statically present; no approved run DB, cursor, diagnostics, or capture-to-event lineage was exercised. |
| C — snapshot/component completeness | NOT RUN | KOSPI/KOSDAQ snapshot and diagnostics routes exist in source; no authorized HTTP response, snapshot presence, market isolation, or component completeness evidence exists for this candidate. |
| D — freshness/decision eligibility | NOT_PROVEN | Poller age is based on local `received_at`; `ka20001`/`ka10051` source time remains MISSING/UNVERIFIED; 300-second all-market gate remains fail-closed. |
| E — stability/stop conditions | NOT RUN | No bounded runtime window, watchdog, repeated generation/sequence observation, or teardown was executed. These require explicit operation-specific authorization. |

- This source review does not authorize runtime. The existing checklist's preconditions remain: a new time-scoped BWU-17 capture approval and provenance, exact-run BWU-18 review, dedicated run-scoped DB/cursor, unused loopback port, and a separate BWU-19 authorization naming exact Consumer SHA, endpoints, duration/watchdog and teardown.
- The existing 11/02 and 11/04 capture evidence remains historical only. The 11/06 run remains ineligible for exact-run BWU-18 due missing contemporaneous provenance. No new capture is required unless current-input runtime acceptance is deliberately pursued.
- PR #76 is not part of the isolated direct-run candidate: it changes Ops reconnect argument parity, not the direct runner isolation flag. PR #76 and #77 remain separate Draft proposals; neither is merged or combined on Main.
- Next decision: keep BWU-19 runtime BLOCKED / NOT RUN. No PowerShell/local task is needed for this GitHub-only source review. If current-input runtime acceptance is later pursued, first obtain the separate fresh-capture authorization; then exact-run BWU-18; then a separate BWU-19 operation authorization. No shared Adapter/Consumer lifecycle action is permitted.
- No Actions, Main update, PR merge/retarget/state transition, local command, live HTTP/API/TR/OAuth, capture, DB/config/cursor/scheduler mutation, process lifecycle, deployment, or order action occurred.

### 2026-11-10 — BWU-17 capture / Source-Time disposition / next-window preparation reconciliation

This entry reconciles the latest Issue #22, PR #67, PR #75 and Issue #82 evidence. It does not create a new approval or authorize a new runtime action.

**A. 2026-11-10 capture artifact — historical run, not the 2026-11-11 approval window**
- PR #67 comment [6756537127](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67#issuecomment-6756537127) and reconciliation [6756573754](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67#issuecomment-6756573754) record a 2026-11-10 production manifest with exactly six allowlisted KOSPI/KOSDAQ × ka90005/ka20001/ka10051 records, all PERSISTED with numeric return_code=0, sequences 1–6, payload hashes/sizes, and read_only=true / execution_enabled=false / direct_runtime_auto_promotion=false.
- The supplied transcript did not independently show the Harness child exit and final ManifestValidation summary; therefore manifest/persistence evidence is PASS while Harness-level transcript completeness is PARTIAL.
- The manifest exposes received_at but no per-record provider Source-Time. PR #67 source audits [6756587406](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67#issuecomment-6756587406), [6756593361](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67#issuecomment-6756593361), [6756632254](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67#issuecomment-6756632254), [6756642991](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67#issuecomment-6756642991), and [6756676455](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67#issuecomment-6756676455) establish that the approved REST path sets source_time_raw=None, source_time=None, source_time_quality=MISSING and the manifest builder records only receive time. The raw SQLite file was not inspected.
- Final disposition for this 2026-11-10 capture: persistence/read-only evidence PASS; Source-Time / 300-second freshness NOT_PROVEN; do not retrofit, recapture, or promote it.

**B. Separate 2026-11-11 one-shot approval and preparation**
- Issue #22 comment [6754549766](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6754549766) records a distinct approval for 2026-11-11 10:20:00–10:30:00 KST, one invocation only, exactly six read-only requests (KOSPI/KOSDAQ × ka90005/ka20001/ka10051), zero retries. This is not the 2026-11-10 capture approval/run and cannot be moved or reused.
- The isolated preparation is already complete; see PR #67 comment [6755014755](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67#issuecomment-6755014755) and PR #75 comment [6755022166](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/75#issuecomment-6755022166): exact HEAD c3c8bbda4bfd13991f54e929c37b879540fa3388; exact harness/Runbook blobs; required baseline ancestor; exactly two allowlisted changed paths; clean checkout; OfflineSelfTest exit 0. Capture was NOT executed by this preparation step.
- Still-unverified day-of hard gates: official KRX session/notice; actual local protected-checkpoint exclusion and buffer; Python/import readiness; approved process-only credential source and presence without printing values; new unique RunRoot/dedicated DB. If any gate is missing or ambiguous before the approved window, do not invoke capture and do not move the window.

**C. Current next sequence — reconciled 2026-11-10**
1. Reuse the completed 2026-11-10 BWU-17 RunRoot/manifest and source-contract audit. Do not run a duplicate capture to reproduce persistence evidence.
2. Do not invoke the separate 2026-11-11 one-shot approval window merely because it remains in the historical Runbook; no new capture is required or authorized by this Source-Time work order. Leave that approval unused unless the owner later states a distinct current-input acceptance need and issues a fresh, valid approval.
3. Source-Time work is now evidence-blocked, not capture-blocked. Continue only if genuinely new authoritative first-party field semantics become available; otherwise retain the endpoint dispositions and `ALL_MARKETS_FRESH_INPUT_GATE=NOT_PROVEN`. Do not repeat the completed 337-API survey, generic support inquiry, HTS↔REST comparison, or existing synthetic tests.
4. No endpoint extractor/runtime/schema/normalizer/evaluator change is approved. Any future implementation requires an exact endpoint-specific authoritative contract and a separately reviewed isolated implementation/test scope.
5. BWU-19 remains BLOCKED until a separate authorization specifies exact Consumer SHA, dedicated run DB/cursor, unused loopback port, GET allowlist, timeout/watchdog and teardown. Stage 3 remains NOT_STARTED until its own acceptance evidence exists.

No GitHub Actions, Main change, PR merge/retarget/promotion, deployment, provider/API/OAuth/TR call, new capture, raw DB access, process lifecycle, credential mutation, config/cursor/scheduler change, or order action was performed by this documentation reconciliation.


### 2026-11-10 — 11/10 capture reuse; no duplicate capture; Source-Time work order

**Owner direction:** retain the completed 2026-11-10 BWU-17 capture as evidence and proceed with Source-Time / 300-second Freshness proof. A duplicate 2026-11-11 capture is not required merely to reproduce the already-proven six-record persistence/read-only result.

**Correction to previous sequencing:** the older 2026-11-11 one-shot approval record remains a historical, separate authorization entry. It is not a required next step for this Source-Time work. Do not invoke it simply because it exists; do not move, revive, or reinterpret its window. No new capture is authorized by this plan update.

**Evidence reused:**
- 2026-11-10 exact RunRoot and manifest disposition remain as recorded in PR #67 comment [6756537127](https://github.com/cje2142/AI-Kiwoom-Gateway/pull/67#issuecomment-6756537127): six allowlisted KOSPI/KOSDAQ × three endpoint records persisted; return_code=0; sequence 1–6; read-only and execution-disabled flags true; direct runtime auto-promotion false.
- Manifest persistence/read-only result is PASS. Harness-level child exit/final ManifestValidation transcript completeness remains PARTIAL because those lines were not independently present in the supplied transcript.
- Source-Time audit proves the capture manifest/source path used `received_at`, while the approved Raw builder passed `source_time_raw=None`, `source_time=None`, `source_time_quality=MISSING`. This does not supply provider source time. The raw SQLite file was not inspected.
- Endpoint semantics already reviewed: `ka90005.cntr_tm` is a candidate time-of-day field but absolute date binding and applicability are not proven; `ka20001.tm_n` lacks authoritative date/time/summary semantics; `ka10051` reviewed schema has no observation timestamp and `base_dt` is request context.
- 2026-11-10 Python import preflight is PASS, but it is only local module readiness and has no effect on Source-Time proof.

**Source-Time and Freshness disposition:**
- `ka90005`: `TIME_OF_DAY_CANDIDATE / NOT_QUALIFIED`.
- `ka20001`: `SOURCE_TIME_UNVERIFIED`.
- `ka10051`: `SOURCE_TIME_UNVERIFIED` (no observation timestamp in reviewed schema).
- `ALL_MARKETS_FRESH_INPUT_GATE`: `NOT_PROVEN`.
- 300-second ceiling: unchanged.
- `received_at` is never a substitute for Source-Time.
- No timestamp synthesis, inferred date join, fallback to another TR, or partial-to-all-market promotion.

**Next concrete work:** documentation/source-only endpoint contract matrix using existing official evidence; identify only genuinely new authoritative field definitions needed to qualify each endpoint. If no such source is available, preserve provider-unavailable/unverified disposition and fail closed. No duplicate capture, provider call, OAuth/TR, DB access, runtime probe, schema/normalizer/evaluator/freshness change, or decision-eligibility promotion.

**Safety:** Main unchanged; PR #75 branch only; Draft/Open/Unmerged retained; no GitHub Actions, merge, retarget, deployment, live call, credential access, DB/config/cursor/scheduler change, Adapter/Consumer lifecycle action, or order action.

### 2026-11-10 — fresh official upstream delta check (Step 2)

Read the current `main` branch files in `Kiwoom-Securities/Kiwoom-REST-API` through GitHub, without API execution:
- `kiwoom/_data/kiwoom_api_spec.json` current blob remains `15ee3a916d266a0e4c0a4f77e286e4ec9017ca84`, identical to the Step 11 pinned spec blob.
- Current official `ka20001` example blob `bf8efe30b078baa8bb1eaca0111de6337ae60f5e` still treats `tm_n` as a display field and defines no date/timezone/observation semantics; summary contains no Source-Time.
- Current official `ka10051` example blob `339eb721a8e788d8fc3f980111d09569efb8e166` keeps `base_dt` as request context and exposes no response observation timestamp.
- No new first-party timestamp contract or 300-second availability semantics were found. This is a delta check, not a repeated full 337-entry survey.

Result: upstream delta check PASS / no new qualifying evidence. Endpoint dispositions remain unchanged; `ALL_MARKETS_FRESH_INPUT_GATE=NOT_PROVEN`; 300-second ceiling unchanged; no local work, runtime, API/OAuth/TR, capture, DB, or credential operation required. Next action is event-driven: recheck only when Kiwoom publishes a new field-level definition/schema/example or the operator supplies new authoritative evidence. No speculative implementation.

Record: Issue #22 comment [6762379337](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22#issuecomment-6762379337).