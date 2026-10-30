# AI-Kiwoom-Gateway — Issue #22 단계별 진행 인계 V5

- 기준일: 2026-10-30 (KST)
- 저장소: `cje2142/AI-Kiwoom-Gateway`
- GitHub main HEAD reviewed: `9e921fbba3a134a692769378b24232cb67d0ee25`
- 문서 브랜치: `docs/issue22-stepwise-plan-20261026`
- 지정 로컬 경로: `D:\chatgpr\AI-Kiwoom-Gateway`
- Issue: [#22](https://github.com/cje2142/AI-Kiwoom-Gateway/issues/22)
- Issue 상태: OPEN / Production recovery NOT PROVEN

## 1. Stage 4B — Poller / Source Timestamp / Cursor audit
**상태: COMPLETE (GitHub static source and test review; no tests or runtime executed)**

Reviewed files:
- `04_Core/src/ai_kiwoom_gateway/consumer/market_rest_bridge.py`
- `04_Core/src/ai_kiwoom_gateway/normalizer/ka90005.py`
- `04_Core/src/ai_kiwoom_gateway/normalizer/ka20001.py`
- `04_Core/src/ai_kiwoom_gateway/normalizer/ka10051.py`
- `04_Core/src/ai_kiwoom_gateway/quality/ka90005.py`
- `04_Core/src/ai_kiwoom_gateway/quality/market_rest.py`
- `10_Ops/config/ops_config_v0.1.json`
- `10_Ops/scripts/run_rest_shadow_series.ps1`
- `09_Validation/tools/capture_market_snapshot_production_readonly.py`
- `08_Tests/unit/consumer/test_market_rest_bridge.py`
- `08_Tests/unit/normalizer/test_market_snapshot_source_normalizers.py`
- `08_Tests/unit/quality/test_market_snapshot_source_quality.py`

### 1.1 Poller freshness gate

Confirmed:
- `SQLiteMarketCapturePoller._freshness_gate()` parses timezone-aware `record.received_at`, converts to UTC, and accepts only when `0 <= age_seconds <= max_age_seconds`.
- This is an ingestion-time gate. It is evaluated before the event enters Runtime.
- The gate is explicitly described in diagnostics as `RECEIVED_AT_AGE_ONLY`.
- It does not calculate age from the provider's source timestamp.
- The poller opens the existing SQLite database with `mode=ro` and enables `PRAGMA query_only = ON`.
- The ingestor fails closed if no freshness gate is configured.

Conclusion: the configured max-age bounds capture receipt age at ingestion; it does not guarantee that a previously created Runtime Snapshot remains fresh when read later. The API/Runtime serving-time expiration gap recorded in V4 remains.

### 1.2 Source timestamp by endpoint

- `ka20001`: Normalizer explicitly emits `source_time=None` and `source_time_quality=MISSING`. Quality marks the record PARTIAL/DEGRADED with `age_basis=RECEIVED_AT_ONLY_NO_SOURCE_TIMESTAMP`.
- `ka10051`: same explicit missing source-time treatment and PARTIAL/DEGRADED quality.
- `ka90005`: Normalizer derives `source_time` from request date plus response `cntr_tm`, with `source_time_quality=DERIVED_DATE`. This derived value is not, by itself, proof of live source freshness. Quality remains `PENDING_DIRECT_RUNTIME` unless separate Production series freshness/progression evidence is supplied; the current path sets `runtime_freshness_verified=False`.
- The Poller's SQL projection selects `received_at` and lineage/payload fields but does not select Raw DB `source_time`, `source_time_raw`, or `source_time_quality`. The reviewed Normalizers therefore provide the event timestamp semantics described above rather than consuming those Raw DB timestamp columns.

Conclusion: no source-freshness proof exists for ka20001/ka10051; ka90005's derived time remains separately gated. Receipt time must not be substituted as proof of source time.

### 1.3 Cursor and restart semantics

Confirmed:
- Poller requires an explicit non-negative integer `start_after_sequence`; no implicit sequence-zero default.
- Query filters target endpoints `ka90005`, `ka20001`, `ka10051`, selects rows with `store_sequence > cursor`, orders ascending, and limits batch size.
- Cursor advances in memory after each selected row, including stale/poison rows, to avoid repeatedly blocking on rejected rows.
- Diagnostics explicitly state `EXPLICIT_START_AFTER_SEQUENCE_NO_DURABLE_CHECKPOINT`.
- No durable checkpoint is written by the Poller. A new process needs an operator-supplied cursor; restart/resume correctness is not automatic.

### 1.4 Capture cadence versus Consumer poll cadence

Current `ops_config_v0.1.json` distinguishes:
- `consumer.market_capture.enabled=false`, DB path blank, max-age and cursor null, `poll_sec=1.0`.
- `rest_shadow.enabled=true`, `probe_interval_sec=600`, `expected_read_only_market_requests_per_probe=6`.

`poll_sec=1.0` is the Consumer's interval for reading an existing SQLite DB; it is not a Provider request schedule.

`run_rest_shadow_series.ps1` uses `rest_shadow.probe_interval_sec` when `-IntervalSec` is not supplied. It repeatedly invokes the one-shot capture tool, passing a fresh per-probe DB and manifest path. The capture tool issues six read-only market requests per probe (KOSPI/KOSDAQ × ka90005/ka20001/ka10051). The series runner requires credentials in its process environment and invokes the tool with `--ack-read-only-production`.

Request arithmetic for six requests per probe:
- 600-second interval: 36 requests/hour.
- 300-second interval: 72 requests/hour.
- 240-second interval: 90 requests/hour.

The arithmetic does not approve a cadence. The existing 300-second freshness policy and existing request-budget controls remain unchanged. 240 seconds is not approved. No capture series or Provider/OAuth call was executed in this review.

## 2. Test evidence reviewed (not executed)

`test_market_rest_bridge.py` includes:
- endpoint-to-event mapping,
- explicit missing source-time assertions for ka20001/ka10051,
- rejection of naive received_at,
- fail-closed behavior without a freshness gate,
- acceptance only when a freshness gate passes,
- explicit cursor requirement,
- fresh-row poller read and cursor policy,
- payload integrity mismatch rejection.

No explicit test was found in the reviewed test file for:
- stale row rejection at max-age boundary,
- source-time freshness for ka20001/ka10051 (the source timestamp is explicitly absent),
- Runtime/API Snapshot expiration after successful ingestion,
- WebSocket suppression of a Snapshot after elapsed-time expiry,
- durable cursor checkpoint/resume.

No test was run. The existing tests are source-inspection evidence only.

## 3. Combined Stage 2 / Stage 4 findings

1. Stage 2 local inventory is COMPLETE: current process PID 15760 owns 127.0.0.1:18766; Capture args absent; local config Capture disabled; result JSON and transcript paths verified. Preserve canonical checkout state (1 tracked modification, 3,162 untracked entries).
2. The canonical local checkout HEAD `090c5c8...` is old. Local main `1a0bf835...`; cached origin/main `a7f46f31...`; local compare `main...origin/main = 0 26`. Cached remote-tracking ref is not live GitHub main. GitHub main reviewed is `9e921fb...`.
3. Stage 4A complete: Readiness/Runtime/API serving paths have no elapsed-time expiration gate in inspected code.
4. Stage 4B complete: Poller freshness is received_at-only at ingestion; source-time gaps and explicit cursor/no-checkpoint semantics confirmed.
5. Start/restart discrepancy remains: `start_gateway.ps1` forwards opt-in Capture args and PYTHONPATH; `restart_consumer.ps1` does not.

## 4. Next major steps

| Stage | Scope | Status |
|---|---|---|
| 1 | GitHub diagnosis and staged plan | COMPLETE |
| 2 | Local Runtime Identity & Config Inventory | COMPLETE (read-only) |
| 3 | Five bounded loopback GETs on existing listener | BLOCKED — separate explicit approval |
| 4A | API / Runtime / Readiness serving-time review | COMPLETE |
| 4B | Poller / source-time / cursor / cadence audit | COMPLETE (static review) |
| 4C | Consolidated remediation design and independent review | NEXT — GitHub-only design first |
| 5 | BWU-17 one-shot six Production captures | BLOCKED — separate authorization and approved window |
| 6 | BWU-18 Source Timestamp & Cursor audit on fresh capture | BLOCKED — Stage 5 evidence |
| 7 | BWU-19 isolated Consumer acceptance | BLOCKED — Stage 6 pass and separate authorization |
| 8 | BWU-20 E2E acceptance and Issue closure decision | NOT READY |

### Stage 4C — proposed design scope (no implementation yet)

Separate remediation candidates:
A. Reuse a single validated Capture argument/config builder for start and restart paths, including repository-relative DB validation and PYTHONPATH setup.
B. Define a serving-time freshness contract for REST, bundle, and WebSocket snapshot surfaces; do not silently equate receipt age with source age.
C. Preserve the 300-second policy; when source_time is absent or unverified, expose explicit UNVERIFIED/BLOCKED semantics rather than substituting received_at.
D. Define cursor handoff/resume behavior without adding an implicit historical replay or silent checkpoint assumption.

Before any code modification, get an independent read-only Claude review of the design and compatibility impacts. No branch, source, config, PR, runtime, or tests should be changed by that review.

## 5. Safety and execution boundaries

- No GitHub Actions.
- No main modification, PR merge/retarget, or Issue close.
- No changes to official capture config, P1–P10, 300-second freshness policy, READ_ONLY, `execution_enabled=false`, or `orders_authorized=false`.
- No Consumer/Adapter lifecycle action, HTTP runtime observation, Provider/OAuth request, Production capture, or DB content access without separate explicit authorization.
- No canonical checkout cleanup/reset/checkout/test. Preserve all existing files, logs, DBs, and untracked artifacts.
- Local work remains grouped by major stage into one PowerShell block, using a fresh isolated clone where required.

## 6. Current conclusion

Static source evidence establishes:
- ingestion freshness is received_at-only;
- source timestamps are absent for ka20001/ka10051;
- ka90005 source time is derived and still requires separate Production freshness/progression evidence;
- cursor has no durable checkpoint;
- poll cadence and Provider capture cadence are separate;
- the Runtime/API/WebSocket serving path lacks a time-based Snapshot expiry gate in inspected code;
- restart path omits Capture configuration forwarding.

These findings do not prove current live recovery or justify enabling capture, changing cadence, or changing main. Issue #22 remains OPEN and Production recovery remains NOT PROVEN.
