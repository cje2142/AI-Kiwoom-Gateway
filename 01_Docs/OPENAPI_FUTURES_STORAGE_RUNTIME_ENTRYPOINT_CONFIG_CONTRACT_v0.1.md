# OpenAPI Futures Storage Runtime Entry Point and Configuration Contract v0.1

작성일: 2026-12-06 (KST)

## 1. Purpose and decision

This document resolves two design questions without enabling production operations:

1. Identify the existing Gateway lifecycle entry point and whether it currently constructs/owns StorageIngestionRuntime / StorageIngestionHost.
2. Define how a future, separately reviewed application composition factory must supply the PR #207 Storage configuration.

**Decision: there is no existing production Storage Runtime entry point in the current Gateway Ops lifecycle.** The supported existing process entry point is `10_Ops/scripts/start_gateway.ps1`, but it currently manages the Adapter and Consumer processes only. The Storage Host policy/config is not consumed by that launcher. The runtime constructor is a library/composition boundary, not an executable entry point.

Therefore this contract defines a future dedicated composition seam. It does not authorize wiring Storage Host into the existing launcher, changing Consumer ownership, starting services, or using any existing database.

## 2. Repository evidence reviewed

| Evidence | Observed contract | Consequence |
|---|---|---|
| `03_Config/storage_policy_v0.1.json` on main | `status=DESIGNED`, `data_root=./runtime_data`, SQLite filename `gateway.sqlite3` | Design default only; not proof that this DB exists or is used by PR #207 |
| `10_Ops/config/ops_config_v0.1.json` on main | Consumer Market Capture disabled; `database_relative_path=""`; runtime data root `runtime_data` | Does not provide PR #207 database path |
| `10_Ops/scripts/start_gateway.ps1` | Loads Ops config, checks safety, starts Adapter / Consumer; optional Consumer Market Capture reads its own DB path | Does not construct StorageIngestionRuntime or StorageIngestionHost |
| `10_Ops/scripts/stop_gateway.ps1` | Stops currently managed Adapter / Consumer roles | No Storage Host lifecycle |
| `10_Ops/scripts/status_gateway.ps1` | Reports Adapter / Consumer health and existing runtime state | No Storage Host readiness/status |
| `10_Ops/config/storage_ingestion_host_v0.1.json` on the Storage Host design branch | `enabled=false`, `activation_authorized=false`, `mode=SYNTHETIC_ONLY`, `production_path_allowed=false`; states it is not consumed by `start_gateway.ps1` | Disabled design/preflight configuration only |
| `01_Docs/COLLECTOR_RUNNER_COMPOSITION_INVENTORY_2026-12-03.md` on `docs/collector-composition-inventory-20261203` | “P4 single-Writer injection contract exists; production application composition is not wired”; C2 factory NOT STARTED; C4 Ops integration design NOT STARTED | Confirms missing application composition and lifecycle integration |
| PR #206 | Runner requires injected CursorCheckpointStore; no durable implementation in that PR | Historical intermediate contract, superseded by PR #207 storage implementation |
| PR #207 | Runtime owns one Store / allocator / realtime backend / Writer; config values supplied explicitly; Runtime resolves checkpoint before Host Runner polling | Durable persistence implementation exists in branch but is not wired into production Ops entry point |

The C1/C2/C4 inventory is static/historical source evidence from its stated branch/HEAD. It is not proof of a current Windows filesystem state or an operational run.

## 3. Existing ownership boundaries

- Windows Adapter owns OpenAPI+/OCX callbacks and its localhost event/cursor interface. Adapter process/login/registration remains operator-owned.
- Consumer API owns the Stock/Futures Consumer bridges and its own optional read-only Market Capture Poller. It remains separate from Raw Storage Writer ownership.
- `StorageIngestionRuntime` owns the sole `SQLiteStore` connection, StoreSequenceAllocator, realtime backend and central StorageWriter.
- `StorageIngestionHost` owns only explicitly registered RunnerBinding tasks, registered REST operations and attached REST Scheduler lifecycle.
- Host must not create or take over Consumer-owned bridge tasks.
- No automatic discovery or ownership transfer is present.

## 4. Future official entry point

The future composition seam is a dedicated, deterministic application factory, for example:

`04_Core/src/ai_kiwoom_gateway/runtime/openapi_futures_application.py`

This path/name is a proposed contract, not an assertion that the file exists.

The factory is created by a separately reviewed local Ops integration layer only after C2/C3/C4 design and tests are complete. Its responsibilities:

1. Accept a fully resolved immutable configuration object and already-authorized dependencies.
2. Validate config, paths, schema version, source identity and Collector identities before any DB open.
3. Construct non-started Adapter client wrappers / Collector objects without process launch, login, network calls, subscription registration or polling.
4. Construct `StorageIngestionRuntime(config, components=...)`.
5. Construct an `OpenApiFuturesRunner` over the Runtime-initialized Collector and explicit Adapter client interface.
6. Register only the Runner created by this factory as a `StorageRunnerBinding` with `StorageIngestionHost`.
7. Return one lifecycle owner to the caller; do not start it during object construction.

The future Ops orchestration, if separately authorized, may own that one Host instance through start/stop/status. Until then, this factory is synthetic-only and uses fake Adapter clients plus disposable temporary paths.

### Startup / shutdown contract

Startup:
1. Parse config and validate disabled-by-default policy and required explicit fields.
2. Validate dependencies / injection points and source identity syntax before opening the DB.
3. Construct non-started provider/client/Collector objects; no I/O side effects.
4. Construct Runtime and Host with explicit RunnerBinding(s).
5. Host starts Runtime first. Runtime validates schema and loads existing checkpoint before capture-session creation; missing checkpoint fails closed.
6. Only after Runtime and Writer are RUNNING does Host start the explicitly registered Runner.
7. Readiness is true only when Runtime, Writer and every required Host-owned Runner are healthy.

Shutdown:
1. Close public intake and Scheduler admission.
2. Stop / cancel Host-owned Runner tasks and await completion.
3. Close associated RunnerBindings / Adapter client handles under their existing owner contract.
4. Drain and stop Writer.
5. Close realtime segments only after clean Writer stop.
6. Finalize session.
7. Close the sole Store connection.
8. Report FAILED/CRASHED on incomplete shutdown; never report ready/clean close on partial failure.

This is a target design. It is not implemented as an Ops lifecycle in this document.

## 5. PR #207 configuration injection contract

The application factory must build exactly one `StorageIngestionConfig` using these explicit values. Do not silently infer a path from an unrelated database, and do not use the Consumer Market Capture setting as a substitute.

| Field | Required source / rule | Validation |
|---|---|---|
| `database_path` | Explicit dedicated Storage DB path from the future Storage Host config, resolved against a fixed repository/data root | Absolute normalized path at the composition boundary; must be under the approved Storage data root; reject empty, traversal, unexpected existing file, or path collision |
| `schema_path` | Explicit schema file bundled with the same pinned code release; for the durable OpenAPI Futures path, point to `04_Core/storage/schema_v0.2.sql` | Resolve from repository root; require exact file and SHA reviewed for the selected release; do not substitute the v0.1 file |
| `schema_version` | Literal `"0.2"` for OpenAPI Futures durable-cursor composition | Must exactly match v0.2 schema metadata and Runtime expected version; any existing DB version mismatch fails closed |
| `openapi_source_identity` | Exact current-process `SourceIdentity` returned by Adapter `GET /status`, composed from operator-provisioned `--source-installation-id` plus the Adapter-generated `StreamEpochId` | Must exactly match the Adapter event-batch and per-event identity. It remains stable only for that Adapter process; every process restart changes the identity and blocks capture until a separately reviewed Gate B checkpoint bootstrap for the new key. Never derive from session ID, PID, hostname, transient port, or Adapter cursor. |

Additional fixed Runtime values:
- `realtime_root`: a separately configured Storage segment root under the approved Storage data root; no collision with Consumer or existing validation outputs.
- `session_id`, `gateway_version`, `config_hash`, and `host_instance_id`: generated/provided by the future application factory under their existing contracts; none may be reused as `source_identity`.
- `collector_id`: the intended logical OpenAPI Futures Collector identity, currently defaulting in code to `kiwoom-openapi-windows-futures`; operator must approve that stable logical identity before bootstrap.

### Proposed dedicated config shape (contract only; not yet an Ops config change)

```json
{
  "version": "0.1",
  "enabled": false,
  "activation_authorized": false,
  "mode": "SYNTHETIC_ONLY",
  "database_relative_path": "runtime_data/storage_ingestion/storage_raw.sqlite3",
  "schema_relative_path": "04_Core/storage/schema_v0.2.sql",
  "schema_version": "0.2",
  "realtime_root_relative_path": "runtime_data/storage_ingestion/raw_segments",
  "openapi_source_identity": null,
  "collector_id": "kiwoom-openapi-windows-futures",
  "production_path_allowed": false,
  "network_start_allowed": false,
  "oauth_allowed": false,
  "live_subscription_allowed": false,
  "execution_enabled": false,
  "orders_authorized": false
}
```

This illustrative contract shape does not create a config file, authorize the example path, assert the file exists, or set `enabled=true`. `openapi_source_identity=null` intentionally blocks OpenAPI Futures startup until external identity evidence and approval exist.

## 6. Database path decision

No repository evidence currently connects the discovered file `runtime_data/market_capture/market_raw.sqlite3` (or the local file whose literal filename was reported as `market_raw/.sqlite3`) to PR #207's `StorageIngestionConfig.database_path`.

Likewise:
- `03_Config/storage_policy_v0.1.json` proposes `runtime_data/gateway.sqlite3`, but the policy is marked DESIGNED and the expected file was not found in the user-provided local existence check.
- `10_Ops/config/ops_config_v0.1.json` leaves Consumer Market Capture's database path empty and disabled.
- The disabled Storage Host design config's proposed `runtime_data/storage_ingestion/storage_raw.sqlite3` is a synthetic-only placeholder and is not consumed by the existing launcher.

Therefore no existing DB is selected. A dedicated new Storage DB path may be selected only in a future explicitly approved config/composition change after path ownership, ACL, backup, free-space and preflight requirements are met. This document performs no DB inspection or mutation.

## 7. Fail-closed validation matrix

| Condition | Required behavior |
|---|---|
| `enabled=false` or `activation_authorized=false` | Do not construct/start the operational Host |
| Missing/relative path after resolution, traversal, path collision, or unapproved root | Fail before DB open |
| Missing schema file or schema hash mismatch | Fail before DB open |
| `schema_version != "0.2"` for OpenAPI Futures | Fail before DB open |
| Existing DB reports v0.1, unknown version, no version in non-empty DB, or malformed metadata | Stop; do not run full v0.2 schema against it; require separately reviewed offline migration |
| `openapi_source_identity` missing, empty, secret-bearing, unstable, or unapproved | Fail before checkpoint lookup / Adapter polling |
| Missing `(source_identity, collector_id)` checkpoint | Fail before session creation / polling; explicit separately approved bootstrap required |
| Existing checkpoint conflicts with verified Raw/Adapter coverage | Fail closed; no reset, skip, rebase or overwrite |
| Host/Runner/Writer unhealthy or partial shutdown | Readiness false; report FAILED/CRASHED |

Do not use the full v0.2 schema as an in-place migration for a v0.1 DB. Do not edit schema version metadata manually. Migration and initial checkpoint bootstrap remain separate operations with their own approvals and audit evidence.

## 8. Delivery stages and acceptance evidence

1. **C2 — synthetic application composition factory:** fake Adapter client, temporary DB and temp segment root; assert exact Runtime config injection, one Store/Writer ownership, no I/O during construction, checkpoint resolution before Runner starts, and no duplicate Consumer task ownership.
2. **C3 — lifecycle/Consumer isolation:** Host startup/rollback/shutdown matrix; prove Runner binding close order, Writer drain, Runtime close, Consumer bridges unchanged.
3. **C4 — Ops integration design/preflight:** parse disabled-by-default config; path/schema/hash/ACL/free-space preflight; health/status/readiness; startup rollback; stale PID and duplicate-host protection. Do not wire into existing start/stop/status scripts until separately reviewed and approved.
4. **C5 — synthetic operating-boundary validation:** full failure matrix with fake transports and temporary paths, exact Windows HEAD test evidence.
5. **G1/G2 — operational evidence/approval:** only after C2-C5 review; separate source identity evidence, DB ownership, backup/restore, migration, bootstrap and operator approvals.

Exit criteria for this design task are source-grounded identification of the current non-entry point and a deterministic configuration-injection contract. This document does not claim the factory or Ops wiring has been implemented.

## 9. Explicit non-actions

- No `main` change or merge.
- No PR merge or Ready transition.
- No GitHub Actions execution.
- No Adapter/Consumer process start/stop, login, registration, polling or network call.
- No credentials, OAuth, live subscription, trading/order operation.
- No production DB open, read, backup, migration, bootstrap or write.
- No changes to `ops_config_v0.1.json`, `storage_policy_v0.1.json`, launcher scripts or Consumer ownership.
- No change to PR #206 or PR #207 implementation HEAD.

## 10. Source references

- PR #206: `feat/openapi-futures-host-poll-runner-20261205`, exact head `6535ed468e8b70459e7128ccc5ca98a09004e6d6`.
- PR #207: `feat/durable-openapi-cursor-store-20261205`, exact head `b80ea24c6340d07adff87ffcdf4cb891163f62d0`.
- Collector/Runner static inventory: `docs/collector-composition-inventory-20261203`, commit `ce1e3748ca7f9d75c834221b1b00dd61e917b10d`.
- Storage Host disabled config and lifecycle scripts reviewed on `fix/storage-host-drain-accepted-work-20261203`, including config blob `63c25142ce95fae0eeea81f8fb02a4a273551f02`.
- Durable Cursor operational gates: `docs/durable-cursor-operational-gates-20261205`, commit `f8b53c4f58e006be23ccc46d46a2144477e96ed8`.


## 11. 2026-12-06 Adapter stream-epoch clarification

The Adapter's process identity contract is now explicit:
- The operator supplies a stable installation UUID with `--source-installation-id`.
- The Adapter creates a fresh random `StreamEpochId` at every process start.
- `SourceIdentity` is `<SourceInstallationId>/<StreamEpochId>`.
- Adapter status, the realtime batch envelope, and every futures event expose this identity; Core and Collector require an exact match with the configured `openapi_source_identity`.
- The Raw payload, request context and metadata retain this identity for evidence linkage.

The epoch is intentionally process-scoped because the Adapter realtime queue and sequence counter are process-local. A process restart is therefore a new stream identity; the old checkpoint must not be reused. Before capture resumes, the operator must obtain the new Adapter identity, verify the source/installation association, identify eligible Raw coverage and perform the separately controlled Gate B bootstrap. There is no automatic zero cursor, checkpoint creation, reset or rebase.

The operator-provisioned UUID and Adapter-reported path/version/hash do not, by themselves, authenticate the OCX vendor binary. The previously observed local OCX metadata still does not prove that attribution. Gate C remains operationally PARTIAL until installation/provider evidence is independently established.
