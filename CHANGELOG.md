# CHANGELOG

## 2026-09-30 - Remote Desktop Commander efficiency policy
- Added a project-level operating rule targeting roughly 20-30% fewer Remote Desktop Commander tool calls without reducing execution speed, safety or validation quality.
- Compatible reads, edits, tests, status checks and audits should be batched; duplicate reads and unnecessary intermediate polling should be avoided.
- Isolation remains mandatory when needed for fault diagnosis, safety gates or authoritative validation evidence.

## 2026-09-30 - Stable readiness evidence gate hardened
- Stable Operations Readiness now requires the current Stable Readiness, Operation Checklist, Daily Open, Daily Close and Ops Integrity validation evidence files in addition to the earlier Ops evidence set.
- Ops Integrity baseline was refreshed only for the intentional Stable Readiness script change and remained 14/14 PASS.
- Development state correctly remained REVIEW_REQUIRED only because `repo_clean=false`; current evidence missing count stayed 0.
- After commit `097c61006957887a5edd057aa092def183c3cd61`, clean-HEAD validation returned `CORE_STABLE_OPERATIONS_READY` with `ops_integrity_pass=true`, required evidence files missing=0, and Daily Open `READY_FOR_DAILY_OPERATION`.
- Full Gateway regression: 295 PASS.

## 2026-09-30 - Ops Integrity Baseline PASS
- Added SHA256 + byte-size baseline for 14 critical Ops/runtime files including the local built OpenAPI+ Adapter executable.
- Added observation-only `validate_ops_integrity.ps1`; authoritative clean-HEAD result PASS with missing/hash/size mismatch counts all 0.
- Stable Operations Readiness now requires `ops_integrity_pass=true`, increasing the core gate from 20 to 21 checks.
- Clean-HEAD Stable Operations remained `CORE_STABLE_OPERATIONS_READY`; Daily Open remained `READY_FOR_DAILY_OPERATION` with review flags=0.
- Baseline updates require intentional-change review and regression; it must not be updated merely to silence drift.
- Full Gateway regression: 294 PASS.

## 2026-09-30 - Daily Open Report automation PASS
- Added observation-only `daily_open_report.ps1` combining Stable Operations Readiness, START_PRE checklist, remote-safe monitoring state and Retention dry-run.
- Dirty development state correctly returned REVIEW_REQUIRED before the implementation commit.
- Authoritative clean-HEAD run at `43e00db5a3e45951b5788e5701033fb232b8519d` returned `READY_FOR_DAILY_OPERATION` / exit 0.
- Stable readiness=CORE_STABLE_OPERATIONS_READY, START_PRE=READY_FOR_MANUAL_START, review flags=0.
- Retention remained dry-run with 0 removed files; remote transport/listener remained disabled.
- Report performs no process control, login, network change, deletion, execution or orders; next action is manual Gateway start only.
- Full Gateway regression: 290 PASS.

## 2026-09-30 - Daily Close Report automation PASS
- Added non-destructive `daily_close_report.ps1` consolidating Gateway status, security audit, Retention dry-run, Validation Evidence inventory, remote-safe monitoring state and optional daily monitor metrics.
- No-monitor day is explicitly reported as `NO_MONITOR_METRICS` rather than treated as failure.
- Authoritative 2026-09-30 run returned `SAFE_DAILY_CLOSE` / exit 0 from Gateway STOPPED.
- Security PASS, Retention dry-run with 0 removed files, Validation Evidence 35 files / 3,148,976 bytes unchanged, remote transport/listener disabled, review flags=0.
- Report performs no process control, login, network changes, deletion, execution or orders.
- Focused recent Ops tests: 17 PASS; full Gateway regression: 285 PASS.

## 2026-09-30 - Operation start/stop checklist automation PASS
- Added observation-only `operation_checklist.ps1` with START_PRE, START_POST, STOP_PRE and STOP_POST phases.
- Checklist never performs process control, login, network changes, execution/orders, automatic recovery or Retention Apply.
- Clean-HEAD START_PRE returned `READY_FOR_MANUAL_START`.
- Existing manual `start_gateway.ps1 -NoLoginRequest` produced WAITING_FOR_OPENAPI_LOGIN; START_POST returned `START_SEQUENCE_VALID`.
- STOP_PRE returned `READY_FOR_MANUAL_STOP`; existing manual `stop_gateway.ps1` stopped Consumer and Adapter; STOP_POST returned `SAFE_TO_LEAVE_STOPPED`.
- Final Gateway state STOPPED with both ports closed and credentials absent.
- Fixed pre-existing Ops Runbook heading/newline formatting while preserving content.
- Focused tests: 17 PASS; full Gateway regression: 279 PASS.

## 2026-09-30 - Core Stable Operations Readiness PASS
- Added consolidated fail-closed `stable_ops_readiness.ps1` gate across Git cleanliness, read-only/manual-login safety, execution/order disablement, recovery/retention policy, security audit, remote transport policy and Validation Evidence archive policy.
- Development self-check correctly returned REVIEW_REQUIRED with only `repo_clean=false` before the implementation commit.
- After commit `638f881e0ea5abde02bdbd5eb24a59902e87db16`, the authoritative clean-HEAD run returned `CORE_STABLE_OPERATIONS_READY` / exit 0.
- All 20 core checks passed; failed core checks=0; missing required evidence files=0.
- Active-market callback, real external disconnect-reconnect and supported market-control-event evidence remain explicitly PENDING and do not block core readiness.
- Focused tests: 16 PASS; full Gateway regression: 273 PASS.
- Automatic recovery, Retention Apply, remote transport, execution and orders remain disabled.

## 2026-09-30 - Retention approval + Validation Archive Policy READY
- Added explicit Production retention Apply approval gates while keeping `retention_apply_enabled=false`.
- Added Validation Evidence archival policy: automatic deletion prohibited, inventory-only mode, no archive transport/destination configured, source deletion prohibited.
- Added read-only SHA256 inventory tool for `runtime_data/validation`; authoritative inventory found 35 files / 3,148,976 bytes and modified no Production evidence.
- Optional checksum manifest persists only under gitignored Ops archive_inventory.
- Runtime validation exposed a Windows PowerShell `Path.GetRelativePath` compatibility defect; replaced with fail-closed root-relative path handling before acceptance.
- Focused retention/archive tests: 12 PASS; full Gateway regression: 268 PASS.
- Production Retention Apply remains OFF.

## 2026-09-30 - Remote transport security policy READY
- Added fail-closed remote transport policy with transport disabled by default (`enabled=false`, `transport=NONE`, no listener).
- Future transport requires authentication, encryption, audit and explicit operator approval.
- Remote commands, broker login, process control, execution/orders, retention control and sensitive export are explicitly blocked.
- Added non-mutating policy validator; runtime PASS confirmed with zero network/firewall/route/listener changes.
- Focused remote security tests: 12 PASS; full Gateway regression: 263 PASS.
- External transport remains disabled.

## 2026-09-30 - Remote-safe monitoring snapshot + Ops Runbook READY
- Added `10_Ops/scripts/remote_status_snapshot.ps1`, producing a sanitized operational JSON snapshot from the existing localhost Ops monitor.
- Snapshot persistence uses protected `runtime_data/ops/state/remote_status_snapshot.json`; no new external listener or transport is opened.
- Explicitly excludes secret values, credential-presence details, account identifiers, process IDs, local paths, machine identifiers and raw market payloads.
- Added `01_Docs/REMOTE_MONITORING_CONTRACT_v0.1.md`; any future mobile/remote transport requires a separate security review.
- Added `01_Docs/OPS_RUNBOOK_v0.1.md` covering STOPPED, WAITING_FOR_OPENAPI_LOGIN, READY, DEGRADED, SAFETY_BLOCK, callback silence, OpenAPI disconnect, Consumer/Adapter failure and storage/disk response.
- Runtime STOPPED snapshot generation PASS: NoPersist exit 0, persisted exit 0, `remote_safe=true`, transport/listener false, all prohibited-data inclusion flags false.
- A chunk-boundary PowerShell parse defect was found by runtime validation and fixed before acceptance.
- Focused recent Ops regression: 17 PASS; full Gateway regression: 257 PASS with one known Starlette/httpx deprecation warning.
- Execution/orders, automatic recovery and retention Apply remain disabled.

## 2026-09-30 - OpenAPI continuity observer READY
- Added `10_Ops/scripts/observe_openapi_continuity.ps1` for broker/network disconnect-reconnect evidence.
- Observer is strictly observation-only: no network adapter/firewall/route manipulation, no automatic recovery, no process restart, no OpenAPI login automation, no execution.
- PASS requires READY/PRODUCTION/connected baseline, observed connected->disconnected->connected transitions, healthy local Adapter process, restored final Production connection, and no local process/endpoint failure contamination.
- No disconnect event returns REVIEW_REQUIRED / NO_DISCONNECT_EVENT_OBSERVED; disconnect without reconnect also remains REVIEW_REQUIRED.
- STOPPED structural run correctly returned REVIEW_REQUIRED / GATEWAY_NOT_READY_FOR_OPENAPI_CONTINUITY_OBSERVATION / exit 1.
- Focused continuity+callback tests: 11 PASS; full Gateway regression: 251 PASS with one known Starlette/httpx deprecation warning.
- Real externally caused broker/network disconnect-reconnect evidence remains pending and will not be simulated as PASS.

## 2026-09-30 - Live callback gate and market-event classification READY
- Added `10_Ops/scripts/validate_live_callback.ps1` for the final post-reboot active-market continuity check.
- Validator requires READY / PRODUCTION / RealtimeRegistered + read-only safety and snapshots a fresh starting AdapterSequence so pre-existing buffered events do not count.
- PASS requires sequence advance, at least one futures trade callback, at least one futures orderbook callback, and no overflow/truncation.
- `NO_CALLBACK_OBSERVED` and partial callback evidence return REVIEW_REQUIRED and are explicitly not classified as system failure by themselves.
- Added `01_Docs/MARKET_EVENT_CLASSIFICATION_v0.1.md` separating SYSTEM_FAILURE / MARKET_CONTROL / SESSION_INACTIVE / NORMAL_MARKET_ACTIVITY / UNKNOWN_REVIEW_REQUIRED.
- Market-control states such as circuit breaker, sidecar, VI, trading halt and auction/session transition require explicit supported evidence; no wall-clock-only inference is promoted.
- STOPPED structural run correctly returned REVIEW_REQUIRED / GATEWAY_NOT_READY_FOR_LIVE_CALLBACK_VALIDATION / exit 1.
- Focused Ops regression: 19 PASS; full Gateway regression: 246 PASS with one known Starlette/httpx deprecation warning.
- Actual active-market callback recovery remains pending the next daytime session.

## 2026-09-30 - Real PC reboot continuity PASS
- Captured clean PRE continuity checkpoint at HEAD `029121112870341c4579f60fa682cf748fdb7248` with Gateway STOPPED, ports closed, credentials absent, auto-start/auto-recovery/retention Apply disabled.
- Performed a real Windows reboot; Remote Desktop connection dropped and returned, and POST `-RequireBootChange` verified the boot timestamp changed.
- POST continuity checks all PASS: repo HEAD preserved, read-only/manual-login policy preserved, execution/orders disabled, auto recovery disabled, retention 7 days preserved, credential presence zero, validation evidence present, Gateway remained STOPPED, ports 18765/18766 remained closed.
- Manually started Gateway after reboot; a brief Adapter-health initialization DEGRADED state converged to `WAITING_FOR_OPENAPI_LOGIN` within seconds.
- Manual OpenAPI+ Production login restored `READY / PRODUCTION / A016C000 / F 202612 / RealtimeRegistered=true` while execution/orders remained disabled.
- Post-login live callback evidence was not observed in this check: AdapterSequence=0, LastRealtimeAt=null, trade/orderbook null, event_count=0. Live callback recovery remains a separate next-active-market follow-up and is not falsely marked PASS.
- Validation: `09_Validation/OPS_REBOOT_CONTINUITY_2026-09-30.md`.

## 2026-09-30 - Ops Hardening Batch C PASS
- Added `10_Ops/scripts/audit_security.ps1`; audit emits no secret values and checks tracked sensitive extensions, credential literals, runtime logs/artifacts, Process/User/Machine credential presence, runtime_data tracking and `.env` ignore state.
- Synthetic credential literals under `08_Tests/` are reported separately and do not count as operational leakage.
- Security audit PASS: operational tracked findings 0, runtime findings 0, credential environment presence 0, sensitive tracked extensions 0, runtime_data tracked files 0.
- Added `10_Ops/scripts/run_offline_replay_recovery.ps1`; it clears REST credentials in-process and replays stored Production evidence without network or execution.
- Offline Replay authoritative run `20260930_132848_offline_replay`: Market Snapshot PASS, 0B/0D PASS (33 VERIFIED/ACCEPT), OpenAPI Futures PASS (68 VERIFIED/ACCEPT); each path produced identical semantic hashes across two runs.
- Focused Ops Batch B/C regression: 20 PASS; full Gateway regression: 233 PASS with one known Starlette/httpx deprecation warning.
- Automatic recovery remains disabled; retention Apply remains disabled.
- Validation: `09_Validation/OPS_HARDENING_BATCH_C_2026-09-30.md`.
- Next: retention Apply policy decision and next-trading-day/PC-reboot continuity; external broker/network disconnect remains follow-up evidence.

## 2026-09-30 - Ops Hardening Batch B PASS
- Hardened Start/Stop semantics and verified duplicate start keeps existing Adapter/Consumer PIDs while duplicate stop remains safely idempotent.
- Fixed status precedence so component process/health failures become DEGRADED before WAITING_FOR_OPENAPI_LOGIN can mask them.
- Added additive operational `reason_codes` for component process state, health reachability, OpenAPI connectivity, server mismatch and realtime registration diagnostics.
- Updated monitor to accept expected status exit codes 0/1/2, preserve `status_exit_code`, propagate `status_reason_codes`, and continue observation through DEGRADED / SAFETY_BLOCK states.
- Watchdog output now includes status reason codes; automatic recovery remains disabled.
- Hardened seven-day retention dry-run: candidate/protected counts and bytes, managed PID/current monitor-state protection, and future Apply requires Gateway STOPPED.
- Synthetic eight-day-old retention test: ordinary file candidate=1, PID-area protected=1, Apply refused while deletion disabled, no file deleted.
- Runtime hardening checks: duplicate Start/Stop PASS; pre-login Consumer failure -> DEGRADED / status exit 1; monitor exit 0 with process_down=true; reason-code propagation PASS.
- Focused Ops regression: 17 PASS; full Gateway regression: 227 PASS with one known Starlette/httpx deprecation warning.
- Validation: `09_Validation/OPS_HARDENING_BATCH_B_2026-09-30.md`.
- Next: Ops Hardening Batch C — secrets/log/process-environment security audit and offline/replay recovery reproducibility. Retention Apply remains disabled.

## 2026-09-30 - Live Failure / Recovery core PASS and JSON status fail-closed fix
- Active-market clean restart validated: STOPPED -> manual start -> WAITING_FOR_OPENAPI_LOGIN -> manual Production login -> READY with A016C000 realtime restored.
- Controlled Adapter process loss produced DEGRADED / STALE_PID while preserving read-only safety; manual Adapter restart plus manual Production login returned READY and realtime resumed.
- Controlled Consumer process loss produced DEGRADED / STALE_PID while Adapter remained READY/PRODUCTION/realtime active; manual Consumer restart returned READY without another OpenAPI login.
- Found `status_gateway.ps1 -Json` returned exit 0 during DEGRADED because JSON mode exited before the shared status exit policy.
- Fixed JSON mode to preserve the same fail-closed exit policy as human output: SAFETY_BLOCK=2, DEGRADED/SERVER_MISMATCH_DEMO=1, normal states=0.
- Live runtime verification: Consumer-down DEGRADED returned exit 1; recovered READY returned exit 0; Adapter realtime sequence progressed 1816 -> 1846 after recovery observation.
- Focused Ops regression: 12 PASS; full Gateway regression: 222 PASS with one known Starlette/httpx deprecation warning.
- Automatic recovery remains disabled; ExecutionEnabled=false and OrdersAuthorized=false throughout.
- Validation: `09_Validation/OPS_FAILURE_RECOVERY_LIVE_2026-09-30.md`.
- Core local Failure / Recovery gate is accepted; next-day/PC-reboot continuity and externally caused broker/network disconnect remain follow-up hardening evidence.

## 2026-09-30 - Failure / Recovery Batch A PASS
- Added `10_Ops/scripts/run_failure_recovery_test.ps1` for offline-safe process/port fault injection.
- Authoritative run `20260930_112200_failure_recovery`: 5/5 scenarios PASS.
- Verified stale PID cleanup, PID mismatch termination refusal, unmanaged Adapter port fail-closed guard, Consumer crash/manual restart, and Adapter crash/manual restart.
- The harness requires STOPPED baseline, absent REST credentials, `-NoLoginRequest`, ExecutionEnabled=false, OrdersAuthorized=false and automatic recovery disabled.
- Deterministic failure-path regression covers REST 503->200 recovery, timeout, SQLite/storage failure visibility, runtime_metrics persistence failure isolation/recovery and realtime reconnect behavior.
- Focused Failure/Recovery regression: 15 PASS; full Gateway regression: 221 PASS with one known Starlette/httpx deprecation warning.
- Final Gateway state: STOPPED; localhost ports released; no credentials persisted.
- Validation: `09_Validation/OPS_FAILURE_RECOVERY_BATCH_A_2026-09-30.md`.
- Remaining recovery evidence: next-day clean restart/manual OpenAPI login and controlled real OpenAPI connection recovery.
- Circuit breaker, sidecar and VI are tracked separately as market-event classification tests, not system failures.

## 2026-09-30 - 2-Hour Daytime Combined Production PASS
- Run 20260930_090059_daytime_confirm completed PASS.
- OpenAPI+ Shadow: 423/423 READY samples, 70,868 realtime events, zero disconnect/overflow/truncation.
- REST series: 13/13 probes PASS, 78 expected read-only market requests.
- Runtime instrumentation delta: REST failure/retry/backoff 0, SQLite/storage failure 0, metrics persistence failure/retry 0.
- The prior probe #9 defect point was passed without recurrence.
- ExecutionEnabled=false and OrdersAuthorized=false throughout; automatic recovery remained disabled.
- Validation: 09_Validation/OPS_DAYTIME_CONFIRMATION_PASS_2026-09-30.md.
- Next: Failure / Recovery Test, then remaining Ops Hardening.

## 2026-09-29 - Night-session diagnostic excluded; daytime confirmation plan frozen
- KRX night-session diagnostic produced no OpenAPI+ realtime events despite READY/PRODUCTION and fresh post-open SetRealReg registration.
- Local OpenAPI definitions contain separate night realtime types, but a supported night code/master binding was not established.
- No speculative adapter code modification was made.
- Diagnostic run 20260929_175801_night_confirm is excluded from Production validation evidence.
- Gateway returned to STOPPED; execution remains disabled.
- Next gate frozen as a 2-hour daytime Combined Production confirmation with 10-minute REST probes.
- Required next-gate conditions: all REST probes PASS, metrics_persistence_failure delta = 0, realtime events > 0, no disconnect/overflow/truncation, execution disabled throughout.
- After PASS: proceed to Failure / Recovery Test, then remaining Ops Hardening.
- Validation note: 09_Validation/OPS_NIGHT_SESSION_DIAGNOSTIC_2026-09-29.md.

## 2026-09-29 - Market-close Long Shadow + runtime metrics persistence hardening
- Repeat 30-minute Combined Production Shadow PASS: 109/109 READY samples, 11,959 realtime events, REST 4/4 probes PASS.
- Market-close Long Shadow OpenAPI+ PASS: 15,690.77 sec, 945/945 READY samples, 107,802 realtime events, no disconnect/overflow/truncation.
- REST Long series REVIEW_REQUIRED: 27/28 probes PASS; probe #9 failed after HTTP success due local runtime_metrics os.replace WinError 5.
- Root cause classified as local observability persistence defect, not verified Kiwoom REST service failure.
- Hardened RuntimeMetricsRecorder: unique temp names, bounded PermissionError retries, best-effort persistence isolation, retry/failure counters and temp cleanup.
- Ops monitor / daily summary / Shadow summary now expose metrics-persistence retry/failure; a true persistence failure increment triggers REVIEW_REQUIRED.
- Windows contention stress preserved 3,000 REST success updates without terminating the data path; no temp-file leak.
- Focused regression 21 PASS; full Gateway regression 218 PASS.
- Validation: 09_Validation/OPS_FOUNDATION_BATCH3_MARKET_CLOSE_AND_METRICS_FIX_2026-09-29.md.
- Next gate: fresh active-market Combined confirmation with metrics_persistence_failure = 0.

## 2026-09-29 - Chained repeat-30m to market-close validation
- Added `run_30min_then_close.ps1`.
- Stage 1 repeats a 30-minute Combined Production Shadow.
- Stage 2 starts only after Stage 1 PASS and continues to 15:45 local time.
- REST credentials are entered once, inherited in process memory only, and cleared after the chain.
- Combined runner now accepts inherited process credentials without persisting them.
- Fail-closed chain tests added; Ops 26 PASS, full Gateway 214 PASS.
## 2026-09-29 - 30-minute Combined Production Shadow PASS
- Run `20260929_100825_003b3ac1` completed 1801.848 seconds with 109/109 READY samples.
- OpenAPI+ realtime: 15,876 events (5,926 trade / 9,950 orderbook), max realtime age 1 sec, no disconnect/overflow/truncation.
- REST Production series: 4/4 probes PASS at 600-second intervals, 24 bounded read-only market-data requests total.
- Runtime instrumentation: REST/SQLite/storage failure deltas all 0; execution remained disabled and orders unauthorized.
- Preserved original top-level Combined `REVIEW_REQUIRED` false-negative caused by nullable REST child ExitCode; added reassessment artifact and hardened wrapper to use completed REST summary as authoritative.
- Wrapper hardening regression: Ops 24 PASS; full Gateway 212 PASS.
- Validation: `09_Validation/OPS_FOUNDATION_BATCH3_30MIN_COMBINED_PRODUCTION_2026-09-29.md`.
- Next gate: 1-hour Combined Production Shadow Runtime.
## 2026-09-29 - Combined OpenAPI+ / REST Shadow runner hardening
- Added run_rest_shadow_series.ps1 and run_combined_production_shadow.ps1 for same-run OpenAPI+ realtime and bounded REST read-only validation.
- REST credentials are entered with masked SecureString prompts and kept only in launcher/child process environment.
- First combined attempt was classified REVIEW_REQUIRED after a local runner defect; it is not a REST API failure result.
- Fixed REST runner working directory and native stderr handling using Start-Process with repository WorkingDirectory and separated stdout/stderr.
- Fixed REST Shadow cadence at 600 seconds, six read-only market requests per probe, credential persistence disabled.
- Ops tests: 23 PASS; full Gateway regression: 211 PASS.
- Added 09_Validation/OPS_COMBINED_SHADOW_RUNNER_FIX_2026-09-29.md.

## 2026-09-28 - Ops Foundation v0.1 Batch 3 Shadow Runtime Harness
- Added Shadow.Common.ps1, run_shadow_observation.ps1 and summarize_shadow_run.ps1 under 10_Ops/scripts.
- Added conservative shadow policy: 30-minute default, 15-second sampling, Production READY gate, auto recovery disabled and raw market-event persistence disabled.
- Production mode refuses to start unless READY + PRODUCTION + realtime registration and execution-disabled safety all pass.
- Harness records run-specific manifest/samples/summary with process health, realtime event deltas, overflow/truncation, DQ observations when available, REST/SQLite/storage deltas, CPU/RAM and storage growth.
- Raw realtime event fields are counted in memory but are not written to Shadow evidence.
- SmokeMode validation passed with WAITING_FOR_OPENAPI_LOGIN and no automatic login/start/stop behavior.
- Incomplete-run test correctly returned REVIEW_REQUIRED / RUN_NOT_COMPLETED / exit 1.
- Ops unit tests: 19 PASS; full Gateway regression: 207 PASS.
- Added 09_Validation/OPS_FOUNDATION_BATCH3_HARNESS_2026-09-28.md.
- Next gate: real 30-minute Production Shadow Runtime during an active target-market window.

## 2026-09-28 - Ops Foundation v0.1 Batch 2 runtime instrumentation
- Added internal RuntimeMetricsRecorder for authoritative REST HTTP/transport and SQLite/storage operational counters without changing the frozen consumer data contract.
- HttpxRestTransport now records request success/failure, consecutive HTTP/transport errors and last status/error while preserving response bytes and existing request semantics.
- REST retry/backoff are explicitly reported as 0/0 with policy NONE_V0_1 because v0.1 has no REST retry/backoff mechanism.
- SQLiteStore and StoreSequenceAllocator now record real SQLite write successes/failures; schema file read errors are not misclassified as SQLite write failures.
- StorageWriter records Raw persistence pipeline failures while preserving COLLECTED_NOT_PERSISTED behavior.
- Ops child Python processes receive AI_KIWOOM_OPS_RUNTIME_METRICS_DIR; Monitor aggregates process snapshots and daily summary reports counter deltas.
- Synthetic aggregation smoke verified REST requests=2, failures=1, retry/backoff=0/0, SQLite failures=1 and pipeline failures=1; synthetic snapshot was removed immediately after the test.
- No-login Ops smoke passed and returned cleanly to STOPPED with ExecutionEnabled=false.
- Snapshot/data-contract consistency tests: 4 PASS; full Gateway regression: 200 PASS.
- Added 09_Validation/OPS_FOUNDATION_BATCH2_RUNTIME_INSTRUMENTATION_2026-09-28.md.
- Batch 2 is COMPLETE; next gate is a 30-minute Production Shadow Runtime during an active market window.

## 2026-09-28 - Ops Foundation v0.1 Batch 2 core observability
- Added observation-only Health Monitor, foreground Watchdog and daily Ops summary under isolated 10_Ops/.
- Added local NDJSON metrics/state for process identity, endpoint reachability, OpenAPI connection transitions, realtime event age, CPU/RAM, runtime_data size and disk usage.
- Optimized stopped-state status checks to skip localhost timeout calls when managed processes are not running; stopped monitor sample reduced to about 1.25 seconds in validation.
- Controlled detector simulations passed: stale managed PID -> process_down_detected=true; verified running dummy process without health listener -> endpoint_failure_detected=true.
- No-login running Watchdog smoke passed without false process-down/endpoint/disconnect signals and collected process memory plus CPU delta metrics.
- Realtime stale alerts remain disabled; 60/180 second values are provisional candidates only pending Shadow Runtime evidence.
- REST consecutive-error/retry/backoff and SQLite write-failure counters are not exposed by the current runtime, so Batch 2 records them as null / NOT_EXPOSED instead of fabricating values.
- Automatic recovery remains disabled; no broker login or restart behavior was automated.
- Ops unit tests: 12 PASS; full Gateway regression: 197 PASS.
- Added 09_Validation/OPS_FOUNDATION_BATCH2_CORE_2026-09-28.md.

## 2026-09-28 - Ops Foundation Batch 1 Production READY validation
- Completed the manual Kiwoom OpenAPI+ Production login path through the new Ops launcher.
- Repeated status checks returned overall READY with Connected=true, ServerType=PRODUCTION, front future A016C000 / F 202612 and RealtimeRegistered=true.
- Consumer remained RUNNING / READY_NO_DATA with read_only=true and execution_enabled=false; Adapter ExecutionEnabled also remained false.
- Safety remained localhost-only, orders unauthorized and runtime_execution_safe=true.
- last_realtime_at was empty at the validation instant, so this gate proves control-plane READY and registration, not fresh realtime event receipt; event age/continuity remains Batch 2 / Shadow Runtime scope.
- Added 09_Validation/OPS_FOUNDATION_BATCH1_PRODUCTION_READY_2026-09-28.md.
- Ops Foundation Batch 1 is complete; next stage is Batch 2 Health Monitor / Watchdog / Metrics.

## 2026-09-28 — Ops Foundation v0.1 Batch 1
- Added isolated 10_Ops/ manual operations layer without modifying frozen Normalizer, Data Quality, Snapshot or Adapter contracts.
- Added manual start/stop/status PowerShell scripts with managed PID identity records and localhost-only health checks.
- Status surfaces OpenAPI+ Connected, ServerType, front futures contract, realtime registration, Consumer health and on-demand REST credential presence without printing secret values.
- ExecutionEnabled=false and Orders unauthorized are mandatory pre-action safety invariants; PC auto-start and automatic OpenAPI+ login remain disabled.
- Added 7-day runtime_data retention policy skeleton; Batch 1 deletion is intentionally disabled and dry-run/list only.
- Structural/no-login smoke passed: STOPPED -> WAITING_FOR_OPENAPI_LOGIN -> STOPPED; start/stop PID lifecycle and Consumer READY_NO_DATA health verified.
- Added five Ops contract tests; full Gateway regression now 190 PASS.
- Production interactive login READY-path verification subsequently passed; see `09_Validation/OPS_FOUNDATION_BATCH1_PRODUCTION_READY_2026-09-28.md`.

## 2026-09-28 — v0.1 Contract Freeze
- Froze the read-only v0.1 Gateway data contract after all required Phase 7 Production runtime gates completed explicit review.
- Harmonized the Quality Report contract with current runtime outputs, including `age_ms` and current `age_basis` modes.
- Expanded Market/Sector snapshot schemas to match actual runtime payloads and added contract-consistency tests.
- Actual Production snapshot validation passed against the frozen schemas: Market 2/2 and representative Sector 6/6.
- Freeze-target JSON schema parse check: 14 PASS; contract consistency tests: 4 PASS; full Gateway regression: 185 PASS.
- Execution/Orders remain DISABLED / NOT AUTHORIZED; automatic DIRECT_RUNTIME promotion remains disabled.
- RESEARCH features remain RESEARCH-only; contract freeze does not promote them to trading signals.
- Added `09_Validation/V0.1_CONTRACT_FREEZE_2026-09-28.md`.
- Post-freeze work moves to operational hardening, longer shadow runtime, latency/error statistics and additional provider-code validation as needed.


## 2026-09-28 — Sector Snapshot Production DIRECT_RUNTIME promotion
- Completed the final Phase 7 component runtime gate with 12 Production read-only captures and six representative Sector Snapshot paths across KOSPI/KOSDAQ.
- Representative sectors: KOSPI 008/013/021 and KOSDAQ 119/124/111, covering chemical, electrical/electronics and financial groups.
- All six ka20001 sector index/breadth samples passed direction-prefix, change-percent reconstruction and breadth-identity checks; all six matching ka10051 provider sector rows were unique and unit-valid.
- Production replay produced 12 sector source events as VERIFIED/ACCEPT and six Sector Snapshots as COMPLETE/READY with current parent Market Snapshot references.
- Sector relative strength remains descriptive RESEARCH data and is not promoted to a trading signal or ranking.
- Hardened Sector Snapshot timestamp ordering to use timezone-aware instants and relative-strength arithmetic to use Decimal semantics before final float conversion.
- Added guarded Production capture/replay tools and representative sector-path registry records; automatic promotion remains disabled.
- Combined Sector Snapshot semantic hash: `06132646272779f0a1854a5abbd7abc7388162939825025452955fe1e0088293`.
- Phase 7 required Production runtime gates are now complete; next milestone is v0.1 Contract Freeze consistency review.
- Final Gateway regression at this checkpoint: 181 PASS; Adapter self-test, config parse, diff check and final Sector Production replay PASS.


## 2026-09-28 — Market Snapshot Production DIRECT_RUNTIME promotion
- Captured six Production read-only responses for KOSPI/KOSDAQ x ka90005/ka20001/ka10051; all persisted with return_code=0 and execution disabled.
- Promoted ka20001 aggregate-market 001/101 semantics to DIRECT_RUNTIME: direction-prefix index values verified, change-percent reconstruction matched within 0.005 percentage point, and breadth identities matched formed-stock counts for both markets.
- Promoted ka10051 aggregate market rows 001/101 to DIRECT_RUNTIME using the official amount-unit contract; provider aggregate investor values remain authoritative and sector rows are not summed or auto-promoted.
- Market Snapshot Production replay passed for both KOSPI and KOSDAQ with PROGRAM_FLOW, MARKET_INDEX_BREADTH and MARKET_INVESTOR_FLOW all VERIFIED/ACCEPT; snapshots are COMPLETE and Consumer Bundle readiness is READY.
- Production captures exposed two additional ka90005 double-sign fields, `dfrt_trde_netprps` and `dfrt_trde_netprps_qty`; 200-row cross-market arithmetic validation supported field-specific handling with max residual one native step. ka90005 Normalizer is now v0.2.2; no global double-minus repair was added.
- Fixed Market Snapshot `snapshot_time` ordering to compare timezone-aware instants instead of lexicographic mixed-offset ISO strings.
- Added guarded Production capture/replay tools for Market Snapshot validation; runtime Raw remains ignored and auto-promotion remains disabled.
- Combined Production Market Snapshot semantic hash: `50f8dbd58d07e3d4b4d1d713a1855a59fa1a890cbafd3c79c41dbe57c28c07b3`.
- Sector Snapshot DIRECT_RUNTIME remains the next separate component gate.
- Final Gateway regression at this checkpoint: 179 PASS; Adapter self-test and config/diff checks PASS.


## 2026-09-28 — OpenAPI+ Futures Production DIRECT_RUNTIME promotion
- Completed real Production OpenAPI+ login after joint-certificate setup; Adapter reached READY with `ServerType=PRODUCTION`, front contract `A016C000 / F 202612`, realtime registered and execution disabled.
- Captured a bounded 10-second Production sample: 68 events (42 orderbook / 26 trade), strictly increasing unique AdapterSequence, no overflow and both required endpoints present.
- Production freshness audit found zero future/stale violations; trade latency was 0.074..0.876 sec and orderbook latency -0.026..0.980 sec within tolerance.
- Verified futures traded/quoted/OHLC price signs as direction prefixes: current-vs-difference direction 26/26, change-percent reconstruction 26/26, OHLC structure 26/26.
- Verified five-level orderbook absolute ask/bid structure 42/42; signed-native spread relation without direction-prefix conversion was 0/42.
- Promoted trade/orderbook Normalizers to v0.1.1, preserving native signed prices while adding canonical absolute futures prices for validated fields.
- Extended OpenAPI+ futures replay tool with explicit source-verification and continuity inputs; Production replay passed VERIFIED 68 / ACCEPT 68 with no unverified fields, semantic hash `c7aac88ee5d27eac7a2d0a157155780cab51f7c608c16228efabeab749dba49d`.
- Participant identity remains HOLD; theoretical/basis/index context remains native; no order/execution capability was enabled and auto-promotion remains disabled.
- Added `09_Validation/OPENAPI_FUTURES_PRODUCTION_DIRECT_RUNTIME_2026-09-28.md`.


## 2026-09-28 — Realtime 0B/0D Production DIRECT_RUNTIME promotion
- Reviewed the existing bounded Production realtime capture for `005930`: 23 0B trade events and 10 0D orderbook events, execution disabled throughout.
- Runtime audit had zero invalid/future/stale violations, both endpoints present, source-time/payload progression observed and no source-time regression.
- Verified 0B price direction semantics: FID10 direction matched FID11 23/23, reconstructed change percentage using absolute current price matched 23/23 within 0.01 percentage point, and absolute best ask/bid relation was valid 23/23.
- Verified 0D price direction semantics: absolute 10-level ask/bid ordering and level-1 spread were valid 10/10; signed-native ordering without conversion was valid 0/10.
- Cross-feed check matched 0B absolute best ask/bid to same-second 0D level-1 ask/bid exactly 23/23.
- Bumped Normalizers to `realtime-0B-0.1.1` and `realtime-0D-0.1.1`; native signed prices remain preserved and canonical prices use endpoint-specific `VERIFIED_DIRECTION_PREFIX` semantics.
- DIRECT_RUNTIME + CONTIGUOUS transport-scope replay PASS: VERIFIED 33 / ACCEPT 33 / no unverified fields; semantic hash `597c9fae0d6c4f889047b995574b666b45c3a53ea6e4bdfaf47c4217aa7b6f3d`.
- Explicit promotion review PASS for 0B/0D. `CONTIGUOUS` is restricted to transport/reconnect continuity; no provider sequence exists and provider-record completeness is not claimed.
- Focused 0B/0D Normalizer + DQ tests: 11 PASS. Full Gateway regression: 173 PASS.
- Execution/Orders remain DISABLED / NOT AUTHORIZED.


## 2026-09-28 — ka10063 Production DIRECT_RUNTIME promotion
- Re-ran ka10063 Production read-only validation with a broader ALL-market / FOREIGN / KRX / foreign_all profile and captured 800 rows; the earlier narrow KOSPI/FOREIGN profile had returned zero rows.
- Raw capture remained execution-disabled and persisted locally under ignored runtime_data; capture ID `1eeff620-7ac1-42a0-8040-47110196018c`, payload SHA-256 `3629a2a4afdcd34e6aa4781b5c695971eae4287a5c31257f623eae7af37e2d58`.
- Production data exposed additional field-specific `--N` forms. No global repair was added.
- Validated quantity identities 800/800 exactly and amount identities 800/800 within +/-1 native million-KRW unit, consistent with amount rounding.
- Verified ka10063 `cur_prc` as a directional sign prefix: sign matched `pred_pre` 800/800 and change-percent reconstruction using `abs(cur_prc)` matched all 800 rows within 0.01 percentage point.
- Bumped ka10063 Normalizer to v0.1.1; preserved native signed price and added canonical `current_price_krw=abs(cur_prc)` with endpoint-specific verified semantics.
- Normalizer deterministic replay PASS for 800 candidates; semantic hash `114e4863bef40664e174076016e6d8bd514a2833dbd358f80e7edb4cc008f20c`.
- DQ replay with `source_verification=DIRECT_RUNTIME` PASS: VERIFIED 800 / ACCEPT 800 / no unverified fields; semantic hash `f45cd9d18489e42f373f84d6760f57e2e120f02589b2b740c47bc75cdef78e09`.
- Explicit promotion review PASS: ka10063 semantic verification promoted to DIRECT_RUNTIME. This does not guarantee non-zero rows for every selector combination and does not enable the default endpoint registry.
- Focused ka10063 tests: 12 PASS. Full Gateway regression after semantic update: 173 PASS.
- Execution/Orders remain DISABLED / NOT AUTHORIZED.


## 2026-09-28 — Phase 7 market-time evidence + OpenAPI+ STA runtime fix
- Captured a valid ka90005 production market-time series with freshness/progression observed; promotion remains explicit-review only.
- Captured a successful ka10063 production read-only response with row_count=0; row-level runtime semantics remain inconclusive.
- Captured bounded production realtime 0B/0D evidence with both endpoints present, progression observed, no future/stale/source-time-regression violations and no automatic promotion.
- Reinstalled and updated official Kiwoom OpenAPI+ components after resolving the missing dependency / OCX update-lock sequence; 32-bit COM creation passed after update.
- Root-caused Gateway OpenAPI+ login failure to the async entrypoint breaking the STA ActiveX login path; changed the Windows Adapter entrypoint to synchronous `[STAThread] Main` while preserving the localhost read-only bridge.
- Added Adapter self-test coverage for `entrypoint_sta=true`; execution remains disabled and localhost-only.
- OpenAPI+ DEMO login reached READY, discovered `A016C000 / F 202612`, registered realtime successfully and captured 76 bounded events (47 orderbook, 29 trade) with strictly increasing unique AdapterSequence and no overflow.
- Persisted OpenAPI+ DEMO Raw NDJSON segments under ignored `runtime_data/validation` and replayed them through the existing Normalizer/DQ tool: 76 records PASS with PARTIAL quality as expected before Production DIRECT_RUNTIME semantics are promoted.
- win-x86 publish PASS, Adapter self-test PASS, full Python regression 170 PASS.
- Production OpenAPI+ OCX runtime remains pending; DEMO evidence must not be used for Production DIRECT_RUNTIME promotion.


## 2026-09-24 — Phase 7 DIRECT_RUNTIME preflight runner
- Added a single local preflight command for the upcoming bounded market-time validation sequence.
- Preflight reports credential presence without emitting secret values, required validation tools, Git cleanliness, OpenAPI+ executable/self-test state and Seoul market clock window.
- Safety output is fixed to read_only=true, execution_enabled=false and production_request_performed=false.
- Added deterministic credential, clock-window and no-execution boundary tests: 3 PASS.
- Full Gateway regression: 170 PASS.
- No production market-data request was executed and DIRECT_RUNTIME was not promoted.

## 2026-09-24 — ka10063 production validation preflight fix
- Fixed the ka10063 production read-only capture tool to construct BaseRestCollector with PRODUCTION_BASE_URL instead of an invalid MOCK_BASE_URL reference.
- Added regression coverage that locks the production base URL and read-only acknowledgement/execution boundary.
- Focused validation-tool regression: 2 PASS.
- Full Gateway regression: 167 PASS.
- No production request was executed; ka10063 DIRECT_RUNTIME remains pending a valid market-time sample.

## 2026-09-24 — Documentation state synchronization after Shadow Runtime Batch 2
- Updated README to reflect the implemented read-only Gateway, Snapshot/Feature, Consumer API and Shadow Runtime state.
- Updated Roadmap so Phase 0-6 implementation status matches the repository and Phase 7 is the active validation phase.
- Updated VERSION_STATUS architecture state from INITIAL to IMPLEMENTED v0.1 / PRE-FREEZE and made the active DIRECT_RUNTIME gate explicit.
- Preserved Execution/Orders as DISABLED / NOT AUTHORIZED.
- No strategy logic, broker order capability or runtime promotion was introduced by this documentation-only change.

## 2026-09-24 — Paper / Shadow Runtime Batch 2 end-to-end pass
- Gateway Master Process focused tests passed: 4/4.
- Full Gateway Python regression passed: 165/165.
- AI Market Master Gateway adapter focused tests passed: 2/2.
- AI Trading Master Gateway adapter focused tests passed: 2/2 after fixing its test import path.
- Actual Gateway -> AI Market Master adapter invocation completed with ENGINE_INPUT_READY and SHADOW_AUDIT_PASS.
- Actual Gateway -> AI Trading Master adapter invocation completed with ENGINE_INPUT_READY and SHADOW_AUDIT_PASS.
- HOLD inputs returned DATA_BLOCKED from both Master adapters.
- Both adapters kept master_execution_performed=false and execution_enabled=false; no strategy/trade decision was fabricated.

## 2026-09-24 — Paper / Shadow Runtime Batch 2 Master Process Adapter
- Added strict Gateway Master Process Request/Response contracts for AI Market Master and AI Trading Master.
- Added safe local subprocess invocation using shell=false, explicit argv, timeout and bounded stdout/stderr.
- Child environment is allowlisted; Kiwoom/API secrets are not inherited.
- Successful Master adapter responses are bound to the locked Consumer Bundle hash and appended as MASTER_DECISION.
- Adapter failures do not create a fake Master decision.
- Current operation is SHADOW_CONTEXT_GATE only; it proves data/process integration and does not claim full Master engine execution.
- Added one-shot validation CLI and focused process/security tests.
- Execution/order capability remains disabled.

## 2026-09-24 — Paper / Shadow Runtime Batch 1 regression and smoke pass
- Shadow Runtime focused unit/integration tests passed: 7/7.
- Full Python repository regression passed: 161/161.
- Bundle capture and audit CLI import/help paths passed.
- Local synthetic smoke run recorded one BUNDLE_LOCK and one MASTER_DECISION and passed hash-chain audit.
- Smoke audit confirmed execution_enabled=false and execution_attempt_count=0.
- Runtime artifacts remained under Git-ignored runtime_data/.
- No broker order endpoint, account API or execution capability was introduced.

## 2026-09-24 — Paper / Shadow Runtime Batch 1
- Added immutable Consumer Bundle snapshot locking with deterministic SHA-256.
- Added append-only Shadow run NDJSON with chained per-record SHA-256 integrity.
- Added external AI Market Master / AI Trading Master decision logging that must reference an earlier locked Bundle.
- Added hard no-execution fields and sensitive-key rejection for decision payloads.
- Added localhost-only bounded Consumer Bundle WebSocket capture client and CLI.
- Added offline Shadow run audit verifying sequence, hash chain, Bundle hashes, decision references and execution boundary.
- No strategy logic, order endpoint, broker action or account data was added.
- Added focused unit/integration tests; regression pending.

## 2026-09-24 — Sector Snapshot Batch 1 regression pass
- Sector Collector / Normalizer / DQ / Runtime / API focused tests passed: 7/7.
- Full Python repository regression passed: 154/154.
- Sector Snapshot capability remains AVAILABLE_DEGRADED pending direct current-market runtime validation.
- Parent Market Snapshot updates correctly rebuild existing sector relative-strength values.
- Relative strength remains RESEARCH descriptive data; no sector ranking or trading signal was introduced.
- One external Starlette TestClient deprecation warning was observed; no Gateway test failed.

## 2026-09-24 — Sector Snapshot Batch 1
- Extended ka20001 to emit SECTOR_INDEX for non-aggregate industry codes while preserving MARKET_INDEX_BREADTH for 001/101.
- Reused existing ka10051 SECTOR_INVESTOR_FLOW rows; no synthetic market aggregation.
- Added Sector Snapshot with index, sector breadth, investor flow and market-relative strength.
- Relative strength is descriptive RESEARCH data only and is refreshed when the parent Market Snapshot changes.
- Added Sector Consumer API, bundle/WebSocket compatibility and AVAILABLE_DEGRADED capability.
- Extended Consumer Bundle asset schema to include market and sector.
- Added focused Collector/Normalizer/DQ/Runtime/API tests; regression pending.

## 2026-09-24 — Market Snapshot Batch 2 regression pass
- ka20001 demo response shape verified for both KOSPI and KOSDAQ primary index/breadth.
- ka10051 demo aggregate rows verified as 001 종합(KOSPI) and 101 종합(KOSDAQ).
- Focused Batch 2 Collector/Normalizer/DQ/Composite Market Snapshot tests passed: 7/7.
- Full Python repository regression passed: 147/147.
- Updated prior Market Snapshot/Consumer capability regressions to the intentional Batch 2 contract.
- Source verification remains SPEC_VERIFIED/PARTIAL; DIRECT_RUNTIME was not promoted.

## 2026-09-24 — Market Snapshot Batch 2
- Verified ka20001 official request/response contract and demo payloads for KOSPI/KOSDAQ primary index and breadth.
- Verified ka10051 aggregate rows 001 종합(KOSPI) / 101 종합(KOSDAQ) and sector investor-flow contract.
- Added read-only disabled-by-default collector request builders and endpoint registry entries for ka20001/ka10051.
- Added ka20001 MARKET_INDEX_BREADTH Normalizer and DQ.
- Added ka10051 MARKET_INVESTOR_FLOW / SECTOR_INVESTOR_FLOW Normalizer and market DQ.
- Amount mode converts official CLI-spec 억원 to KRW x100,000,000; quantity mode converts 1000주 to SHARE x1000.
- Refactored Market Snapshot into a three-component composite: program flow + index/breadth + aggregate investor flow.
- Direct runtime promotion remains pending.

## 2026-09-24 — Market Snapshot Batch 1 regression pass
- Market Snapshot builder/runtime/API focused tests passed: 7/7.
- Full Python repository regression passed: 140/140.
- Updated prior Consumer API capability regression to reflect the intentional market_snapshot AVAILABLE_DEGRADED state.
- Breadth, aggregate investor flow and primary KOSPI/KOSDAQ index remain explicitly PENDING.
- No synthetic market-wide flow was created from ka10063 stock rows.

## 2026-09-24 — Market Snapshot Batch 1
- Added market-wide snapshot builder using verified ka90005 PROGRAM_FLOW only.
- Added KOSPI200 as an explicitly labeled reference index for KOSPI; it is not mislabeled as the KOSPI primary index.
- Market breadth, primary KOSPI/KOSDAQ index and aggregate investor flow remain explicit MISSING/PENDING.
- ka10063 stock-level investor rows are not aggregated into synthetic market-wide participant flow.
- Added market Consumer Runtime path, market snapshot REST endpoint, market bundle/WebSocket support and degraded readiness.
- Market event ordering uses source_time because multiple ka90005 rows share one store_sequence.
- Added focused builder/runtime/API tests; regression pending.

## 2026-09-24 — Consumer API Batch 2 / Master Contract regression pass
- Readiness / Bundle Runtime / API focused tests passed: 9/9.
- Full Python repository regression passed: 133/133.
- Consumer API runner import/help path passed.
- Localhost smoke test passed on 127.0.0.1:18767.
- /health remained read_only=true / execution_enabled=false.
- /v1/capabilities reported consumer_bundle AVAILABLE while market_snapshot and sector_snapshot remained explicitly PENDING.
- One external Starlette TestClient deprecation warning was observed; no Gateway test failed.

## 2026-09-24 — Consumer API Batch 2 and Master Integration Contract
- Added unified Consumer Bundle with snapshot, research features, latest quality, data readiness, generation and hard constraints.
- Added READY / DEGRADED / HOLD data-readiness evaluator; states explicitly describe data usability, not trading actions.
- Added generation vs snapshot_generation so DQ-only deterioration is visible without overwriting the last good snapshot.
- Added bundle WebSocket that broadcasts BLOCK/DEGRADED quality changes immediately.
- Added machine-readable capabilities endpoint; full market/sector snapshot support is honestly marked PENDING.
- Added Master Integration Contract for AI Market Master / AI Trading Master without broker-native TR/FID dependency.
- Added focused readiness/runtime/API tests; regression pending.

## 2026-09-24 — Consumer API Batch 1 regression and smoke pass
- Consumer Hub / Runtime / API focused tests passed: 6/6.
- Full Python repository regression passed: 124/124.
- Consumer API runner import/help path passed.
- Localhost Uvicorn smoke test passed on 127.0.0.1:18766.
- GET /health returned READY_NO_DATA with read_only=true, execution_enabled=false and raw_market_stream_exposed=false.
- Self-contained win-x86 OpenAPI+ Adapter publish and self-test remained PASS.
- One external Starlette TestClient deprecation warning was observed; no Gateway test failed.

## 2026-09-24 — Consumer API Batch 1
- Added localhost-oriented read-only FastAPI Consumer API for stock snapshots, futures context, research features and data-quality state.
- Added compact snapshot WebSocket channels; Raw ticks/orderbooks and Kiwoom-native TR/FIDs are not exposed.
- Added bounded one-item per-subscriber queues so slow consumers retain only the newest pending snapshot.
- Added ConsumerRuntime that records BLOCK quality state without allowing blocked events to replace the last usable snapshot.
- Added localhost-only API runner; no order or execution endpoint exists.
- Added focused API/runtime/hub tests; regression pending.

## 2026-09-24 — Snapshot / Feature Engine Batch 1 regression pass
- Finalizer / Latest State / Feature / Snapshot focused tests passed: 9/9.
- Full Python repository regression passed: 118/118.
- Self-contained win-x86 OpenAPI+ Adapter publish and structural self-test remained PASS.
- Research microstructure features remain unpromoted; actual market-time validation is pending.
- Participant identity remains HOLD and no strategy/signal logic was introduced.

## 2026-09-24 — Snapshot / Feature Engine Batch 1
- Added deterministic Final Common Event finalizer after Normalizer + DQ.
- Added monotonic Latest Event State keyed by event type and symbol.
- Added research microstructure feature engine: since-reset trade imbalance, level-1 sequential OFI, top-book imbalance, microprice, sequential OI delta and descriptive position-flow state.
- Sequential feature baselines reset on GAP_DETECTED / RESET_REQUIRED.
- Price-dependent features remain null until price-sign semantics are verified; no global abs is used before verification.
- Added consumer-safe Stock Snapshot and Futures Context builders.
- Participant identity remains HOLD and is never inferred from microstructure.
- Extended stock/futures snapshot schemas with component data-quality metadata.
- Added focused unit tests; regression pending.

## 2026-09-24 — OpenAPI+ futures Normalizer/DQ regression pass
- OpenAPI+ futures shared segment / Normalizer / Data Quality focused tests passed: 8/8.
- Full Python repository regression passed: 109/109.
- Offline replay CLI import/help path passed.
- Self-contained win-x86 Adapter publish and structural self-test remained PASS.
- Actual market-time OCX realtime validation remains pending; DIRECT_RUNTIME is not promoted.

## 2026-09-24 — OpenAPI+ futures Raw segment + Normalizer + DQ v0.1
- Generalized realtime NDJSON segment persistence to support OpenAPI+ futures trade/orderbook endpoints in addition to 0B/0D.
- raw_segment catalog now preserves the actual source/source_channel instead of hard-coding KIWOOM_REST.
- Added FUTURES_TRADE_PRINT Normalizer with FID15 field-specific BUY/SELL mapping, OI context, basis context and native price-sign preservation.
- Added five-level FUTURES_ORDERBOOK_SNAPSHOT Normalizer preserving native level order, quantities, deltas and order counts.
- Added OCX_REALTIME-aware Data Quality evaluators with futures live freshness profiles.
- Participant identity remains HOLD and is never reconstructed from microstructure.
- Added deterministic offline segment replay and focused tests.

## 2026-09-24 — OpenAPI+ Windows Adapter Batch 3 regression pass
- Self-contained x86 Adapter publish and structural self-test passed.
- Futures realtime bounded event-buffer self-test passed.
- Python localhost client, OpenAPI Raw builder, ordered collector and overflow continuity tests passed: 5/5.
- Full repository regression passed: 101/101.
- Batch 1-3 now form a stable offline checkpoint before actual market-time OCX realtime validation.

## 2026-09-24 — OpenAPI+ Windows Adapter Batch 3 Core bridge
- Added bounded 4096-event C# realtime buffer with ordered after_sequence retrieval.
- Added overflow detection so Core can force RESET_REQUIRED when it falls behind.
- Added localhost-only Python OpenApiWindowsClient.
- Added OpenAPI futures Raw capture builder preserving native FID strings and AdapterSequence.
- Added Python OpenApiFuturesCollector that advances sequence only after Raw persistence succeeds.
- Added focused offline tests for client safety, Raw construction, ordered persistence, and overflow continuity.

## 2026-09-24 — OpenAPI+ Windows Adapter Batch 2 regression pass
- Self-contained win-x86 publish passed.
- Adapter structural self-test passed.
- Futures FID registry and native realtime extractor self-tests passed.
- Execution remained disabled and localhost-only boundary remained enforced.
- Python full regression remained 96/96 PASS.
- Actual market-time OCX realtime validation remains pending.

## 2026-09-24 — OpenAPI+ Windows Adapter Batch 2 futures realtime
- Added verified KOSPI200 futures trade/orderbook FID registries.
- Added SetRealReg registration after explicit login and front-contract discovery.
- Added OnReceiveRealData + GetCommRealData native-string extraction.
- Added separate FUTURES_TRADE_RAW and FUTURES_ORDERBOOK_RAW event models and latest-event cache.
- Added GET /futures/realtime/latest to the localhost read-only bridge.
- Adapter performs no canonical conversion, OFI/CVD calculation, participant inference, or execution.
- Expanded safe self-test to validate FID registry and extractor without instantiating OCX.

## 2026-09-24 — OpenAPI+ Windows Adapter Batch 1 validation pass
- Release x86 build passed with zero errors and zero warnings.
- Framework-dependent self-test could not run because x86 .NET 6 runtime is not installed; this was an environment/runtime issue, not a code failure.
- Self-contained win-x86 publish succeeded and the structural self-test passed.
- Adapter deployment is now fixed to self-contained win-x86 so no separate x86 .NET 6 runtime is required.
- Added .NET build-output ignore rules and ignored the local %ProgramData% artifact directory.
- Python full regression remained 96/96 PASS.

## 2026-09-24 — OpenAPI+ Windows Adapter Batch 1
- Revalidated the existing local research environment: .NET 6.0.417 / WinForms / KHOpenApi.NET 1.5.8 builds successfully with zero errors.
- Added isolated Windows x86 OpenAPI+ Adapter project under 05_Adapters.
- Added localhost-only read-only health/status/front-futures bridge.
- Adapter options reject non-local bind addresses in v0.1.
- Execution/orders are structurally disabled and no account identifiers are exposed.
- Added safe self-test mode that does not instantiate the OCX.
- Login is explicit via --login; front contract uses GetFutureCodeByIndex(0).
- Futures realtime SetRealReg/OnReceiveRealData/GetCommRealData integration remains Batch 2.

## 2026-09-24 — realtime 0B/0D Normalizer and DQ regression pass
- Focused 0B/0D Normalizer/Data Quality tests passed: 11/11.
- Full repository regression passed: 96/96.
- Offline realtime Normalizer+DQ replay CLI import/help path was verified.
- No market-time WebSocket capture was executed in this checkpoint.
- Remaining gate is direct runtime validation of price-sign semantics, freshness and continuity.

## 2026-09-24 — realtime 0B/0D Normalizer and Data Quality v0.1
- Added deterministic 0B TRADE_PRINT Normalizer using official FID20/10/15/13/14 semantics.
- FID15 is converted field-specifically into BUY/SELL side plus absolute trade size while preserving signed quantity.
- Added deterministic 0D ORDERBOOK_SNAPSHOT Normalizer for native 10-level depth without re-sorting.
- Preserved native signed price values and kept price-sign semantics pending direct runtime; no global abs() repair is used.
- Added source-time derivation from FID20/21 plus received-at Seoul trading date.
- Added LIVE_TRADE and LIVE_ORDERBOOK Data Quality evaluators with delivery-latency freshness and continuity gating.
- Added offline NDJSON Normalizer+DQ replay tool and focused tests.
- Local regression remains pending for this commit.

## 2026-09-24 — realtime runtime validation local regression pass
- Focused 0B/0D runtime-validation tests passed: 13/13.
- Full repository regression passed: 85/85.
- Demo, production read-only, and offline audit CLI help/import paths were verified locally.
- No live WebSocket market-data capture was executed in this checkpoint.
- Next gate is bounded market-time WebSocket runtime validation.

## 2026-09-24 — realtime 0B/0D bounded runtime validation tools
- Added bounded demo and production read-only WebSocket validation wrappers for 0B/0D.
- Added offline realtime audit for source-time freshness, progression, missing endpoints and time regressions.
- PASS is only a DIRECT_RUNTIME candidate; automatic promotion is permanently disabled.
- Fixed realtime trading-date partitioning to explicit Asia/Seoul instead of host-local timezone.
- Realtime runner now counts REAL frames only; REG/control frames do not consume the bounded REAL-frame budget.
- Added raw_segment session listing and focused tests for audit bounds, control-frame counting and Seoul date partitioning.
- Local regression remains pending because the authorized Remote Desktop device was offline at implementation time.

## 2026-09-24 — realtime 0B/0D Batch 3 regression pass
- Segment catalog/rotation and reconnect/resubscribe focused tests passed: 3/3.
- Full repository regression passed: 75/75.
- Realtime Batch 3 is now the stable offline checkpoint before bounded WebSocket runtime validation.

## 2026-09-24 — realtime 0B/0D collector Batch 3
- Added SQLite raw_segment catalog create/progress/close operations.
- Added realtime segment storage writer with gateway-global store_sequence and event-count rotation.
- Closed segments record size and SHA-256.
- Added reconnect/resubscribe runner with explicit RESET_REQUIRED continuity after transport reconnect.
- Extended fake realtime transport with deterministic error injection.
- Added offline integration-style tests for segment rotation/catalog and reconnect recovery.

## 2026-09-24 — realtime 0B/0D collector Batch 2
- Added Kiwoom realtime WebSocket transport with LOGIN acknowledgement, PING echo, timeout and raw-wire preservation.
- Added `websockets>=13` runtime dependency.
- Added append-only NDJSON realtime segment writer preserving store_sequence and Raw lineage.
- Added deterministic offline tests for WebSocket protocol behavior and segment persistence.
- SQLite segment catalog, rotation/recovery, and reconnect/resubscribe orchestration remain Batch 3.

## 2026-09-24 — realtime package circular-import fix
- Full regression exposed a package-initialization cycle between realtime Raw builder and collector base.
- Removed eager imports from `collectors/realtime/__init__.py`.
- Concrete realtime components must be imported from their explicit modules, keeping package initialization side-effect free.

## 2026-09-24 — realtime 0B/0D collector Batch 1 core
- Re-verified official Kiwoom realtime WebSocket contract for 0B and 0D.
- Added deny-by-default realtime endpoint registry, REG/REMOVE packet builders, subscription/frame models, and connection continuity tracker.
- Added Raw-first REAL-entry capture builder using STRUCTURED_NATIVE fidelity with optional full-frame SHA-256 lineage.
- Added BaseRealtimeCollector for filtering/splitting REAL data entries without strategy interpretation.
- Added deterministic fake realtime transport and unit tests.
- Gap policy remains transport/heartbeat based only; source-sequence gaps are never invented.
- Network WebSocket runtime and NDJSON segment storage remain subsequent batches.

## 2026-09-24 — ka10063 capture and replay validation tools
- Added one-shot demo Raw capture tool for ka10063.
- Added separate production read-only capture tool with explicit acknowledgement and execution disabled.
- Added deterministic Normalizer replay and Data Quality replay tools.
- Added ka10063 validation-pipeline documentation.
- No ka10063 network capture was executed in this checkpoint; runtime sample remains pending.

## 2026-09-24 — ka10063 Normalizer and Data Quality v0.1
- Re-verified ka10063 against Kiwoom's authoritative API specification before implementation.
- Confirmed participant codes, amount unit (million KRW), quantity unit (one share), and absence of a response source timestamp.
- Added deterministic `ka10063-0.1.0` STOCK_INVESTOR_FLOW Normalizer.
- Participant identity is taken only from request context.
- Amount fields convert million KRW -> KRW; quantities remain canonical SHARE.
- Source time remains null/MISSING because ka10063 does not provide one.
- Current-price sign semantics are intentionally left pending direct runtime validation; no `abs()` repair is applied.
- Added ka10063 Data Quality evaluator and focused unit tests.
- Direct runtime capture/replay remains the next validation gate.

## 2026-09-24 — ka90005 production series runner regression pass
- Verified runner CLI help without making a network request.
- Production series runner unit tests passed: 9/9.
- Full repository regression passed: 50/50.
- Local working tree remained clean.
- This checkpoint is ready for the next valid KRX market-time production series run.

## 2026-09-24 — ka90005 bounded production capture-series runner
- Added a bounded production read-only series runner that delegates every request to the existing hardened ka90005 production capture tool.
- Series defaults to 6 captures at 10-second intervals and enforces count 2..20 and interval 5..300 seconds.
- The runner invokes the offline freshness audit automatically after capture completion.
- Secrets remain environment-only and are never printed or written to the manifest.
- The runner never auto-promotes DIRECT_RUNTIME.
- Added unit tests for schedule bounds and an operator guide for the next valid market-time run.

## 2026-09-24 — ka90005 freshness audit executed
- Ran the new offline production freshness audit against both stored production captures.
- Audit result: `FRESHNESS_AUDIT_FAIL_FUTURE_SOURCE_TIME`.
- Future-source lead was approximately 13,345 seconds and 13,253 seconds for the two captures.
- No payload/source-time progression was observed across the 92.044-second receive span.
- `direct_runtime_eligible=false` was confirmed.
- Full regression remained green at 41 tests.
- This is an expected safety-gate failure; current production samples are rejected for DIRECT_RUNTIME evidence.

## 2026-09-24 — ka90005 production freshness sample rejected
- Added offline production freshness/continuity audit tooling.
- Existing production captures were received around 16:22-16:24 KST but contained same-date `cntr_tm` values from 18:26 through 20:05 KST.
- Future source times make the current production sample ineligible as market-time freshness evidence.
- Byte-identical payloads across the two captures are recorded but are not alone treated as a failure.
- DIRECT_RUNTIME remains not promoted; next gate is a new valid market-time capture series.
- No network request or execution/order action is performed by the audit tool.

## 2026-09-24 — ka90005 v0.2.0 frozen regression pass
- Confirmed Data Quality replay with no unverified unit fields.
- Replayed `ka90005-demo-2026-09-24-v0.2.0` and passed all frozen checks.
- Failed checks: none.
- Canonical amount, quantity, KOSPI200 semantics are now frozen and deterministic.
- Remaining DIRECT_RUNTIME gate is actual market freshness/continuity validation only.

## 2026-09-24 — ka90005 Normalizer v0.2.0 replay and freeze candidate
- Full project regression passed locally: 41 tests.
- Normalizer v0.2.0 replay passed for 100 candidates with semantic hash `79e51a44ffed785489d33234929013522c2ca6dcf08ff674a700cf4e46c8ac74`.
- Data Quality replay passed with semantic hash `07ff16a353c387f591eaaa21b0848d431b2c7a010f4d10267f701ddffcb44f46`.
- Unit fields are fully verified; DQ remains PARTIAL/DEGRADED only because source verification is still PENDING_DIRECT_RUNTIME.
- Fixed DQ replay summary to derive unverified fields from the evaluator instead of hard-coding amount/quantity.
- Added expected-output freeze candidate `ka90005-demo-2026-09-24-v0.2.0`.
- Added `*.egg-info/` to .gitignore for editable-install build artifacts.

## 2026-09-24 — ka90005 official field units verified and canonicalized
- Extracted the authoritative ka90005 entry from Kiwoom's official `kiwoom/_data/kiwoom_api_spec.json`.
- Official response metadata states amount fields are in million KRW and `*_qty` fields are in 1000 shares.
- Production `amt_qty_tp=1` and `2` responses are byte-identical, so selector-dependent interpretation is retired.
- Bumped Normalizer to `ka90005-0.2.0`.
- Canonical conversion now follows the Gateway contract: million KRW x 1,000,000 -> KRW; 1000 shares x 1,000 -> SHARE; KOSPI200 native / 100 -> INDEX_POINT.
- Raw remains immutable and provider net fields remain unrecomputed.
- Amount/quantity unit uncertainty is closed; DIRECT_RUNTIME still requires actual market-data freshness/continuity validation.

## 2026-09-24 — ka90005 production selector-insensitive behavior confirmed
- Successfully captured production read-only ka90005 with `amt_qty_tp=2`.
- Quantity capture ID: `38f315b6-9ce2-49fc-b376-5bffb96a04af`.
- Production quantity payload SHA-256 and size were exactly identical to production amount mode and the demo payload.
- This confirms that `amt_qty_tp` cannot be used as a runtime unit discriminator for the observed ka90005 production response.
- Unit verification is redirected to field-level semantics and authoritative field-unit evidence.

## 2026-09-24 — ka90005 production read-only amount capture pass
- Successfully captured ka90005 from the production REST endpoint with read-only execution boundary enforced.
- Production capture ID: `c3d3d422-0d97-4b70-b6fc-38575aafed8c`.
- Request selector was `amt_qty_tp=1`.
- Raw payload SHA-256 was `d7dacee507cb3bf294bcd41647da7e1960879406ffeb3b6fc9a5854c5df5d277`, size 48,589 bytes, 100 rows.
- The production amount payload is byte-identical to the demo amount payload.
- Production connectivity is verified; selector-dependent unit behavior still requires production quantity-mode crosscheck.

## 2026-09-24 — add ka90005 production read-only unit validation tool
- Added a production-only ka90005 capture tool for the final amount/quantity unit verification gate.
- The tool permits only ka90005, requires read-only endpoint metadata, permanently disables execution, and requires an explicit acknowledgement flag.
- Production credentials are read from `KIWOOM_APP_KEY` / `KIWOOM_APP_SECRET`; no secret or token is printed or stored in request context.
- Demo and production validation tools remain physically separate.

## 2026-09-24 — ka90005 v0.1.1 frozen regression pass
- Replayed frozen reference `ka90005-demo-2026-09-24-v0.1.1`.
- All regression checks passed: capture ID, Raw SHA-256, payload size, Raw semantic hash, row count, Normalizer semantic hash, candidate count, candidate-ID uniqueness, and Data Quality semantic hash.
- No failed checks were reported.
- Demo selector crosscheck remains classified as MOCK_LIMITATION_CONFIRMED.
- ka90005 demo validation pipeline is now COMPLETE.
- DIRECT_RUNTIME remains withheld only for non-demo read-only amount/quantity unit verification and final promotion review.

## 2026-09-24 — ka90005 Data Quality replay pass on Normalizer v0.1.1
- Confirmed Data Quality replay PASS for all 100 candidates after KOSPI200 canonical conversion.
- Recorded DQ semantic hash `4603fe3286e9c2133be8e1842e0040f9f73a770c5a816e5c7e92642a260f65f5`.
- Quality remained PARTIAL/DEGRADED for all candidates because amount/quantity unit scales remain pending non-demo verification.
- KOSPI200 is no longer an unverified unit field.
- Created expected-output freeze `ka90005-demo-2026-09-24-v0.1.1`.
- Preserved the older v0.1 freeze as historical regression evidence.
- Updated DQ replay output to name remaining unverified unit fields explicitly.

## 2026-09-24 — ka90005 Normalizer v0.1.1 replay pass
- Confirmed Normalizer v0.1.1 replay PASS for all 100 PROGRAM_FLOW candidates.
- Recorded new semantic hash `0f249e020d35686035c477174e76c44c57593d1fad92cd0f866ccc36b1e7a6eb`.
- Candidate IDs remained unique and deterministic.
- Updated replay summary text to reflect verified KOSPI200 native / 100 conversion while preserving amount/quantity native scales.
- Next gate is refreshed Data Quality replay against Normalizer v0.1.1.

## 2026-09-24 — ka90005 KOSPI200 scale directly cross-verified
- Queried independent Kiwoom ka20001 KOSPI200 sector current price in demo mode and received `+1126.12`.
- The ka90005 Raw capture reported `kospi200=+112612`.
- Verified canonical conversion rule: ka90005 native KOSPI200 / 100 = INDEX_POINT.
- Bumped ka90005 Normalizer to v0.1.1.
- Normalizer now preserves `kospi200_native` and emits `kospi200_index_point`.
- Amount/quantity native scales remain unconverted pending non-demo verification because mock selector modes were byte-identical.
- Existing frozen v0.1 output remains historical; Normalizer/Data Quality replay must be refreshed before a new freeze.

## 2026-09-24 — ka90005 selector-mode crosscheck complete
- Compared the stored amount-mode (`amt_qty_tp=1`) and quantity-mode (`amt_qty_tp=2`) Gateway demo captures offline.
- Both captures contained 100 rows with 100 common timestamps.
- Every compared field matched 100/100, including all program amount fields, quantity fields, KOSPI200 and basis.
- This confirms the demo/mock provider payload is selector-insensitive for this endpoint/sample.
- Official selector semantics remain SPEC_VERIFIED only; demo runtime cannot provide independent unit confirmation.
- Remaining promotion blockers are non-demo runtime unit verification and KOSPI200 scale verification.

## 2026-09-24 — ka90005 quantity-mode demo capture inconclusive for unit verification
- Captured ka90005 with `amt_qty_tp=2` through the Gateway demo path.
- Quantity-mode capture ID: `5b1bc0a9-9b16-49cf-8134-eeb38a2e9e23`.
- Quantity-mode Raw payload SHA-256 and byte size were exactly identical to the earlier amount-mode capture: `d7dacee507cb3bf294bcd41647da7e1960879406ffeb3b6fc9a5854c5df5d277`, 48,589 bytes.
- Because the response body is byte-for-byte identical across `amt_qty_tp=1` and `amt_qty_tp=2`, the demo/mock runtime cannot independently validate selector-dependent response units.
- Official selector semantics remain SPEC_VERIFIED, but runtime unit promotion is withheld.
- DIRECT_RUNTIME remains NOT PROMOTED.

## 2026-09-24 — ka90005 frozen expected-output regression pass
- Replayed the frozen ka90005 demo capture through Raw, Normalizer and Data Quality paths.
- All frozen checks passed: capture ID, Raw SHA-256, payload size, Raw semantic hash, row count, Normalizer semantic hash, candidate count, candidate-ID uniqueness and Data Quality semantic hash.
- No failed checks were reported.
- The frozen reference remains `ka90005-demo-2026-09-24-v0.1`.
- Next gate is an amt_qty_tp=2 Gateway runtime capture and selector-mode crosscheck before DIRECT_RUNTIME review.

## 2026-09-24 — ka90005 Data Quality replay pass and expected-output freeze
- Confirmed Data Quality replay PASS for all 100 ka90005 candidates.
- Frozen DQ semantic hash `13c24326898bf21e26a415ff8f901d3f08cd53d54291d08dcfa3a2b74765e86e`.
- Expected result remains PARTIAL/DEGRADED for all 100 demo candidates while runtime source/unit verification is incomplete.
- Recorded 64 SOURCE_NET_RECONCILIATION_RESIDUAL warning anomalies without repair.
- Added immutable expected-output freeze manifest and offline regression checker.
- Recorded official Kiwoom selector semantics: amt_qty_tp=1 amount in million KRW, amt_qty_tp=2 quantity in thousand shares.
- Added amount-mode vs quantity-mode runtime comparison tool.
- DIRECT_RUNTIME remains withheld pending selector runtime crosscheck and KOSPI200 scale verification.

## 2026-09-24 — ka90005 Normalizer replay pass and Data Quality v0.1
- Confirmed ka90005 Normalizer replay PASS with 100 deterministic PROGRAM_FLOW candidates.
- Frozen Normalizer semantic hash `1789d7cb88250d1ce6b46ba33f9407aaa484535062e732b3b7076565de5560c9` as the current replay reference.
- Implemented ka90005 Data Quality evaluator.
- PENDING_DIRECT_RUNTIME and unverified native unit scales conservatively produce PARTIAL / DEGRADED.
- Demo source_time is excluded from wall-clock freshness evaluation.
- Buy/sell/net residuals are emitted as WARNING anomalies only and never repaired.
- Added deterministic offline Data Quality replay tool.
- DIRECT_RUNTIME remains withheld pending DQ replay, expected-output freeze, and direct native-unit verification.

## 2026-09-24 — ka90005 Raw replay pass and Normalizer v0.1
- Confirmed full offline Raw replay PASS for the stored 100-row ka90005 demo capture.
- Raw SHA-256, byte size, request context and canonical JSON semantic hash were reproducible.
- Characterized amount residuals: 45/300 non-zero, all absolute residual 1.
- Characterized quantity residuals: 19/200 non-zero, all absolute residual 1.
- Implemented ka90005 Normalizer v0.1 with field-specific double-sign parsing only for directly observed fields.
- Provider net values are preserved and never recomputed from buy/sell fields.
- Native amount/quantity/KOSPI200 scales remain unconverted until directly verified.
- Added deterministic candidate IDs and offline Normalizer replay tool.
- DIRECT_RUNTIME remains withheld until Normalizer replay and Data Quality replay pass.

## 2026-09-24 — ka90005 quantity residual policy correction
- Second offline replay exposed a provider quantity reconciliation residual: row 11 non-arbitrage quantity returned `--14059` while buy quantity minus sell quantity was `-14058`.
- Removed the incorrect assumption that quantity aggregates must reconcile exactly.
- Amount and quantity reconciliation are now both diagnostic residual analyses.
- Provider Raw net fields remain authoritative Source Truth; no arbitrary tolerance, repair, recomputation, or overwrite is applied.
- Non-zero residuals are reported with histogram and examples for semantic review.
- DIRECT_RUNTIME remains withheld pending Normalizer/Data Quality replay and regression validation.

## 2026-09-24 — ka90005 replay arithmetic policy correction
- First offline replay exposed a provider amount reconciliation residual: row 9 non-arbitrage amount returned `--751493` while buy minus sell was `-751494`.
- Confirmed the failure occurred after Raw byte-size/SHA validation, so it is not evidence of Raw corruption.
- Removed the incorrect assumption that all provider amount aggregates must reconcile exactly.
- Quantity net fields remain exact checks.
- Amount net fields now report residual histograms and examples without tolerance, repair, or recomputation.
- DIRECT_RUNTIME remains withheld pending residual characterization and Normalizer/Data Quality replay.

## 2026-09-24 — ka90005 Gateway demo Raw capture verified
- Confirmed successful ka90005 demo capture through the actual Gateway runtime path and SQLite persistence.
- Stored capture: 48,589 raw bytes, 100 rows, provider return_code=0.
- Recorded payload SHA-256 `d7dacee507cb3bf294bcd41647da7e1960879406ffeb3b6fc9a5854c5df5d277`.
- Reproduced the same three double-sign fields observed through kiwoomcli.
- Added offline Raw integrity/replay helpers and a local verifier tool.
- DIRECT_RUNTIME remains withheld until Raw replay plus Normalizer/Data Quality replay pass.

## 2026-09-24 — Windows timezone dependency fix
- Added `tzdata` as a Windows project dependency so Python `zoneinfo` can resolve `Asia/Seoul` on systems without an OS IANA timezone database.
- Refactored Kiwoom token parsing so missing/invalid token fields and missing timezone data are reported as distinct AuthError causes.
- Added a unit test for the missing-timezone-database error path.
- This fixes the local Python 3.13 Windows failure seen after successful Kiwoom token response retrieval.

## 2026-09-24 — ka90005 Gateway demo capture tool
- Added a one-shot ka90005 demo validation tool that runs through the actual Gateway TokenManager, httpx transport, BaseRestCollector, RawCaptureBuilder, StorageWriter, and SQLite path.
- Default endpoint registry remains disabled; the validation resolver permits only ka90005 in read-only demo validation.
- Reused local mock credential names `APP_KEY_MOCK` / `APP_SECRET_MOCK` without persisting or printing secrets.
- Added runtime_data and local environment files to .gitignore.
- The tool prints only a sanitized persistence/field summary and stores the full Raw response locally.

## 2026-09-24 — ka90005 CLI demo runtime payload validation
- Received a successful ka90005 demo REST response through `kiwoomcli` with `return_code=0`.
- Confirmed runtime response root `prm_trde_trnsn` and the documented row field family.
- Reproduced double-sign negative values in `ndiffpro_trde_netprps`, `ndiffpro_trde_netprps_qty`, and `all_netprps`.
- Arithmetic cross-check confirmed these values semantically represent ordinary negative net values.
- Did not add a global double-minus repair rule; Gateway Raw reproduction is still required.
- Demo response times were not treated as wall-clock freshness evidence.
- ka90005 remains disabled in the default Gateway registry and is not DIRECT_RUNTIME yet.

## 2026-09-24 — ka10063 local spec verification
- Compared local `kiwoomcli spec show ka10063` output against the Gateway registry.
- Confirmed POST `/api/dostk/mrkcond`.
- Confirmed required request fields: `mrkt_tp`, `amt_qty_tp`, `invsr`, `frgn_all`, `smtm_netprps_tp`, `stex_tp`.
- Confirmed response root `opmr_invsr_trde` and the documented response field family.
- Explicitly mapped native `prev_pot_netprps_qty` to canonical previous-net-buy quantity semantics.
- Promoted ka10063 endpoint metadata from `SPEC_MIRROR_VERIFIED` to `SPEC_VERIFIED`.
- Endpoint remains `enabled=false`; no live Kiwoom call is enabled yet.
- DIRECT_RUNTIME still requires actual Gateway Raw capture and replay validation.

## 2026-09-24 — ka90005 local spec verification
- Compared local `kiwoomcli spec show ka90005` output against the Gateway registry.
- Confirmed POST `/api/dostk/mrkcond`.
- Confirmed required request fields: `date`, `amt_qty_tp`, `mrkt_tp`, `min_tic_tp`, `stex_tp`.
- Confirmed response root `prm_trde_trnsn` and documented response field family.
- Promoted ka90005 endpoint metadata from `SPEC_MIRROR_VERIFIED` to `SPEC_VERIFIED`.
- Endpoint remains `enabled=false`; no live Kiwoom call is enabled yet.
- Recorded capture-observed `--N` double-sign source quirk without introducing a global repair rule.
- DIRECT_RUNTIME still requires actual Gateway Raw capture and replay validation.

## 2026-09-24 — v0.1 REST collector code batch 3 spec binding
- Implemented KiwoomTokenIssuer from the current official OAuth token contract.
- Added ka90005 and ka10063 typed request builders.
- Bound both source endpoints to /api/dostk/mrkcond from recent independent spec mirrors.
- Promoted endpoint metadata only to SPEC_MIRROR_VERIFIED; both endpoints remain disabled.
- Added endpoint-specific market/investor/request validation.
- Updated endpoint guard tests to verify known path plus disabled safety state.
- Full offline regression result: 27 passed.
- No live Kiwoom request was executed and no endpoint was promoted to DIRECT_RUNTIME.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 REST collector code batch 2
- Implemented concurrency-safe Token Manager and TokenIssuer abstraction.
- Implemented real async httpx transport while retaining Fake Transport compatibility.
- Implemented PendingRawCapture and Raw Capture Builder.
- Implemented SQLiteStore and central StorageWriter with explicit persistence acknowledgement.
- Implemented BaseRestCollector Raw-first pipeline.
- Added Raw-first SQLite integration test, malformed-body persistence test, storage-failure visibility test, token concurrency test, and httpx response-byte preservation test.
- Full offline regression result: 20 passed.
- ka90005/ka10063 remain disabled with PENDING_DIRECT_SPEC and null HTTP paths.
- No provider token body or endpoint path was guessed.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 REST collector code batch 1
- Implemented typed config loader/models and environment secret provider.
- Implemented Gateway error hierarchy.
- Implemented transport protocol/models and deterministic Fake REST Transport.
- Implemented raw-byte SHA-256 helper and allowlist request-context sanitizer.
- Implemented reserved-range store_sequence allocator.
- Implemented deny-by-default REST endpoint registry.
- Added foundational unit tests; isolated offline harness result: 13 passed.
- Kept ka90005/ka10063 disabled with null HTTP paths and PENDING_DIRECT_SPEC.
- No live Kiwoom request was executed and no endpoint was promoted to DIRECT_RUNTIME.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 Python implementation skeleton checkpoint
- Added root `pyproject.toml` with `04_Core/src` package discovery.
- Added Python package/test skeleton.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 local storage / replay checkpoint
- Added local storage/replay contracts, schemas and SQLite storage schema.
- Added store_sequence lineage and virtual-clock replay.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 normalizer / quality / schema checkpoint
- Added Normalizer, Data Quality and Schema Harmonization contracts.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 collector design checkpoint
- Added Collector, Schedule and Native Field Mapping contracts.
- Execution/order capability remains disabled.

## 2026-09-24 — v0.1 standalone bootstrap
- Created standalone AI-Kiwoom-Gateway repository.
- Execution/order capability remains disabled.