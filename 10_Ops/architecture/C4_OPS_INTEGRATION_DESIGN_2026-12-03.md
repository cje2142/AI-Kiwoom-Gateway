# C4 — Ops Integration Design

Date: 2026-12-03
Status: DESIGN ONLY — NOT IMPLEMENTED / NOT OPERATIONALLY ENABLED
Design base: C3 exact validated head `668a6cffaecd7077d4e5b5c6f8e667e612e14008`

## 1. Purpose and boundary

Define how the existing Ops process launcher may eventually coordinate the StorageIngestionHost without transferring Adapter or Consumer process ownership to the Storage Host.

This document is a design contract only. It does not add an Ops entrypoint, alter configuration, instantiate StorageIngestionRuntime, open SQLite, start collectors/schedulers/runners, or change any existing process behavior.

## 2. Evidence reviewed

Reviewed at the C2/C3 chain:
- `10_Ops/scripts/start_gateway.ps1`, `stop_gateway.ps1`, `status_gateway.ps1`
- `10_Ops/scripts/Ops.Common.ps1`
- `10_Ops/config/ops_config_v0.1.json`
- `04_Core/src/ai_kiwoom_gateway/runtime/storage_ingestion.py`
- `04_Core/src/ai_kiwoom_gateway/runtime/storage_ingestion_host.py`
- `04_Core/src/ai_kiwoom_gateway/runtime/synthetic_application.py`
- `09_Validation/tools/run_consumer_api.py`
- `01_Docs/OPS_RUNBOOK_v0.1.md`
- `01_Docs/OPS_FOUNDATION_v0.1.md`
- `10_Ops/architecture/GATEWAY_OPERATING_MODEL.md`

Existing source facts:
- Ops start/stop/status scripts manage Adapter and Consumer as separate OS processes with PID identity checks and localhost health/status probes.
- `start_gateway.ps1` currently starts enabled Adapter and Consumer roles when manually invoked. `auto_start=false` is not a per-invocation disable gate.
- Consumer's own entrypoint constructs a separate ConsumerRuntime. Its FastAPI startup/shutdown hooks own Stock/Futures bridge tasks and the optional read-only Market Capture poller.
- StorageIngestionRuntime owns one SQLite connection, sequence allocator, RealtimeSegmentStorageWriter and StorageWriter, and injects the shared writer into preconstructed collectors.
- StorageIngestionHost owns Storage runner tasks, REST intake/scheduler drain, in-flight operations and orderly Storage Runtime shutdown.
- C2 synthetic composition is inert until explicit `start()`; it is not currently wired into Ops.
- Existing config has `safety.execution_enabled=false`, `safety.orders_authorized=false`, Adapter/Consumer enabled, Consumer Market Capture disabled, retention apply disabled and automatic recovery disabled.

## 3. Ownership contract

| Component | Lifecycle owner | C4 rule |
|---|---|---|
| Windows Adapter process | Existing Ops process manager | Remains independent; Host must not launch/stop it |
| Consumer API process | Existing Ops process manager | Remains independent; Host must not launch/stop it |
| ConsumerRuntime | Consumer API process | Remains independent of Storage Host |
| Stock/Futures bridges and optional Market Capture poller | Consumer FastAPI lifespan hooks | Consumer keeps start/stop ownership |
| StorageIngestionRuntime / SQLite writer / session | Storage application composition | One instance per explicitly approved Storage session |
| REST schedules and Storage Realtime runners | StorageIngestionHost | Host owns intake gate, task drain, runner close and Storage shutdown |
| Ops status aggregation | Ops status layer | Aggregate independent role snapshots; do not conflate their readiness |

Prohibited ownership transfer:
- Storage Host must not manage Adapter/Consumer PID files or process handles.
- Consumer shutdown must not stop Storage Host, and Storage Host shutdown must not stop ConsumerRuntime.
- Do not reuse Consumer Market Capture poller as the Raw Storage ingestion runner.
- Do not attach the existing Consumer bridges to the Storage Host without a separately reviewed architecture decision; their current contract is independent Consumer ingestion.

## 4. Proposed integration shape (future implementation only)

Introduce an explicitly opt-in Storage role at the Ops orchestration layer, composed as a separate in-process application role:

1. Ops preflight validates configuration, path containment, DB target identity, schema compatibility, session metadata, queue bounds, runtime identity and safety invariants. This phase must not create the DB, create a session, acquire credentials, resolve live endpoints, or initiate network I/O.
2. A Storage application factory receives already-approved/preconstructed dependencies and a validated StorageIngestionConfig. Construction remains inert.
3. Only after the explicit Storage activation gate passes does the Storage role call composition `start()`; Host starts Runtime/Writer before starting its owned Scheduler and Realtime runners.
4. On stop, Ops requests Storage composition stop. Host closes admission, drains Scheduler and in-flight work, closes runners, then Runtime drains Writer, closes realtime segments, finalizes the session and closes the DB connection.
5. Adapter and Consumer stop/start remain separate operations under their existing process manager. Partial failure is reported per role; one role's failure must not silently restart or terminate another.

Do not embed DB initialization or runner construction directly in `start_gateway.ps1`. Keep the PowerShell layer responsible for validation/orchestration/status and delegate Storage application construction to a dedicated Python entrypoint or a narrowly scoped composition module after a later implementation review.

## 5. Configuration contract required before implementation

Do not infer Storage enablement from existing `auto_start`, `adapter.enabled`, or `consumer.enabled` flags. Add a separate Storage role configuration only in a future, separately reviewed PR.

Required semantics:
- `storage.enabled`: default `false`; only controls whether the role is eligible to be considered.
- `storage.activation_authorized`: default `false`; separate explicit activation permission. Both flags must be true before any Storage Runtime start.
- Missing, unknown, malformed, or contradictory values fail closed.
- No implicit enablement from command-line convenience switches or environment presence.
- No default production database path. DB path, schema path and realtime segment root must be explicit and repository/runtime-root contained; reject traversal, unexpected symlinks/reparse points and path aliasing.
- Validate target DB identity and session uniqueness before mutation. Production DB use remains prohibited until a separate operational data-governance and backup/restore approval exists.
- Storage configuration must not contain credentials. REST collector credential acquisition remains governed by existing read-only policy and requires separate approval.
- Keep `execution_enabled=false` and `orders_authorized=false`; reject any configuration that violates either invariant.
- Retention Apply and automatic recovery stay disabled.
- Existing Adapter/Consumer config and behavior remain unchanged.

The two-gate model is intentionally conservative; activation requires both eligibility and authorization, neither of which is implied by existing Ops flags.

## 6. Preflight and status design

Preflight must be read-only and produce stable reason codes, for example:
- `STORAGE_DISABLED`
- `STORAGE_ACTIVATION_NOT_AUTHORIZED`
- `STORAGE_CONFIG_INVALID`
- `STORAGE_PATH_OUTSIDE_RUNTIME_ROOT`
- `STORAGE_DB_IDENTITY_UNVERIFIED`
- `STORAGE_SCHEMA_INCOMPATIBLE`
- `STORAGE_SESSION_ID_CONFLICT`
- `STORAGE_SAFETY_INVARIANT_FAILED`
- `STORAGE_DEPENDENCY_NOT_APPROVED`

Status should report Storage independently:
- `NOT_CONFIGURED` / `DISABLED` / `BLOCKED` / `STARTING` / `RUNNING` / `STOPPING` / `CLOSED` / `FAILED`
- sanitized Host/Runtime/Writer state, queue depth/capacity, session state, segment counts and runner states
- no DB absolute paths, raw payloads, tokens, credentials or secret values

Do not make overall Gateway `READY` imply Storage is running, or Storage `RUNNING` imply Adapter/Consumer health. Preserve per-role readiness and explicit aggregate reason codes.

## 7. Failure and shutdown contract

- If preflight fails, do not construct or start Runtime.
- If composition startup fails, use Host/Runtime fail-closed cleanup and report Storage failure separately.
- If Storage stop/drain fails, report `FAILED`; do not claim graceful close or delete/repair artifacts automatically.
- Do not kill Adapter/Consumer as a Storage recovery action.
- Do not automatically retry or restart Storage in this design stage.
- A partial Adapter/Consumer/Storage process set is an observable state, not a reason to mutate another role.
- Ops stop ordering must be explicit and idempotent. Storage should stop accepting new work before its own drains; Consumer and Adapter retain their existing stop semantics and must not be coupled to Storage internals.

## 8. Implementation sequence after design review

C4 design exit:
- [x] Existing lifecycle boundaries inspected at exact C2/C3 chain.
- [x] Separate ownership model documented.
- [x] Explicit enablement/authorization and fail-closed preflight requirements documented.
- [x] No existing Ops behavior or runtime config changed.

Future C4 implementation slices (not included here):
1. Storage config schema + pure preflight validator, defaults disabled/unauthorized; unit tests only.
2. Dedicated Storage application entrypoint with dry-run/preflight mode; prove construction is inert.
3. Ops status aggregation for an absent/disabled Storage role; no Storage start.
4. Synthetic-only lifecycle integration behind explicit test dependencies.
5. A separately approved local activation test using temporary paths and synthetic transports only.

No live Adapter/Consumer launch, production DB, REST credential, TR request, WebSocket session, production Collector/Scheduler, GitHub Actions run, main update, or PR merge is authorized by this design.

## 9. Decision

C4 design establishes a separate Storage application role coordinated by Ops, while preserving Adapter and Consumer as independent process/lifecycle domains. Implementation is not authorized by this document. The next safe code change, after review, is a pure Storage preflight/config contract with both enablement and activation authorization defaulting to false.
