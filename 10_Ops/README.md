# Ops Foundation v0.1

This directory is the operational wrapper around the frozen read-only Gateway v0.1 contract.

## Safety boundary

- PC boot auto-start: disabled
- Gateway startup: manual
- OpenAPI+ login: manual interactive UI
- localhost-only adapter and Consumer API
- ExecutionEnabled=false is checked before start/status/stop
- Orders remain not authorized
- no credentials are written to Git or Ops logs
- frozen Normalizer / DQ / Snapshot modules are not modified

## Batch 1 commands

From the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\start_gateway.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\status_gateway.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\stop_gateway.ps1
```
Normal start requests the Kiwoom login dialog, but credentials and certificate password
are still entered manually by the user in the Kiwoom UI.

For structural/no-login smoke testing only:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\start_gateway.ps1 -NoLoginRequest
```

Expected state before login is `WAITING_FOR_OPENAPI_LOGIN`.
Production readiness requires all of:

- Adapter process RUNNING
- Connected=true
- ServerType=PRODUCTION
- RealtimeRegistered=true
- ExecutionEnabled=false
- Consumer process RUNNING
- Consumer /health is read_only=true and execution_enabled=false

REST remains on-demand read-only in Batch 1. Status reports only whether
`KIWOOM_APP_KEY` and `KIWOOM_APP_SECRET` are present; values are never printed.
## Runtime files

Local-only files are created below `runtime_data/ops/`:

- `pids/` managed-process identity records
- `logs/` Ops and Consumer stdout/stderr logs

The whole `runtime_data/` tree remains gitignored.

## Retention

The configured boundary is 7 days.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\cleanup_runtime_data.ps1
```

Batch 1 is deliberately dry-run only. `retention_apply_enabled=false`, so
`-Apply` is rejected. Actual deletion is deferred until closed-segment/session
boundaries are hardened and validated.

## Batch 2 — Health Monitor / Watchdog / Metrics

One-shot observation:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\monitor_gateway.ps1
```

Continuous foreground watchdog:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\watch_gateway.ps1
```

The watchdog is observation-only. It does not restart processes, log in to OpenAPI+,
or perform any recovery action automatically.

Metrics are written locally under:

- `runtime_data/ops/metrics/metrics_YYYYMMDD.ndjson`
- `runtime_data/ops/state/monitor_state.json`
- `runtime_data/ops/reports/`

Collected signals include process identity/down state, localhost endpoint reachability,
OpenAPI+ connection state, realtime event age, Adapter/Consumer CPU and RAM,
runtime_data size, SQLite/NDJSON file sizes, disk free space and observed
disconnect/reconnect transition counters.

Daily summary:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\summarize_ops_day.ps1
```

### Batch 2 conservative boundaries

Realtime age is collected, but automatic stale alerts remain disabled until Shadow Runtime
establishes an evidence-based threshold. The configured 60/180 second values are provisional
only and are not currently used to trigger an alert.

The current runtime does not expose centralized REST consecutive-error/retry/backoff counters
or SQLite write-failure counters. These fields are emitted as null with
`NOT_EXPOSED_BY_CURRENT_RUNTIME` rather than fabricated.

Automatic recovery remains disabled. Batch 2 first records observable failure states;
recovery policy will be enabled only after the Shadow Runtime validates those states.

## Batch 2 runtime instrumentation

Core REST/storage metrics can be persisted under:

- runtime_data/ops/runtime_metrics/process_<pid>_<start>.json

The environment variable AI_KIWOOM_OPS_RUNTIME_METRICS_DIR enables persistence.
start_gateway.ps1 sets it for child Python processes automatically.

The persisted snapshot contains operational counters only. It never stores API keys,
tokens, certificate passwords or account identifiers.

Current authoritative scopes:

- REST errors: HTTP status >= 400 plus transport timeout/unavailable
- REST retry/backoff: 0 / 0 because v0.1 has no REST retry policy
- SQLite failures: SQLiteStore writes plus store-sequence reservation writes
- storage pipeline failures: Raw capture writer allocation/persistence failures

Provider logical errors returned inside an HTTP 200 body are not reclassified as
HTTP transport failures. They remain in provider/raw validation paths.

The Ops monitor aggregates these process snapshots and daily summaries report
start-to-end failure deltas.

## Batch 3 — Ops Shadow Runtime Harness

Production run uses the current Gateway state and never starts/stops or logs in automatically.

After manual Production login and READY verification:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\run_shadow_observation.ps1
```

Default duration is 1800 seconds with a 15-second sample interval.
Production mode refuses to start unless READY + PRODUCTION + realtime registration
and execution-disabled safety are all verified.

Structural smoke only:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\run_shadow_observation.ps1 -DurationSeconds 3 -IntervalSec 1 -SmokeMode
```

Run evidence is local and gitignored:

- runtime_data/ops/shadow_runs/<run_id>/manifest.json
- runtime_data/ops/shadow_runs/<run_id>/samples.ndjson
- runtime_data/ops/shadow_runs/<run_id>/summary.json
- complete.marker only on graceful completion

Raw market event payloads are not persisted by the harness.

## Combined OpenAPI+ and REST Production Shadow

The combined launcher runs the existing OpenAPI+ realtime Shadow observation and a bounded REST read-only market snapshot series under one run id.

- OpenAPI+ sampling: 15 seconds
- REST probes: every 600 seconds by default
- REST probe scope: KOSPI/KOSDAQ x ka90005/ka20001/ka10051 = 6 read-only requests per probe
- credentials: masked interactive input, process environment only
- credentials are never written to Git or Ops logs
- Gateway start/stop and OpenAPI+ login remain manual

Use:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\run_combined_production_shadow.ps1
```

The launcher refuses to start unless READY + PRODUCTION + realtime registration and execution-disabled safety are already verified.
## Chained repeat-30m to market close validation

`run_30min_then_close.ps1` performs a fail-closed two-stage Production validation:

1. repeat 30-minute Combined OpenAPI+ realtime + REST read-only Shadow
2. only if stage 1 verdict is PASS, continue a second Combined run until 15:45 local time

REST credentials are entered once with masked SecureString prompts, inherited only by child processes, and cleared from the chain process at completion. They are not persisted.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\run_30min_then_close.ps1
```

The chain does not start/stop Gateway or automate OpenAPI+ login.
## Failure / Recovery Test

Offline-safe process/port failure injection:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\run_failure_recovery_test.ps1
```

Preconditions:

- Gateway must be STOPPED
- REST credentials must not be present
- automatic recovery must remain disabled
- execution/orders remain disabled

The harness covers stale PID cleanup, PID mismatch refusal, unmanaged Adapter
port conflict, Consumer crash/manual restart and Adapter crash/manual restart.
It uses `-NoLoginRequest`; it does not automate OpenAPI login.

Evidence is written only under:
`runtime_data/ops/failure_recovery_runs/<run_id>/summary.json`.

Market controls such as circuit breaker, sidecar and VI are intentionally not
treated as system failures. They require a separate market-event
classification test during later Ops Hardening.

## Status exit-code contract

`status_gateway.ps1` and `status_gateway.ps1 -Json` share the same final exit policy:

- `SAFETY_BLOCK` -> exit 2
- `DEGRADED` / `SERVER_MISMATCH_DEMO` -> exit 1
- normal `READY`, `STOPPED`, or waiting states -> exit 0

JSON mode must never return exit 0 merely because structured output was requested.
This fail-closed behavior was verified during live Consumer process interruption on
2026-09-30.

## Ops Hardening Batch B

Batch B hardens operational state handling without changing frozen Gateway data contracts.

### Status / monitoring

`status_gateway.ps1` now prioritizes component faults over login waiting.
A stale/mismatched or missing managed component cannot be hidden behind
`WAITING_FOR_OPENAPI_LOGIN`.

Structured `reason_codes` are emitted for operational diagnosis, including
component process failures, health endpoint failures, OpenAPI not connected,
server mismatch and realtime registration failure.

`monitor_gateway.ps1` accepts expected status exit codes 0/1/2 and preserves
the underlying state in `status_exit_code` / `status_reason_codes`. The
monitor itself remains observation-only and does not recover automatically.

### Retention

Retention remains seven days and `retention_apply_enabled=false`.

Dry-run now reports:

- eligible candidate count / bytes
- protected old-file count / bytes
- protection reasons
- current Gateway state
- whether Apply requires STOPPED state

Managed PID identity files and current monitor state are protected. If deletion
is enabled in a future hardening batch, Apply also requires Gateway overall
`STOPPED`.

No retention deletion was enabled in Batch B.

### Runtime evidence

Batch B runtime checks verified:

- duplicate start keeps existing Adapter and Consumer PIDs
- duplicate stop remains safe
- pre-login Consumer failure produces DEGRADED rather than being masked by WAITING
- monitor observes DEGRADED status exit 1 without failing
- reason codes propagate through status -> monitor
- synthetic eight-day-old retention candidate/protected-file classification works
- Apply remains refused while deletion is disabled

Validation:
`09_Validation/OPS_HARDENING_BATCH_B_2026-09-30.md`.

## Ops Hardening Batch C

### Security audit

Run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\audit_security.ps1
```

The audit never emits matched secret values. It reports only paths, rule names,
counts and credential-presence booleans.

It checks:

- Git-tracked sensitive certificate/key/env file types
- literal credential assignments in tracked text
- runtime_data logs/text artifacts
- KIWOOM_APP_KEY / KIWOOM_APP_SECRET presence in Process/User/Machine scopes
- runtime_data tracked-file count and Git-ignore state
- .env Git-ignore state

Synthetic literals in `08_Tests/` are reported separately from operational
findings.

### Offline Replay Recovery

Run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\run_offline_replay_recovery.ps1
```

The harness clears REST credential environment variables in its own process and
uses only stored local Production evidence. It replays Market Snapshot, realtime
0B/0D and OpenAPI+ Futures twice and requires identical semantic hashes.

No network or broker execution is required. Runtime evidence remains under
Git-ignored `runtime_data/ops/offline_replay_runs/`.

Validation:
`09_Validation/OPS_HARDENING_BATCH_C_2026-09-30.md`.

## Live Callback Gate

Use during an active daytime Production session after manual Gateway start and
manual OpenAPI+ login:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_live_callback.ps1
```

PASS requires a fresh post-start AdapterSequence advance plus both trade and
orderbook callbacks, with no overflow/truncation. Existing buffered events before
the validator starts do not count.

`NO_CALLBACK_OBSERVED` is REVIEW_REQUIRED, not SYSTEM_FAILURE. Market/session
state must be supported by separate evidence.

Policy:
`01_Docs/MARKET_EVENT_CLASSIFICATION_v0.1.md`

Validation:
`09_Validation/OPS_LIVE_CALLBACK_GATE_PREP_2026-09-30.md`

## OpenAPI Continuity Observer

Use only from an already READY / PRODUCTION / connected state:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\observe_openapi_continuity.ps1
```

The observer never manipulates the network and never performs automatic
recovery. PASS requires an observed connected -> disconnected -> connected
transition while the local Adapter remains healthy and the final Production
connection is restored.

No disconnect event is REVIEW_REQUIRED, not PASS.

Validation:
`09_Validation/OPS_OPENAPI_CONTINUITY_OBSERVER_PREP_2026-09-30.md`

## Remote-safe Snapshot and Ops Runbook

Generate the sanitized local snapshot:

\`\`\`powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\remote_status_snapshot.ps1
\`\`\`

Persisted state:
\`runtime_data/ops/state/remote_status_snapshot.json\`

The snapshot contains operational state only. It excludes secret values,
credential-presence details, account identifiers, PIDs, local paths, machine
identifiers and raw market payloads.

No remote transport or external listener is configured in v0.1.

Contracts:

- \`01_Docs/REMOTE_MONITORING_CONTRACT_v0.1.md\`
- \`01_Docs/OPS_RUNBOOK_v0.1.md\`

Validation:
\`09_Validation/OPS_REMOTE_MONITORING_RUNBOOK_2026-09-30.md\`

## Remote Transport Security Policy

Current transport remains disabled.

Validate the fail-closed policy:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_remote_transport_policy.ps1
```

Policy:
`10_Ops/config/remote_transport_policy_v0.1.json`

Security contract:
`01_Docs/REMOTE_TRANSPORT_SECURITY_v0.1.md`

No network, firewall, routing or listener changes are performed by this validator.

## Retention Approval + Validation Archive Policy

Production Retention Apply remains OFF.

Policy:
`10_Ops/config/retention_archive_policy_v0.1.json`

Validation Evidence inventory:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\inventory_validation_evidence.ps1
```

Optional checksum manifest:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\inventory_validation_evidence.ps1 -PersistManifest
```

The inventory is read-only and computes SHA256 checksums. It does not move, delete,
compress or upload validation evidence. Archive transport and destination remain
unconfigured.

## Stable Operations Readiness Gate

Run from a clean committed HEAD with Gateway intentionally STOPPED:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\stable_ops_readiness.ps1
```

Core readiness is fail-closed. Any failed core safety/configuration/document
condition returns REVIEW_REQUIRED.

Active-market callbacks, external broker/network disconnect-reconnect and live
market-control events are reported separately as pending external evidence and
do not get invented as PASS.

Contract:
`01_Docs/STABLE_OPERATIONS_READINESS_v0.1.md`

## Operation Start / Stop Checklist

The checklist verifies manual operations but never performs process control.

Before manual start:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\operation_checklist.ps1 -Phase START_PRE
```

After manual start:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\operation_checklist.ps1 -Phase START_POST
```

Before manual stop:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\operation_checklist.ps1 -Phase STOP_PRE
```

After manual stop:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\operation_checklist.ps1 -Phase STOP_POST
```

Expected PASS verdicts are READY_FOR_MANUAL_START, START_SEQUENCE_VALID,
READY_FOR_MANUAL_STOP and SAFE_TO_LEAVE_STOPPED.

## Daily Close Report

Generate a consolidated non-destructive end-of-day report:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\daily_close_report.ps1
```

Optional date:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\daily_close_report.ps1 -Date 2026-09-30
```

The report combines current Gateway status, security audit, Retention dry-run,
Validation Evidence inventory, remote-safe monitoring state and monitor-day
metrics when present.

A day with no monitor metrics is reported as `NO_MONITOR_METRICS`, not as an
automatic failure.

The report never performs process control, login, network changes, deletion,
execution or orders.

Validation:
`09_Validation/OPS_DAILY_CLOSE_REPORT_2026-09-30.md`

## Daily Open Report

Run before manual Gateway start:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\daily_open_report.ps1
```

The report combines Stable Operations Readiness, START_PRE checklist, remote
monitoring policy state and Retention dry-run.

PASS verdict:

`READY_FOR_DAILY_OPERATION`

The only next action it recommends is manual Gateway start. It never starts a
process, performs OpenAPI login, changes network state, deletes data, enables
recovery, or enables execution/orders.

## Ops Integrity Baseline

Validate critical operational files and the local Adapter executable:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_ops_integrity.ps1
```

Baseline:
`10_Ops/config/ops_integrity_baseline_v0.1.json`

Contract:
`01_Docs/OPS_INTEGRITY_BASELINE_v0.1.md`

The validator is observation-only. A missing, size-mismatched or hash-mismatched
critical file returns REVIEW_REQUIRED. Stable Operations Readiness requires this
integrity check to PASS.

## Mobile Transport PoC Design

The mobile transport PoC remains design-only and network-disabled.

Validate with:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_mobile_transport_poc.ps1

Policy: `10_Ops/config/mobile_transport_poc_v0.1.json`
Design: `01_Docs/MOBILE_TRANSPORT_POC_v0.1.md`

The PoC has no endpoint, no credential, no listener, no network egress and no inbound control path. It consumes only the existing remote-safe snapshot contract.

## Mobile Transport Candidate Selection

Preferred design candidate for the first future real-network PoC: `TLS_AUTHENTICATED_RELAY`.
Fallback candidate: `TAILSCALE_PRIVATE`.

Validate the selection boundary with:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_mobile_transport_selection.ps1

Selection policy: `10_Ops/config/mobile_transport_selection_v0.1.json`
Design rationale: `01_Docs/MOBILE_TRANSPORT_SELECTION_v0.1.md`

This selection does not enable transport. Endpoint, credentials, network egress, local remote listeners and inbound control remain disabled.

## TLS Relay Pre-Network Gate

The preferred relay transport now has a validated threat model and fail-closed pre-network policy.

Validate with:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_tls_relay_pre_network_gate.ps1

Policy: `10_Ops/config/tls_relay_pre_network_gate_v0.1.json`
Threat model: `01_Docs/TLS_RELAY_THREAT_MODEL_v0.1.md`

A PASS means the design boundary is ready, not that networking is enabled. Endpoint and credential references remain unset; network egress, listeners and inbound control remain disabled.

## TLS Relay Offline Simulator

The relay implementation contract is validated first with an in-memory offline simulator.

Implementation: `04_Core/src/ai_kiwoom_gateway/transport/relay_offline.py`
Contract: `01_Docs/TLS_RELAY_IMPLEMENTATION_CONTRACT_v0.1.md`
Validation: `09_Validation/OPS_TLS_RELAY_OFFLINE_SIMULATOR_2026-09-30.md`

The simulator validates payload safety, SHA256, freshness, duplicate handling, TTL, bounded retry, failure isolation and redacted audit metadata. It performs no real external relay connection. Real endpoint and credential configuration remain prohibited until a later explicitly approved gate.

## TLS Relay Pre-Activation Contract

Provider comparison is now constrained by a provider-neutral pre-activation contract.

Validate with:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_tls_relay_pre_activation.ps1

Policy: `10_Ops/config/tls_relay_pre_activation_v0.1.json`
Contract: `01_Docs/TLS_RELAY_PRE_ACTIVATION_CONTRACT_v0.1.md`
Validation: `09_Validation/OPS_TLS_RELAY_PRE_ACTIVATION_2026-09-30.md`

A PASS does not select or activate a provider. Provider name, endpoint and credential remain unset; network egress stays disabled until a later explicit operator-approved activation gate.

## TLS Relay Provider Design Candidate

Preferred provider design candidate: `SUPABASE`, region `ap-northeast-2` (Seoul).

Validate with:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_tls_relay_provider_selection.ps1

Policy: `10_Ops/config/tls_relay_provider_selection_v0.1.json`
Design rationale: `01_Docs/TLS_RELAY_PROVIDER_SELECTION_v0.1.md`
Validation: `09_Validation/OPS_TLS_RELAY_PROVIDER_SELECTION_2026-09-30.md`

This is not provider activation. No Supabase account/project, endpoint, key or credential is created by this stage, and network egress remains disabled. A future activation decision must explicitly resolve plan/pause risk, cost mode, endpoint ownership, secret storage, Auth/RLS policy and rollback.

## Supabase Relay Pre-Provision Design

The preferred Supabase Seoul relay now has a fixed schema/access/runtime contract before any project is created.

Validate with:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_supabase_relay_design.ps1

Policy: `10_Ops/config/supabase_relay_design_v0.1.json`
Design: `01_Docs/SUPABASE_RELAY_SCHEMA_POLICY_v0.1.md`
Validation: `09_Validation/OPS_SUPABASE_RELAY_DESIGN_2026-09-30.md`

v0.1 uses one latest-state `gateway_status` row, 60-second publish cadence, 32 KiB payload ceiling, 10-minute relay TTL, backend-only publisher secret, and authenticated mobile SELECT-only access through RLS. No Supabase project, endpoint, key or network connection is created by this stage.

## Supabase Activation Checklist and SQL Dry-Run

The pre-activation SQL/RLS migration is now reviewable without connecting to Supabase.

Validate with:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_supabase_sql_dry_run.ps1

Checklist: `01_Docs/SUPABASE_ACTIVATION_CHECKLIST_v0.1.md`
SQL: `10_Ops/sql/supabase_gateway_status_v0.1.sql`
Validation: `09_Validation/OPS_SUPABASE_SQL_DRY_RUN_2026-09-30.md`

The SQL is marked review-only and is not auto-executed. It creates one latest-state table, enables RLS, blocks anonymous access and mobile writes, grants authenticated SELECT only, and creates no RPC/control function. Real provisioning still requires explicit operator approval.

## Supabase Final Activation Gate

The last non-network gate before provider provisioning is now explicit and fail-closed.

Validate with:

    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\10_Ops\scripts\validate_supabase_final_activation_gate.ps1

Policy: `10_Ops/config/supabase_final_activation_gate_v0.1.json`
Contract: `01_Docs/SUPABASE_FINAL_ACTIVATION_GATE_v0.1.md`
Validation: `09_Validation/OPS_SUPABASE_FINAL_ACTIVATION_GATE_2026-09-30.md`

Current expected state is `BLOCKED_PENDING_OPERATOR_DECISIONS`. A PASS confirms that activation remains blocked until operating mode, owner, cost ceiling, secret storage, mobile Auth model, kill-switch owner and rollback approval are explicitly supplied. No provisioning or network action occurs in this gate.

### Final Activation Interview Decisions

The operator interview is complete. Current gate state is `READY_FOR_EXPLICIT_PROVISIONING_APPROVAL`, while `activation_authorized=false` remains enforced.

Decisions: Supabase Free with pause risk accepted; personal email ownership; Seoul region; 0 KRW initial cost ceiling with later review; publisher secret in local `.env` excluded from Git; owner-only mobile Auth initially with optional 3-5 user expansion; primary operator as kill-switch owner; rollback-to-NONE approved.

This state does not create a Supabase project, endpoint, credential, database object or network connection. Provisioning requires a separate explicit approval.
