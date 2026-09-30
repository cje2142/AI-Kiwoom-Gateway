# AI-Kiwoom-Gateway Ops Foundation v0.1

Date: 2026-09-30
Status: CORE STABLE OPERATIONS READY / RETENTION POLICY PASS / RETENTION APPROVAL + VALIDATION ARCHIVE POLICY READY / REAL PC-REBOOT CONTINUITY PASS / LIVE CALLBACK GATE READY / OPENAPI CONTINUITY OBSERVER READY / REMOTE-SAFE SNAPSHOT + RUNBOOK READY / REMOTE TRANSPORT SECURITY POLICY READY / EXTERNAL EVENT EVIDENCE PENDING
Base Contract: AI-Kiwoom-Gateway read-only v0.1 FROZEN

## 1. Fixed Operating Decisions

Initial operations policy is fixed as follows:

- PC boot auto-start: DISABLED
- Gateway start: MANUAL
- OpenAPI+ Production login: MANUAL
- runtime_data retention: 7 DAYS
- Execution / Orders: DISABLED / NOT AUTHORIZED
- Credentials: never stored in repository or runtime logs
- Production REST APP KEY / SECRET: process-memory / local secure input only
- OpenAPI+ certificate password: user enters only in Kiwoom UI
- Frozen v0.1 Normalizer / Data Quality / Snapshot contract is not changed for ordinary Ops work
- Remote Desktop Commander efficiency target: reduce tool-call volume by about 20-30% versus the prior iterative workflow while preserving work speed, safety, and validation quality; batch compatible reads/edits/tests/status/audits, avoid duplicate reads and unnecessary intermediate polling, but never merge steps that require isolation for diagnosis or safety evidence

The purpose of this stage is to build the minimum operational layer required to run
Post-Freeze Hardening in a realistic environment.

## 2. Implementation Order

### Batch 1 — Ops Foundation Core

Build the minimum manual operations layer:

- start_gateway.ps1
- stop_gateway.ps1
- status_gateway.ps1
- PID / process-state management
- localhost health checks
- OpenAPI+ connection status
- Production vs DEMO verification
- front futures contract visibility
- realtime registration visibility
- REST / Consumer Runtime status checks
- mandatory ExecutionEnabled=false safety verification
- basic ops log directory
- 7-day runtime_data retention-policy skeleton

Batch 1 exit condition:

- manual start works
- manual stop works
- status shows all critical processes and safety state
- no order capability is enabled
- a short shadow run can be started and inspected safely

Batch 1 implementation result (2026-09-28):

- isolated 10_Ops/ layer added; frozen Normalizer / DQ / Snapshot code unchanged
- manual start / stop / status scripts implemented
- PID identity records and localhost health checks implemented
- OpenAPI+ Connected / ServerType / front future / realtime visibility implemented
- Consumer health and REST credential-presence status implemented without exposing secret values
- ExecutionEnabled=false is rechecked before Ops actions
- runtime_data retention fixed at 7 days; deletion remains disabled and dry-run only in Batch 1
- structural/no-login smoke: STOPPED -> WAITING_FOR_OPENAPI_LOGIN -> STOPPED PASS
- full regression: 190 PASS
- Production interactive login READY path: PASS
- repeated status: READY / Connected=true / ServerType=PRODUCTION
- front future: A016C000 / F 202612
- RealtimeRegistered=true
- Consumer READY_NO_DATA / read_only=true / execution_enabled=false
- validation boundary: last_realtime_at was empty; event receipt/age remains Batch 2 / Shadow Runtime scope

### Batch 2 — Health Monitor / Watchdog / Metrics

Add:

- process-down detection
- localhost endpoint failure detection
- OpenAPI+ disconnect detection
- last realtime event age
- consecutive REST error counts
- SQLite write-failure detection
- CPU / RAM usage
- runtime_data disk growth
- reconnect counters
- retry / backoff counters
- daily operational summary

Recovery policy must distinguish:

1. SAFE AUTO-RECOVERY
   - restart stateless/local helper processes
   - reconnect local health-monitor components

2. MANUAL CONFIRMATION REQUIRED
   - OpenAPI+ login / certificate interaction
   - ambiguous broker connection state
   - any condition that could affect execution safety

No automatic broker order path may be introduced.

Batch 2 core implementation result (2026-09-28):

- one-shot monitor + foreground Watchdog + daily summary implemented
- process-down and localhost endpoint failure detectors validated with controlled simulations
- OpenAPI disconnect/reconnect transition counters implemented
- last realtime event age collection implemented
- Adapter/Consumer CPU and RAM metrics implemented
- runtime_data / SQLite / NDJSON / Ops size and disk free-space metrics implemented
- observation metrics persisted as local gitignored NDJSON/state/report files
- automatic recovery remains disabled
- realtime stale alerts remain disabled; 60/180 second thresholds are provisional only
- REST HTTP/transport failure counters are now instrumented directly
- REST retry/backoff are explicit 0/0 under policy NONE_V0_1
- SQLite write failures and Raw storage-pipeline failures are instrumented directly
- provider logical errors inside HTTP 200 remain outside HTTP transport counters and stay in provider/raw validation scope
- Ops/observability focused validation PASS
- contract consistency: 4 PASS / full regression: 200 PASS
- validation: 09_Validation/OPS_FOUNDATION_BATCH2_CORE_2026-09-28.md
- runtime instrumentation validation: 09_Validation/OPS_FOUNDATION_BATCH2_RUNTIME_INSTRUMENTATION_2026-09-28.md

### Batch 3 — Shadow Runtime Harness

Use the Ops environment itself for Post-Freeze Hardening.

Run sequence:

1. 30-minute shadow run
2. 1-hour shadow run
3. 3-6 hour shadow run
4. full market-session shadow run
5. abnormal-stop / recovery test
6. next-day restart / recovery test

Batch 3 harness implementation result (2026-09-28):

- run-specific manifest / samples / summary evidence implemented
- Production mode requires READY + PRODUCTION + realtime registration
- SmokeMode is isolated from Production pass criteria
- exact OpenAPI+ realtime event deltas counted without persisting raw event payloads
- overflow / truncation detection implemented
- Consumer DQ observations sampled when rows are available; missing rows are never fabricated
- REST / SQLite / storage failure deltas, CPU/RAM and runtime_data growth included
- graceful vs incomplete/abnormal stop classification implemented
- Production start gate refusal while STOPPED: PASS
- no-login structural SmokeMode: SMOKE_PASS / GRACEFUL
- incomplete-run simulation: REVIEW_REQUIRED / RUN_NOT_COMPLETED
- Ops tests: 19 PASS / full regression: 207 PASS
- validation: 09_Validation/OPS_FOUNDATION_BATCH3_HARNESS_2026-09-28.md

Each run records at minimum:

- start / stop timestamps
- graceful vs abnormal stop
- source/event counts
- REST success/failure counts
- realtime disconnect/reconnect counts
- max/average latency where measurable
- DQ VERIFIED / PARTIAL / BLOCK counts
- CPU peak
- RAM peak
- SQLite growth
- runtime_data growth
- recovery actions
- final PASS / REVIEW_REQUIRED

## 3. Post-Freeze Hardening Goals

Hardening asks:

- Does the system remain stable for hours?
- Does data continue without silent gaps?
- Are reconnects visible and safely recovered?
- Do REST token refresh and retries behave correctly?
- Does SQLite remain healthy under continuous writes?
- Do logs and runtime_data grow predictably?
- Does the system transition correctly through pre-open / regular / close?
- Can it restart safely the next day?
- Is ExecutionEnabled=false continuously preserved?

Hardening should modify the Ops layer first.

Changes to frozen v0.1 contract semantics require compatibility/version review and
must not be made merely to solve an operational problem.

## 4. Storage / Log Policy

Initial policy:

- runtime_data retention: 7 days
- Raw/runtime evidence stays local and gitignored
- GitHub stores only code, schemas, sanitized validation summaries and compact logs
- no APP KEY / SECRET / token / certificate password in Git or logs

Retention cleanup must initially be conservative:

- dry-run/list mode first
- delete only files older than the configured retention boundary
- never delete current active-session files
- produce a cleanup summary

## 5. Initial Startup Model

Initial operation intentionally remains manual:

1. user starts Ops launcher
2. launcher checks local prerequisites
3. OpenAPI+ Adapter starts
4. user completes Production login manually when required
5. status check verifies:
   - Connected=true
   - ServerType=PRODUCTION
   - RealtimeRegistered=true
   - ExecutionEnabled=false
   - no critical error
6. REST / Consumer Runtime start
7. Shadow Runtime begins
8. Health Monitor records state

Automation is increased only after Hardening proves each step reliable.

## 6. Safety Invariants

These must remain true through every Ops batch:

- Execution / Orders = DISABLED / NOT AUTHORIZED
- no order submission / amend / cancel method is added
- Production vs DEMO is explicit
- localhost-only OpenAPI bridge remains enforced
- secrets remain outside Git
- DIRECT_RUNTIME is never auto-promoted
- RESEARCH features remain RESEARCH-only
- participant identity HOLD semantics remain unchanged
- frozen v0.1 contract shape is preserved unless versioning rules explicitly permit change

## 7. Recommended Repository Boundary

Ops code should be isolated from the frozen data-contract implementation.

Recommended structure:

```text
10_Ops/
  config/
  scripts/
  monitor/
  reports/
  tests/
```

Exact filenames may be adjusted during implementation, but operational code should not
be mixed into Normalizer / Data Quality / Snapshot modules unless an independently
verified contract-preserving bug requires it.

## 8. Current Project Position

Completed:

- Gateway architecture
- read-only collectors
- Production DIRECT_RUNTIME validation
- OpenAPI+ Production validation
- Market Snapshot READY
- representative Sector Snapshot READY
- v0.1 Contract Freeze
- Ops Foundation v0.1 Batch 1 Production READY validation PASS
- Ops Foundation v0.1 Batch 2 COMPLETE / runtime instrumentation PASS
- Ops Foundation v0.1 Batch 3 Shadow Runtime Harness PASS
- Failure / Recovery Batch A PASS / 5 of 5 offline process+port scenarios
- live-market clean restart + Adapter/Consumer manual recovery PASS
- status JSON fail-closed exit-code fix runtime verified
- focused Failure / Recovery regression: 15 PASS
- Ops Hardening Batch B PASS / Start-Stop + retention dry-run + status-monitor diagnostics
- Ops Hardening Batch C PASS / security audit + offline replay recovery determinism
- Retention policy PASS / allowlist deletion scope + validation evidence protection + isolated Apply validation
- Continuity checkpoint PRE/POST tooling READY / actual reboot-next-day POST pending
- full regression current: 240 PASS

Current next stage:

```text
v0.1 FROZEN
-> Ops Foundation v0.1 Batch 1 COMPLETE
-> Ops Foundation Batch 2 COMPLETE
-> Batch 3 Shadow Runtime Harness IMPLEMENTED
-> 30m Combined Production Shadow PASS
-> repeat 30m Combined Production Shadow PASS
-> market-close Long Shadow: OpenAPI PASS / REST REVIEW_REQUIRED
-> runtime_metrics persistence defect ROOT-CAUSED + FIX VERIFIED
-> night-session diagnostic EXCLUDED / no speculative adapter change
-> 2-hour daytime fixed-recorder confirmation PASS
-> Failure / Recovery Batch A PASS
-> live-market clean restart + Adapter/Consumer manual recovery PASS
-> status JSON fail-closed exit-code fix VERIFIED
-> Ops Hardening Batch B PASS
-> Security + Offline/Replay Hardening PASS
-> Retention Policy PASS / Apply remains OFF / approval gate + validation archive inventory policy READY
-> Real PC-reboot continuity PASS / manual restart-login recovery PASS / live callback gate READY / active-market evidence NEXT
-> OpenAPI continuity observer READY / real external broker-network disconnect-reconnect evidence NEXT
-> Remote-safe snapshot + manual Ops Runbook READY / Remote Transport Security Policy READY / external transport disabled
-> Core Stable Operations Readiness PASS / Ops Integrity PASS / Daily Open Report PASS / Operation Start-Stop Checklist PASS / Daily Close Report PASS / external event evidence follow-up remains
```

## 9. Next Task

Retention policy is hardened and validated, and real PC-reboot continuity has PASSED. The live callback validator, market-event/system-failure classification policy, and observation-only OpenAPI continuity observer are now READY. Keep Production Apply disabled pending explicit operator approval. Remaining evidence is the actual sequence + trade + orderbook callback check during the next active daytime market observation plus a genuine or explicitly controlled external broker/network disconnect-reconnect observation.

The 2026-09-29 market-close Long Shadow completed 4 h 21 m with 945/945 READY samples and OpenAPI+ verdict PASS. REST completed 27/28 probes; the single failed probe was root-caused to a local Windows runtime_metrics snapshot replace collision after HTTP success. The observability defect is fixed and regression-tested.

The 2026-09-30 two-hour daytime Combined Production confirmation PASSED: 423/423 READY samples, 70,868 realtime events, REST 13/13 probes PASS, and metrics_persistence_failure/retry deltas both 0. Failure / Recovery Batch A passed 5/5 offline process+port scenarios. Live-market follow-up then verified STOPPED -> manual startup/login -> READY, controlled Adapter loss -> DEGRADED -> manual restart/login -> READY with realtime restored, and controlled Consumer loss -> DEGRADED -> manual restart -> READY without disturbing Adapter/OpenAPI. A status_gateway.ps1 -Json early-exit defect was fixed and runtime verified DEGRADED exit 1 / READY exit 0. Ops Hardening Batch B verified duplicate Start/Stop idempotence, failure precedence, structured reason codes, monitor/watchdog DEGRADED observation, and retention dry-run protection. Ops Hardening Batch C added a no-value security audit and a credential-free/network-free representative Production replay-recovery harness; Market Snapshot, 0B/0D and OpenAPI Futures each replayed twice with identical semantic hashes. Full regression is 295 PASS after current-evidence readiness hardening. Clean committed HEAD Stable Operations Readiness requires the current operation checklist, Daily Open/Close, Stable Readiness and Ops Integrity validation evidence files in addition to the earlier Ops evidence set. Clean committed HEAD Stable Operations Readiness now PASSES with all 21 core checks true, including Ops Integrity, with zero failed core checks and zero missing required evidence files. The operation checklist integration PASSED all four manual-control phases and the Daily Close Report then returned SAFE_DAILY_CLOSE from STOPPED with security PASS, Retention dry-run/no deletion, Validation Evidence unchanged and remote transport disabled. Automatic recovery and retention Apply remain disabled. Real PC-reboot continuity has since PASSED, including manual Gateway restart and manual Production login recovery to READY/PRODUCTION/A016C000/RealtimeRegistered. Live trade/orderbook callback evidence remains pending the next active market observation, and externally caused broker/network disconnect remains separate follow-up evidence. Circuit breaker, sidecar and VI remain a separate market-event classification test, not a system-failure test.
