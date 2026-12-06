# OpenAPI Futures Storage Host — Path Validation Tests and Composition Root Spec v0.1

작성일: 2026-12-06 KST
Status: Draft implementation specification; no production activation.
Parent decision: PR #212 / `16839efbef7e61bb81641b0a4d9950536482bcd0`.

## 1. Purpose and boundary

This specification converts the PR #212 single-owner/path decision into a bounded implementation/test plan. It does not implement runtime code, choose an actual machine-specific production path, create directories/databases, attach a DB, run migrations/bootstrap, or wire the Gateway Launcher.

Existing validated code remains the baseline: PR #207 Runtime/Writer, PR #209 fake-only composition + disabled Ops preflight/status, and PR #210 Adapter identity/epoch contract. Reuse those results; do not repeat their broad suites solely for this document.

## 2. Source-grounded implementation observations

- `StorageIngestionConfig` accepts explicit DB/schema/segment paths and does not resolve environment configuration itself.
- `StorageIngestionRuntime.start()` invokes `store_factory(cfg.database_path)` before schema/version/checkpoint validation. Therefore production path/environment validation MUST finish before Runtime.start and before the Store factory is invoked.
- Runtime owns the one SQLiteStore connection, allocator, realtime backend and central Writer.
- Host starts Runtime before RunnerBinding and owns Runner task/close callback lifecycle. It does not own DB access or Adapter process lifecycle.
- PR #209 synthetic factory restricts the disposable root to a pre-existing directory under OS temp and rejects the real OpenApiWindowsClient; do not weaken or repurpose that fake-only factory.
- PR #209's disabled Ops config path is a repo-relative placeholder; preflight/status do not open SQLite or create paths; current Gateway launchers do not consume it.
- Schema v0.2 is a full fresh-database schema, not a v0.1 migration. Gate A migration remains separate.
- PR #210 source identity is installation UUID + process epoch. The epoch changes on process restart; old checkpoint must not be reused across a new identity epoch.

## 3. Composition Root contract

Proposed module (future implementation, exact package path subject to repository review):
`04_Core/src/ai_kiwoom_gateway/runtime/openapi_futures_application.py`

Proposed public API:

```python
def compose_openapi_futures_storage_application(
    *,
    approved_config: ApprovedStorageHostConfig,
    adapter_client: OpenApiFuturesClientProtocol,
    release_evidence: StorageReleaseEvidence,
) -> OpenApiFuturesStorageApplication:
    ...
```

The API above is a design signature, not existing code. It must be implemented separately from `compose_synthetic_openapi_storage_application`.

### 3.1 Input data (immutable)

`ApprovedStorageHostConfig` must be a frozen/immutable validated object containing:

- `environment`: explicit enum; no inferred default and no implicit production fallback.
- `approved_storage_root`: canonical absolute Windows path obtained from an operator-reviewed release record.
- `database_path`: derived only as `<approved_storage_root>\\storage_raw.sqlite3`; caller must not pass a second unrelated path.
- `realtime_root`: derived only as `<approved_storage_root>\\raw_segments`.
- `schema_path` and `schema_version`: pinned to reviewed schema v0.2, with repository SHA verification.
- `source_identity`: exact non-empty `SourceInstallationId/StreamEpochId`, validated against the live Adapter identity before any poll.
- `collector_id`: exact logical identifier `kiwoom-openapi-windows-futures` after owner sign-off.
- queue/sequence/disk reserve settings and `host_instance_id`.
- approved volume identity, expected storage-root owner/ACL policy, backup target/owner, and release-evidence identifiers.

Secrets, REST tokens, app keys, private provider credentials and raw payloads must not be embedded in this config.

### 3.2 Composition Root responsibilities

1. Parse one config snapshot and reject unknown/missing fields, unsupported version, duplicate keys, invalid types, or any conflicting security flags.
2. Verify explicit environment and release evidence. Config flags alone do not constitute authorization.
3. Call a pure path validator. It may inspect directory/file metadata and filesystem identity, but MUST NOT open SQLite or touch WAL/SHM.
4. Verify the exact schema file path and pinned Git blob/SHA values.
5. Verify the Adapter's status identity equals the approved `source_identity` before Runner can poll. Do not trigger login or subscription in this step; Adapter process/login remains operator-owned.
6. Build the OpenAPI Futures Collector and Runner using explicit dependencies. Composition itself performs no DB open, network poll, directory creation or process creation.
7. Build Runtime from the validated immutable DB/schema/segment config and inject only the single Runtime Writer submit method into Collector.
8. Build Host with Runtime plus one named OpenAPI RunnerBinding. Host does not resolve config or paths.
9. Return an inert application object. A separate authorized start operation invokes Host.start; composition does not auto-start.

### 3.3 Sole DB creator and Store Factory boundary

- `StorageIngestionRuntime` remains the only DB connection owner and calls one injected Store Factory.
- The Store Factory is the only authorized DB-file creator/opener. It receives a validated path token/capability produced by the path validator; a raw arbitrary path string is insufficient for production mode.
- Production Store Factory must fail if the DB file appears between validation and creation. Use exclusive create semantics for a new DB, then open that exact file without overwrite/truncate. If SQLite API cannot atomically create and retain the same connection under exclusive semantics, implementation must use an OS-level exclusive file handle/creation guard and then bind SQLite to the verified file; do not approximate with a racy `exists()` check.
- Existing DBs are not 'fresh'. Opening one requires independent Gate A approval, path/file identity match, schema v0.2 state and backup/migration evidence. No implicit migration.
- Any DB identity/path mismatch after file open must close immediately and fail; no alternate path fallback.
- Host, Ops scripts, Collector, Runner, Consumer and Adapter must never call the Store Factory or `sqlite3.connect` for this database.

### 3.4 Application object

Proposed handle exposes only:

- `start()` — requires the already-validated run authorization object; starts Host exactly once.
- `stop()` — delegates to Host; waits Runner close/drain, Runtime Writer drain, session finalize and sole Store close.
- sanitized `health_snapshot` — lifecycle/readiness only; do not expose absolute paths, payloads or credentials.

No `restart()`, automatic bootstrap, fallback DB, automatic migration or automatic Adapter process control API is included.

## 4. Pure path validator contract

Proposed module: `04_Core/src/ai_kiwoom_gateway/runtime/storage_path_policy.py`.

Proposed function:

```python
def validate_storage_target(
    *,
    environment: StorageEnvironment,
    approved_root: str | Path,
    repository_root: str | Path,
    forbidden_database_paths: Sequence[str | Path],
    expected_volume_identity: str,
    require_existing_root: bool = True,
) -> ValidatedStorageTarget:
    ...
```

Pure means no DB connection, no file creation, no ACL mutation and no process/network action. It may use read-only path canonicalization, stat/volume metadata and existing-component reparse-point inspection.

Required invariants:

- Windows absolute local path only unless a separate network-storage approval exists; reject relative, drive-relative, UNC and device namespace paths by default.
- Reject empty path, NUL/control characters, `.`/`..`, invalid components, trailing-dot/space ambiguity and reserved device names.
- Canonicalize case-insensitively with Windows path semantics; compare final resolved DB path and existing file identity against every forbidden Legacy/diagnostic path.
- Require root to exist and be a directory; never create it during preflight.
- Require root outside repository checkout and outside all forbidden data roots, including `runtime_data/market_capture` and validation artifact roots.
- Walk each existing path component and reject reparse points/junctions/symlinks. Verify resolved final path still descends from canonical approved root.
- Reject a path whose volume identity differs from the approved volume identity or whose volume is unavailable/unrecognized.
- Derive DB and segment paths from root; do not accept independently overrideable DB/segment paths.
- DB absent is a state, not permission to create. DB present is a state, not permission to open.
- Return a typed immutable result with canonical root, DB path, segment path, volume identity, existence flags and validation evidence. Do not include secrets.

ACL/effective access is a distinct preflight requirement. Reading inherited ACL entries is metadata only and does not prove the actual future process token can write. No write probe is permitted in preflight; effective access must be verified through approved principal/token evidence or a separate isolated provisioning check.

## 5. Test specification

### 5.1 Immediately implementable pure tests (temporary directories only)

Test file: `08_Tests/unit/runtime/test_storage_path_policy.py`.

| ID | Case | Expected result | Side effect constraint |
|---|---|---|---|
| P01 | Valid existing temp root on expected test volume | returns canonical derived DB + segment paths | no DB/dir creation |
| P02 | Relative root | reject | no FS mutation |
| P03 | Drive-relative path (e.g. `D:folder`) | reject | no FS mutation |
| P04 | UNC/network/device path without allow-list approval | reject | no network access |
| P05 | Root does not exist | reject | do not create root |
| P06 | Root is a file, not directory | reject | no mutation |
| P07 | Root inside repository | reject | no mutation |
| P08 | Root equal to/inside forbidden Legacy root | reject | no DB open |
| P09 | DB target aliases forbidden Legacy path after normalization/case folding | reject | no file open/hash |
| P10 | Dot-segment traversal | reject | no mutation |
| P11 | Existing symlink/junction/reparse point in root ancestry | reject | no follow-through |
| P12 | Final resolved target escapes approved root | reject | no mutation |
| P13 | Volume identity mismatch | reject | no DB open |
| P14 | Missing expected volume identity | reject | no DB open |
| P15 | DB already exists | return `EXISTS_REQUIRES_GATE_A`, not ready | do not open DB |
| P16 | DB absent under valid root | return `ABSENT_REQUIRES_ACTIVATION`, not ready | do not create DB |
| P17 | DB filename override or independent segment path supplied | reject | derived paths only |
| P18 | Segment root resolves outside storage root | reject | no directory creation |
| P19 | Duplicate/ambiguous configuration keys or unknown environment | reject | config parse only |
| P20 | Legacy DB path supplied by test fixture | reject | never inspect its contents |

All tests use `tmp_path` and synthetic fake volume/path identity providers. Windows-specific reparse-point tests may be marked with explicit platform skip where not supported, but must have a separate Windows owner validation.

### 5.2 Composition Root unit tests (fake dependencies, no SQLite/network/process)

Test file: `08_Tests/unit/runtime/test_openapi_futures_application.py`.

- C01: valid immutable config builds exactly one Runtime and one Host.
- C02: composition calls path validator before constructing Runtime.
- C03: composition never invokes Store Factory, opens SQLite, creates directories or creates processes.
- C04: Host receives an already-constructed Runtime and exactly one OpenAPI RunnerBinding.
- C05: no ConsumerRuntime/REST bridge is imported or registered by this application.
- C06: no Adapter process start/login/registration operation is invoked.
- C07: missing/invalid path approval prevents Runtime/Host construction.
- C08: missing/null source identity prevents Runtime/Host construction.
- C09: Adapter reported SourceIdentity mismatch prevents application from being startable.
- C10: schema pin mismatch prevents Runtime/Host construction.
- C11: DB existing state requires Gate A token; absence fails before Store Factory.
- C12: DB absent state requires explicit first-create release token; absence fails before Store Factory.
- C13: same config snapshot is used from validation through Runtime creation; no second read/race of config file.
- C14: returned application is inert; no Host.start called during composition.

### 5.3 Store Factory boundary tests (temporary DB only; future production code)

Test file: `08_Tests/unit/storage/test_exclusive_store_factory.py`.

- F01: no validated capability/token => cannot create/open DB.
- F02: target created by another actor after preflight => exclusive create fails; existing file preserved byte-for-byte.
- F03: target already exists => fail unless explicit Gate A existing-DB capability is supplied.
- F04: existing DB version 0.1 => reject; do not invoke schema v0.2 full-schema initializer as migration.
- F05: unknown/unversioned non-empty DB => reject without destructive action.
- F06: fresh test DB created only under disposable temp root and exact canonical path.
- F07: only one SQLite connection is created; allocator/backend/Writer share the Runtime Store connection.
- F08: any post-open identity mismatch closes connection and fails before Host Runner start.
- F09: no fallback/alternate/temp DB path on any error.
- F10: on Runtime startup failure, Writer/session/Store resources are closed according to existing rollback semantics.

These tests are implementation acceptance criteria. They have not been written or executed by this documentation-only change.

### 5.4 Regression tests to reuse (do not duplicate)

Use existing PR #207/209 synthetic tests after implementing the separate production composition path:

- `08_Tests/integration/test_synthetic_application_composition.py`
- `08_Tests/integration/test_storage_ingestion_host.py`
- `08_Tests/integration/test_storage_ingestion_runtime.py`
- `08_Tests/unit/storage/test_source_cursor_checkpoint_atomic.py`
- `08_Tests/unit/runtime/test_openapi_futures_runner.py`

Prior reported results remain tied to their exact historical HEADs; they do not validate any new implementation HEAD.

## 6. Preflight vs activation separation

| Phase | Allowed | Forbidden | Result label |
|---|---|---|---|
| Design/config validation | parse config, schema pin, pure path/volume/ACL metadata | create dir/DB, DB/WAL/SHM open, process/network | `PREFLIGHT_ONLY` |
| Isolated path tests | synthetic temp directories, fake metadata providers | Legacy path access, production root access, real Adapter/Consumer | `SYNTHETIC_TEST_PASS` |
| New DB creation | only post Gate A/B/C + separate run approval; Store Factory exclusive create | automatic first boot or fallback creation | `CREATED_UNDER_APPROVAL` |
| Existing DB attachment | only approved exact DB identity/schema + Gate A | migration on startup, implicit attach | `ATTACHED_UNDER_APPROVAL` |
| Live Runner polling | only after Host/Runtime ready, identity match, existing checkpoint and operation approval | poll before Writer/checkpoint ready | `RUNNING_APPROVED` |

Do not collapse these statuses. A pure path validator PASS does not imply disk ACL effective write access, DB readiness, checkpoint readiness or production approval.

## 7. Required evidence object for future production release

Before production path selection/creation is considered, the owner must provide a reviewable, non-secret record containing:

- environment identifier and approved storage root/path;
- volume identity and filesystem type;
- exact root owner and ACL snapshot plus evidence of effective access for the actual Host process identity;
- DB file presence/absence and if present filesystem identity, size and timestamps (metadata only before Gate A);
- backup/recovery location, method, owner and restore authority;
- selected Host run identity and single-instance/duplicate-start policy;
- schema version and Gate A approval (if existing DB);
- PR #210 SourceInstallationId evidence + current StreamEpochId + actual provider/OCX attribution (Gate C);
- Raw manifest proof of last already-persisted Adapter sequence for exact identity + approved collector ID (Gate B);
- explicit creation/attach run approval and rollback owner.

No secrets, API keys, tokens or raw market payloads belong in this evidence record.

## 8. Implementation sequence — minimum

1. Implement `storage_path_policy.py` and P01–P20 tests only. This can be done against synthetic temp roots without knowing the production absolute path.
2. Implement inert production Composition Root with fake dependencies and C01–C14 tests; do not wire Ops Launcher.
3. Implement Store Factory capability/exclusive-create boundary and F01–F10 temp DB tests; retain Gate A/B/C guards.
4. Owner runs focused Windows PowerShell/Python 3.12 validation at exact HEAD in an isolated worktree; record command, version, exact counts, exit status and clean state.
5. Only after canonical root and release evidence exist, submit a separate Ops integration proposal. Launcher wiring, real DB creation/attach, migration, checkpoint bootstrap and live polling each require distinct approval.

Do not add services, schedulers, watchdogs, a second Storage Host, Consumer integration, or a new data repository.

## 9. Explicit non-actions for this specification

- No path value invented or production root probed.
- No directory/database/WAL/SHM/segment created/opened/copied/hashed/moved.
- No migration, checkpoint seed, zero bootstrap or schema marker edit.
- No Adapter/Consumer lifecycle, login, subscription, polling, provider request or credential access.
- No existing Gateway Launcher/config or PR #207/#209/#210 implementation changes.
- No Main edits, GitHub Actions, PR merge/retarget/Ready transition, branch/worktree cleanup.
- No trading/order path or execution enablement.