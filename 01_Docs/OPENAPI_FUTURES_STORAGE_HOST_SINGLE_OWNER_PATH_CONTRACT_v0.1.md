# OpenAPI Futures Storage Host — Single Owner and Path Contract v0.1

작성일: 2026-12-06 KST

## 1. Status and decision

Design decision recorded; this is not operational activation or deployment authorization.

The contract resolves the ownership boundary for a future OpenAPI Futures Storage application. It deliberately does not select an unverified machine-specific absolute path. The existing Ops-relative path remains a disabled design placeholder until an operator approves the canonical Windows storage root and environment binding through a separate release record.

Legacy REST/Consumer DB is excluded from this OpenAPI Futures storage path: `runtime_data/market_capture/market_raw.sqlite3`. It must remain untouched and must never be migrated, repointed, or reused for the Futures cursor.

## 2. Evidence basis

- PR #207 HEAD `b80ea24c6340d07adff87ffcdf4cb891163f62d0`: Runtime owns the sole SQLiteStore connection, StoreSequenceAllocator, realtime backend and central StorageWriter. Host owns RunnerBinding task lifecycle and close callbacks only. Adapter lifecycle remains operator-owned; ConsumerRuntime is separate.
- PR #208 HEAD `fa9aab59449ae64bd46bfe419fbef0eee825db99`: existing `start_gateway.ps1` manages Adapter/Consumer only; Storage Runtime is a library, not an executable Ops entry point; no existing DB is proven to be the Futures Storage database.
- PR #209 HEAD `b25a0663199c12dbef8129a0a2437375ea4a9f1a`: fake-only composition and disabled config/preflight/status; config is not consumed by existing Gateway launchers; production DB/launcher integration is intentionally not implemented.
- PR #210 HEAD `b1d584bbc334b6392bf39442786e43ebfbdef434`: SourceIdentity is installation UUID + process StreamEpochId; sequence is process-local; managed installation UUID does not authenticate the vendor OCX binary.
- Issue #87 comment `7453837184`: Legacy DB is schema v0.1, 18 Raw rows, no SourceIdentity/AdapterSequence columns and no `source_cursor_checkpoint`; unsuitable for Futures cursor use.
- Issue #87 comment `7453861394`: Host-configured `runtime_data/storage_ingestion/storage_raw.sqlite3` was absent in the bounded inventory; no production DB path/owner/environment is established.

The references above are source facts. The ownership assignments below are the normative design decision for future work.

## 3. Single-owner decision

There must be one and only one composition root for the OpenAPI Futures Storage application.

### 3.1 Ownership matrix

| Concern | Sole owner | Prohibited duplicate ownership |
|---|---|---|
| Resolve/validate approved canonical root and environment binding | Future Ops composition root | Runtime, Host, Runner independently resolving config |
| Construct Provider/Client/Collector/Runner graph | Future Ops composition root | Host constructing Providers or transports |
| Supply immutable Storage config | Future Ops composition root | Collector/Runner deriving paths or identity |
| Create/open SQLite DB and sole SQLiteStore connection | StorageIngestionRuntime via injected Store factory | Ops script, Host, Collector, Runner, Consumer |
| Own allocator, realtime backend and central Writer | StorageIngestionRuntime | Host/Collector/Consumer creating secondary writer or connection |
| Own RunnerBinding start/stop and close callbacks | StorageIngestionHost | Runtime starting provider processes or Consumer lifecycle |
| Own Adapter process/login/registration | Existing operator-managed Adapter role | Storage Host or Consumer |
| Own REST/Consumer process and bridges | Existing Consumer application | Storage Host |
| Approve production activation, migration and cursor bootstrap | Operator through separate evidence/release gates | Configuration flag alone or automated startup |

### 3.2 Runtime and Store creation semantics

- Ops composition root resolves one validated `database_path` and passes it into `StorageIngestionConfig` before Runtime/Host construction.
- `StorageIngestionRuntime.start()` is the sole authorized location invoking its Store factory for that configured path.
- Store factory alone may create/open the SQLite file and establish the SQLite connection. It must reject Legacy DB aliasing, invalid roots, unapproved environment and unsupported schema state.
- Runtime owns that connection for its complete lifecycle and injects the one StorageWriter submit boundary into collectors.
- Host receives an already-composed Runtime and RunnerBindings. Host does not receive a DB path, open SQLite, initialize schema or execute checkpoint SQL.
- No second SQLite connection, direct Collector SQL, ad-hoc cursor file, or Consumer attachment is allowed.
- Host start success is lifecycle readiness only; it cannot satisfy migration, provider identity, checkpoint bootstrap or production approval.

## 4. Canonical path contract

### 4.1 Path classes

1. **Legacy excluded path:** `runtime_data/market_capture/market_raw.sqlite3` — historical REST/Consumer lineage, schema v0.1. Never target it from Futures Runtime.
2. **Existing disabled placeholder:** `runtime_data/storage_ingestion/storage_raw.sqlite3`, with sibling `runtime_data/storage_ingestion/raw_segments`. It remains design/preflight-only, `enabled=false`, `activation_authorized=false`, `mode=SYNTHETIC_ONLY`, and is not consumed by the current Gateway Launcher. Do not create/open it in the design phase.
3. **Future production target:** a separately operator-approved absolute Windows path under a dedicated storage root, outside the source checkout and outside `runtime_data/market_capture`. Its exact value is **UNSELECTED / NOT PROVEN**. Do not guess a drive/folder/service account.

The approved release record must bind environment name, canonical normalized path, volume identity, parent directory owner/ACL, free-space floor, backup destination and identity of the single operator-managed Host instance. DB filename is fixed as `storage_raw.sqlite3`; segment root is a sibling `raw_segments` directory. Both must be under the approved root and separate from the DB file.

### 4.2 Path validation requirements

Before Runtime construction, the composition root must:

- Require explicit environment selection; reject implicit production defaults.
- Resolve the root from reviewed operator configuration, normalize to canonical absolute form, and verify it is not the repository, its descendant, the Legacy DB parent, OS temp root, or an unapproved removable/network share.
- Verify final DB and segment paths remain descendants of the approved root after resolving existing components; reject dot segments, alternate rooted paths, unapproved UNC/network paths, symlinks, junctions and other reparse points.
- Compare final DB path against known forbidden Legacy/diagnostic DB paths using normalized path and filesystem identity checks where the target exists.
- Require the parent/root to exist and be operator-provisioned. Ops preflight must never create directories or DB files.
- If DB exists, do not treat it as fresh. Require Gate A identity/schema/backup/migration evidence and exact environment match. Never overwrite, truncate, auto-upgrade, or switch files on error.
- If DB is absent, creation remains prohibited until production activation and first-bootstrap gates are approved. Future Store factory must use exclusive/fail-if-exists-safe creation to avoid clobbering unexpected files.
- Reject ambiguity before opening SQLite. No fallback to Legacy DB, temp DB, in-memory DB or alternate path.

### 4.3 File lifecycle

- Store factory creates/opens the one DB only after all checks and release gates.
- Runtime owns the SQLite connection and closes it after Writer drain and session finalization.
- SQLite manages WAL/SHM. No component manually creates, deletes, renames, truncates or relocates sidecars.
- Segment writer is Runtime-owned and writes only under validated sibling `raw_segments`. The segment path is not the cursor DB and is not part of the Raw+checkpoint atomic transaction.
- Backup/recovery owner is the operator-approved storage procedure; no automatic cleanup/rotation is implied.

## 5. Immutable configuration contract

Future production configuration must explicitly define:

- `environment`: required; no implicit fallback.
- `enabled`: false by default.
- `activation_authorized`: false by default and independently approved.
- `database_path`: required canonical absolute path; no production placeholder.
- `realtime_root`: required sibling path under the same approved root.
- `schema_path`: pinned `04_Core/storage/schema_v0.2.sql`.
- `schema_version`: exactly `0.2`; Runtime rejects mismatch and never silently migrates v0.1.
- `openapi_source_identity`: exact reviewed value from approved SourceInstallationId + active StreamEpochId; cannot be null at Runtime start.
- `collector_id`: `kiwoom-openapi-windows-futures`, subject to owner confirmation.
- Writer running before Runner polling; Runner stopped/drained before Writer stop; session finalized before Store close.
- `execution_enabled=false` and `orders_authorized=false`; this Host has no order path.

Configuration is a declaration, not approval. No `enabled=true` edit may bypass Gates A/B/C or production release.

## 6. Startup and shutdown contract

### Startup

1. Operator approves the specific run: environment, target path, source identity/epoch, schema/migration state, bootstrap evidence and maintenance window.
2. Ops composition root loads one config snapshot and validates integrity/version plus path/source invariants; it does not open/create the DB.
3. Composition root constructs Adapter client dependency and Collector/Runner graph without polling or DB access.
4. Composition root constructs Runtime with approved immutable DB path, schema v0.2, source identity and collector ID.
5. Host starts Runtime. Runtime Store factory opens the one DB connection, validates schema and resolves the already-existing checkpoint. Missing checkpoint fails closed.
6. Runtime creates/starts the sole Writer and injects its submit callback into Collector.
7. Only after Runtime is RUNNING may Host start RunnerBinding.
8. Runner may poll only after source identity and checkpoint are resolved. No identity/cursor bootstrap is inferred from first poll.

### Shutdown

1. Host closes intake and cancels/awaits Runner tasks.
2. Host invokes RunnerBinding close callbacks and closes the Adapter client binding only; it does not stop the operator-owned Adapter process.
3. Runtime rejects new intake and drains accepted Writer work.
4. Runtime finalizes capture session.
5. Runtime closes realtime backend and sole Store connection.
6. Host reports stopped only when owned bindings and Runtime shutdown complete; failure remains visible and fail-closed.

## 7. Fail-closed matrix

| Condition | Required behavior |
|---|---|
| Config missing/invalid or environment ambiguous | Do not construct/start Host |
| DB path absent but activation/gates absent | Do not create root or DB |
| DB exists but identity/environment unverified | Do not open SQLite |
| Path resolves to Legacy/diagnostic DB or alias | Hard fail; no fallback |
| Reparse-point escape or unsupported volume | Hard fail before Store factory |
| Existing schema v0.1 or unknown schema | Gate A required; no implicit migration |
| Schema v0.2 but checkpoint missing | Fail before capture session/Runner polling; Gate B required |
| Source identity null/mismatch/epoch changed | Fail before polling; never reuse another epoch checkpoint |
| Sequence reset/overflow/regression/continuity unknown | Stop ingestion; new identity and explicit Gate B ceremony required |
| Disk reserve insufficient or effective ACL unproven | Do not start Writer |
| Store/Writer/Host startup or shutdown failure | Roll back owned resources; do not poll/continue |
| Consumer unavailable/config differs | No effect on Storage Host; do not create shared lifecycle |

## 8. Gates and current state

- Gate A — DB provenance/migration/backup/rollback: **BLOCKED**. No actual Futures production DB path/environment identified; no approved migration script, staged result or rollback signoff.
- Gate B — explicit source cursor bootstrap: **BLOCKED**. No Raw evidence proves last persisted Adapter sequence for exact SourceIdentity; no initial cursor is eligible; zero is not inferred.
- Gate C — provider/Adapter identity and continuity: **PARTIAL / NOT PROVEN**. PR #210 defines installation UUID + process epoch, but actual installation value/provenance, provider binary attribution and restart continuity evidence remain incomplete.
- Storage Host operational wiring: **NOT IMPLEMENTED / NOT AUTHORIZED**. PR #209 is synthetic-only; existing Gateway Launcher is not wired.
- Canonical production path: **NOT SELECTED / NOT PROVEN**.
- Single creator boundary (design): **DECIDED** — Ops composition root supplies the path; Runtime Store factory alone creates/opens DB; Host owns Runtime/Runner lifecycle only.

No operational activation is authorized by this document.

## 9. Minimal implementation sequence

1. Keep this as the design decision; do not edit the existing Gateway Launcher or production config now.
2. A future separate PR may add production composition root only after canonical root/environment and SourceIdentity release evidence are approved; preserve synthetic fake-only boundaries.
3. Add path-contract unit tests for forbidden Legacy path, normalized aliases, reparse-point escapes, missing root, existing/unversioned DB, fail-if-exists race and environment mismatch. Tests use temp directories only.
4. Add Ops preflight that reports path/config readiness without opening DB/WAL/SHM, creating directories, changing ACLs, launching processes, or contacting Adapter/Consumer.
5. Obtain owner Windows exact-HEAD validation before separate production launcher integration review.
6. Treat launcher wiring, DB creation, migration, bootstrap and live polling as separate approvals, each gated by A/B/C and a specific run approval.

Do not add scheduler, watchdog, service manager, REST bridge, new DB or parallel Storage owner.

## 10. Explicit non-actions

- No Legacy DB open/read/write/copy/move/hash/backup/migration.
- No production DB path guessed or created.
- No directories, DB, WAL/SHM or segments created.
- No Host/Runtime/Adapter/Consumer process started/stopped/restarted.
- No Adapter login, subscription, provider polling, OAuth or credential access.
- No checkpoint bootstrap, zero seed, migration, schema marker edit or cursor reset/rebase.
- No Gateway Launcher, Main, official config or PR #207/#209/#210 implementation edits.
- No GitHub Actions, PR merge/retarget/Ready transition, branch/worktree cleanup.
- No order/trading execution.

## 11. Design acceptance checklist

- [x] One DB creator: Runtime Store factory only.
- [x] One DB connection owner: Runtime.
- [x] Host ownership limited to lifecycle bindings.
- [x] Ops composition root owns path resolution/config injection, not DB creation.
- [x] Consumer and Adapter process ownership remain independent.
- [x] Legacy DB explicitly excluded.
- [x] Placeholder separated from operational target.
- [x] Production absolute path deliberately left unselected pending operator evidence.
- [x] Gates A/B/C retained as independent activation blockers.