# APSW Dependency, Store Adapter and Gate N Evidence Contract

작성일: 2026-12-06 (KST)
Status: EVIDENCE CONTRACT / NO PRODUCTION APPROVAL
Baseline: PR #219 HEAD `f9813a2b2b930577d2c5321a17aea014cd477239`

## 1. Current verified baseline

- Owner Windows validation at PR #219 HEAD `f9813a2b2b930577d2c5321a17aea014cd477239`: 17 passed, 0 failed.
- Reported environment: Windows, Python 3.12.10 x64, pytest 9.2.0, APSW 3.54.1.0, APSW-linked SQLite 3.54.1.
- The tests are synthetic API/connection-boundary tests. A test-only facade wraps one APSW connection and exercises actual SQLiteStore and StoreSequenceAllocator methods.
- Production SQLiteStore still imports stdlib sqlite3, opens with sqlite3.connect(), installs sqlite3.Row, binds sqlite3.Binary(), catches sqlite3.Error and uses sqlite3.Connection.executescript().
- StoreSequenceAllocator also imports sqlite3 and catches sqlite3.Error.
- No production APSW adapter exists and no production migration is approved.


## 2A. Owner Windows installation evidence — 2026-12-06

Source: owner-provided PowerShell transcript from detached worktree `wt-apsw-store-boundary-validation-v1`. The transcript reports:

- Python: CPython 3.12.10, MSC v.1943, 64-bit AMD64; executable under the user's Python312 installation.
- Platform: Windows 11 build family 10.0.26100.
- Distribution: package name `apsw`, version `3.54.1.0`, installer metadata `pip`.
- `direct_url.json`: absent (`None`). This does not identify the index or download URL used by pip.
- Imported extension: `__init__.cp312-win_amd64.pyd`; extension filename supports the CPython 3.12 Windows AMD64 compatibility tuple for this installed module.
- APSW reports version `3.54.1.0`, linked SQLite `3.54.1`, and VFS names `win32`, `memdb`, `win32-longpath-none`, `win32-none`, `win32-longpath`.
- Compile options report MSVC compiler `msvc-1951`, `THREADSAFE=1`, `MUTEX_W32`, `ENABLE_SETLK_TIMEOUT`, and the other options recorded in the submitted transcript.
- Installed extension SHA256: `__init__.cp312-win_amd64.pyd` = `285d4aac7467b7e5130f1bfac349600953ffa7fb46655c1c8d985b783a37eaa4`; `_unicode.cp312-win_amd64.pyd` = `49058e36542120870ea42a0b88b82edd6ccbc7fb67add22c7479fe40d3facdf4`.
- `pip cache list apsw` reported `No locally built wheels cached.`

### Evidence interpretation

This establishes installed-runtime identity and hashes of the installed extension binaries. It does **not** establish the original wheel filename, wheel SHA256, package index/origin, whether the wheel was downloaded from PyPI or another index, nor a reproducible hash-pinned installation. Installed-file SHA256 values are not substitutes for wheel SHA256 values. APSW dependency approval therefore remains **UNVERIFIED / NOT APPROVED**.

## 2. Dependency decision — not approved

Observed runtime versions are feasibility evidence only. They do not establish the downloaded wheel origin, integrity, ABI suitability or reproducible deployment.

Before adding APSW to a production dependency lock or install path, record:
1. Exact distribution version and selected wheel filename.
2. Download origin: configured package index identity/URL (redact credentials), or official release/source URL.
3. SHA256 computed from the actual wheel file. Do not substitute installed module hashes or RECORD hashes.
4. Wheel compatibility tags and target tuple: CPython 3.12, Windows x64 (`win_amd64`) for the currently tested deployment, plus Python implementation/version and architecture.
5. Installed distribution metadata, module path, APSW version, linked SQLite version, VFS name and relevant compile options.
6. Reproducible installation command using an approved index/source and hash-checking mode.
7. License, security/update policy and supported deployment architecture.
8. Explicit policy for the APSW-linked SQLite version, distinct from stdlib SQLite. Current reported versions differ: 3.54.1 vs 3.49.1.

No install, upgrade, dependency-file edit or packaging approval is included here. Without the actual wheel and origin evidence, dependency status remains UNVERIFIED.


## 2B. Follow-up pip configuration and wheel-tag evidence — 2026-12-06

Source: owner-provided PowerShell transcript from the same Windows validation environment.

Observed:
- `python -m pip config debug` filtered for index-url/extra-index-url produced no output. This establishes only that the filtered command emitted no matching configuration lines; it does not prove which index supplied the already-installed package. Environment variables, pip defaults, a previous install session, or other configuration sources are not ruled out by this output.
- `pip show apsw` confirms installed metadata: Name `apsw`, Version `3.54.1.0`, Summary `Another Python SQLite Wrapper`, project homepage `https://github.com/rogerbinns/apsw`, License metadata `any-OSI`, and no listed Requires/Required-by dependencies.
- Installed `WHEEL` metadata reports:
  - Wheel-Version: `1.0`
  - Generator: `setuptools (84.0.0)`
  - Root-Is-Purelib: `false`
  - Tag: `cp312-cp312-win_amd64`

Interpretation:
- The installed distribution metadata is consistent with a CPython 3.12 Windows AMD64 binary wheel.
- The WHEEL metadata does not contain the original wheel filename, wheel digest, package index, download URL or a cryptographic link between the installed files and a trusted publisher artifact.
- The earlier `direct_url.json=None` and empty local pip wheel cache remain unchanged.
- Therefore, ABI/installed-tag evidence is now **CONFIRMED for this installed environment**, but wheel provenance and original wheel SHA256 remain **UNKNOWN**. APSW production dependency approval remains **NOT APPROVED**.

No dependency pin, install, upgrade, runtime change or production DB access was performed.


## 2C. Official PyPI wheel and provenance evidence — 2026-12-06

Source: official PyPI release record for APSW 3.54.1.0:
- Release page: https://pypi.org/project/apsw/3.54.1.0/
- Exact artifact: `apsw-3.54.1.0-cp312-cp312-win_amd64.whl`
- Platform tag: CPython 3.12 / CPython 3.12 ABI / Windows x86-64 (`cp312-cp312-win_amd64`)
- Artifact upload date shown by PyPI: 2026-10-19
- Official download URL: https://files.pythonhosted.org/packages/b2/78/524a435d6d5638f19b3222d2da3e8bc3fb9802e669376d3b92ecb6278927/apsw-3.54.1.0-cp312-cp312-win_amd64.whl
- PyPI SHA256: `c145762714b42b352a746c2677c2dc2efb627990ca1c30218bc049ed0cbb8775`
- PyPI BLAKE2b-256: `e378cdddebd34b9cbe66466dad0f657f09d5d836f5ffc1cfb622b1dc6930cfa2`
- PyPI reports Trusted Publishing = Yes and uploaded via `twine/7.0.0 CPython/3.13.14`.
- PyPI provenance attestation says it was signed by GitHub Actions and verified by PyPI on 2026-10-19.
- Publishing repository: `rogerbinns/apsw`
- Publishing commit: `ef3c772de3346db20e8c1ff7f8c70c689715f8e2`
- Publishing workflow: `.github/workflows/build-pypi.yml` at that commit.

### Evidence boundary and remaining integrity check

This official PyPI record establishes the expected checksum and publisher provenance for the named artifact. It does not retroactively prove that the already-installed APSW binaries came from this wheel; the original installation source remains unknown because the environment has no `direct_url.json` and no cached wheel.

To complete byte-for-byte verification, the owner must download the exact official file into an isolated evidence directory, calculate SHA256 locally, and compare it with the PyPI value above. Do not install it or replace the current environment during this check. Until that local comparison is recorded, classify official artifact provenance as VERIFIED, but owner-side downloaded artifact integrity as PENDING.


## 2D. Failed owner download attempt — URL correction required — 2026-12-06

Owner attempted to download the artifact using an earlier assistant-supplied URL containing the path prefix:
`/packages/b2/78/524a435d6d5638f19b3222d2da3e8bc3fb9802e669376d3b92ecb6278927/`

The request returned HTTP 404 / `NoSuchKey`; no wheel was created at the target path. The subsequent `Get-FileHash` failed with path-not-found. The displayed `ACTUAL=1dcec25456335f19bd959f0e892af2d47cc32b0a` is not a wheel digest and coincidentally matches a previously known Git commit SHA. The final `APSW_OFFICIAL_WHEEL_SHA256=PASS` line was printed after the thrown exception and is not a valid success signal.

Correction from the official PyPI release page:
- Actual PyPI link target for the selected wheel is:
  `https://files.pythonhosted.org/packages/e3/78/cdddebd34b9cbe66466dad0f657f09d5d836f5ffc1cfb622b1dc6930cfa5/apsw-3.54.1.0-cp312-cp312-win_amd64.whl`
- Expected SHA256 remains:
  `c145762714b42b352a746c2677c2dc2efb627990ca1c30218bc049ed0cbb8775`
- Expected BLAKE2b-256:
  `e378cdddebd34b9cbe66466dad0f657f09d5d836f5ffc1cfb622b1dc6930cfa2`

Status: Official PyPI artifact metadata/provenance is established; owner-side download and digest verification remains PENDING. No mismatch has been demonstrated because no file was downloaded. Do not record PASS.


## 2E. Owner-side official wheel checksum verification — 2026-12-06

Source: owner-provided PowerShell transcript from worktree `wt-apsw-store-boundary-validation-v1`.

Observed:
- Exact local file: `C:\Users\CJE\Downloads\apsw-3.54.1.0-cp312-cp312-win_amd64.whl`
- Expected PyPI SHA256: `c145762714b42b352a746c2677c2dc2efb627990ca1c30218bc049ed0cbb8775`
- Locally computed SHA256 using PowerShell `Get-FileHash -Algorithm SHA256`: `c145762714b42b352a746c2677c2dc2efb627990ca1c30218bc049ed0cbb8775`
- Owner comparison completed without exception and emitted `APSW_OFFICIAL_WHEEL_SHA256=PASS`.

Interpretation:
- **Downloaded artifact byte integrity: PASS** — the downloaded wheel bytes match the SHA256 published by PyPI for the exact CPython 3.12 / Windows x64 wheel.
- Together with the official PyPI release/provenance record in §2C, this verifies the provenance/integrity of this separately downloaded artifact to the extent represented by PyPI's published checksum and attestation.
- This does **not** retroactively prove that the APSW binary already installed in the Python environment was installed from this exact wheel. The original installed-package source remains unknown because `direct_url.json` was absent and no cached wheel was present.
- This checksum result does not by itself approve APSW for production dependency use, implement the production adapter, or pass Gate N / Gate A.

No installation, environment replacement, dependency pin, production DB access, runtime activation or workflow execution was performed.

## 3. Production adapter contract

The production adapter must be a maintained component, not the PR #219 test facade.

- One physical APSW connection only. No secondary stdlib connection, path reopen, hidden connection or alternate database fallback.
- A small project-owned DB protocol for connection, cursor, row and error behavior. Store and Allocator consume that protocol rather than importing APSW.
- Row preserves integer and column-name access, keys/length, stable column order and NULL behavior.
- BLOB binding uses immutable bytes/bytes-like input with tested round-trip equality and digest preservation. Production APSW path must not depend on sqlite3.Binary.
- APSW exceptions are translated at the adapter boundary into a project-owned database exception caught by Store. Preserve the original exception as `__cause__` and retain busy/locked/constraint distinctions.
- Cursor rowcount must reliably report affected rows for CAS updates; unavailable or ambiguous metadata fails closed.
- Busy timeout, foreign_keys, journal_mode, synchronous and transaction policy are applied and read back explicitly.
- BEGIN IMMEDIATE, commit, rollback, active-transaction and use-after-close behavior are tested.
- Exactly one owner closes the connection. The adapter must never CloseHandle() a HANDLE owned by SQLite/APSW.
- An eventual production composition must prevent `SQLiteStore.open()` from bypassing the approved new-database factory.

### executescript contract discrepancy

PR #219 tests reproduce the observed stdlib sqlite3.executescript() behavior used by today's Store: completed statements may remain after a later statement fails when no explicit transaction wraps the script.

The earlier adapter design requires schema execution as one defined transaction with no partial schema on failure. These are different contracts. Before production adapter implementation:
1. Decide whether to preserve legacy executescript behavior or intentionally strengthen schema initialization to an explicit atomic transaction.
2. If strengthening, specify transaction ownership, PRAGMA ordering (journal_mode cannot change inside a transaction), rollback behavior, metrics behavior and retry semantics.
3. Add paired stdlib/adapter tests for the chosen contract, including WAL PRAGMA outside the transaction and failure after an earlier DDL statement.
4. Do not silently claim both behaviors are equivalent.


## 3A. Concrete production Store coupling inventory — reviewed 2026-12-06

Source files reviewed from `feat/apsw-store-api-compat-tests-20261206`:
- `04_Core/src/ai_kiwoom_gateway/storage/sqlite_store.py`
- `04_Core/src/ai_kiwoom_gateway/storage/sequence_allocator.py`
- Existing synthetic parity test: `08_Tests/unit/storage/test_apsw_store_api_compat.py`

Observed production coupling in `SQLiteStore`:
- Constructor annotation is `sqlite3.Connection`; `open()` creates the connection with `sqlite3.connect()` and assigns `sqlite3.Row`.
- Schema initialization invokes `connection.executescript()`, commits, catches `sqlite3.Error`, rolls back and wraps the error as `StorageError`.
- Raw payload binding invokes `sqlite3.Binary(capture.payload_raw)`; row return annotations expose `sqlite3.Row`.
- Store read/write methods depend on `execute()`, cursor `rowcount`, `fetchone()`, `fetchall()`, `commit()`, `rollback()`, and `close()`.
- Source cursor persistence explicitly uses `BEGIN IMMEDIATE`, compares named row values, inserts Raw, applies a compare-and-set UPDATE, and requires `rowcount == 1` before commit. Failure must roll back both Raw and cursor.
- Metrics success/failure are recorded around commit/rollback paths; adapter translation must preserve the Store-visible error hierarchy and original APSW exception as cause.

Observed production coupling in `StoreSequenceAllocator`:
- Constructor annotation is `sqlite3.Connection`; it stores the injected connection.
- `_reserve_range()` uses `connection.cursor()`, cursor `execute()/fetchone()`, `BEGIN IMMEDIATE`, connection `commit()/rollback()`, and catches `sqlite3.Error`.
- Store and allocator must receive the identical adapter connection object; a second connection or path-based reopen violates the single-connection design.

### Required narrow adapter surface (contract, not implementation)

1. Connection protocol: `execute(sql, bindings)`, `cursor()`, `commit()`, `rollback()`, `executescript(script)`, `close()`, and a reliable transaction-state query for validation/cleanup. Every call delegates to exactly one owned APSW connection.
2. Cursor protocol: `execute()` returns a cursor-compatible object; `fetchone()`, `fetchall()`, and a reliable affected-row `rowcount` are required. Do not derive CAS success from total connection changes when triggers or prior statements could make it ambiguous.
3. Row contract: integer and column-name indexing, stable column order, `keys()`, `len()`, iteration, NULL behavior and byte-preserving BLOB values.
4. Exception contract: translate all APSW operational failures that the Store currently catches into one project-owned database exception type caught at Store/Allocator boundaries; retain the native APSW exception as `__cause__`. Preserve constraint versus busy/locked classification for policy decisions.
5. Binary contract: accept the current `sqlite3.Binary()` memoryview input during compatibility transition, and preserve exact bytes/hash. The final adapter should expose a project-owned BLOB binder so production modules no longer import sqlite3.
6. Transaction contract: explicit `BEGIN IMMEDIATE`, commit, rollback, failure while a transaction is active, and autocommit-state checks must be deterministic. A failed CAS must leave no Raw row and must not advance the source cursor.
7. Lifetime contract: Store and allocator share the exact same connection object; one owner closes it exactly once; every operation after close fails deterministically.
8. Composition contract: production `SQLiteStore.open()` must not bypass the approved new-database factory. Runtime/Writer activation is outside this work item.

### Schema-script behavior decision

For this compatibility stage, preserve and test the observed legacy `sqlite3.executescript()` contract: completed earlier statements remain when a later statement fails unless the script itself explicitly starts a transaction. Do not silently wrap the script in `BEGIN` or claim atomic schema initialization. The v0.1/v0.2 scripts currently place `PRAGMA journal_mode=WAL` before DDL; journal-mode changes must remain outside a transaction.

Any future atomic-schema redesign is a separate, explicit contract change requiring a migration decision, paired tests, PRAGMA ordering, rollback semantics and metrics behavior. It is not part of the first production adapter compatibility slice.

### What existing tests do not yet prove

- PR #219's 17/17 is a test-only facade result, not a maintained production adapter implementation.
- The facade currently emulates sqlite3-facing Row/Binary/error behavior. It does not prove the adapter itself has stable ownership, final close semantics, busy/locked timeout classification, or a supported SQLite-owned HANDLE bridge in the same integration HEAD.
- APSW linked SQLite version and the stdlib linked SQLite version differ; schema parity tests must continue to run against the same disposable schema inputs and record both version tuples.
- The previously observed duplicate script call in `SQLiteStore.initialize_schema()` requires a separate source-level review before any adapter integration. Do not alter it as part of this contract-only work without a focused regression test and explicit justification.

### Minimal next implementation / owner validation slice

Implement the adapter as a new isolated module without changing Store, Allocator, Writer, Runtime or Consumer. First test the adapter directly on `tmp_path` disposable databases:
- adapter row/column/BLOB/NULL contract;
- affected-row behavior for successful and zero-row CAS updates;
- translated constraint and busy/locked exceptions with native causes;
- BEGIN IMMEDIATE / commit / rollback / failed statement / autocommit state;
- script partial-failure behavior and WAL pragma ordering;
- same adapter object injected into actual Store and allocator, while both use one underlying APSW connection;
- close exactly once and closed-object rejection;
- no second connection, no path reopen and no operational paths.

Only after these direct-adapter tests pass should the existing 17-test Store-facing compatibility slice be repeated against the maintained adapter rather than the test facade. Keep this as owner-run Windows validation at an exact recorded commit; no Actions.

No production implementation, runtime switch, DB migration or Gate N pass is claimed by this review.

## 4. Actual Windows HANDLE identity

Only the documented SQLite file-control operation on the actual APSW main database file object can establish this boundary:
- Obtain `SQLITE_FCNTL_WIN32_GET_HANDLE` from the same live APSW connection that the Store will use.
- Never use a second path-opened handle as a substitute for the SQLite-owned handle.
- Compare the live SQLite HANDLE against the held CREATE_NEW reservation HANDLE by volume identity plus stable 128-bit FileId where supported.
- Unsupported file-control, filesystem/API capability, invalid or stale handle, identity mismatch, or lifecycle ambiguity is BLOCKED; no weaker fallback.
- Never close SQLite's returned HANDLE independently.
- Re-run the exact bridge test at the candidate integration HEAD and record HEAD, Windows build, Python/architecture, APSW/SQLite version, VFS, filesystem class, sanitized identity result, full test outcome, cleanup outcome and clean worktree status.

The prior one-test prototype PASS at `1dcec25456335f19bd959f0e892af2d47cc32b0a` proves the bridge for that isolated commit and environment only. It does not prove PR #219 HEAD includes or revalidates this boundary.

## 5. Gate N evidence matrix

Gate N remains PARTIAL until all evidence is established on the same candidate integration HEAD and supported Windows filesystem/runtime tuple.

| Gate | Required evidence | Current state |
|---|---|---|
| N1 | Approved absent target, existing parent, canonical path and approved volume | Prior path-policy work exists; not re-proven at candidate APSW integration HEAD |
| N2 | CREATE_NEW exclusive reservation; collision non-destructive | Earlier Windows reservation tests exist |
| N3 | APSW opens the reserved file while reservation is held | Isolated prototype evidence exists |
| N4 | Actual SQLite main-db HANDLE obtained via supported file-control | Isolated prototype PASS exists |
| N5 | Reserved HANDLE and SQLite HANDLE identity equal by volume + 128-bit FileId | Isolated prototype PASS exists |
| N6 | Same SQLite connection performs synthetic schema/data commit, readback and integrity check | Isolated prototype PASS exists |
| N7 | Reservation released only after identity and database checks pass | Prototype sequence exists; factory cleanup/failure evidence must be tied to final candidate |
| N8 | Stage-by-stage failure cleanup; delete only attempt-created files; ambiguous cleanup requires manual inspection | Partial failure tests; complete factory-level matrix not established |
| N9 | Collision, path/reparse, volume mismatch, unsupported API, lock and cleanup ambiguity fail closed | Negative tests exist; exact integrated factory evidence not established |
| N10 | Runtime composition injects one Store connection shared by Store, Allocator and Writer | Store/Allocator test-only identity proof exists; Writer/runtime composition not yet proved |

A Gate N pass only permits considering a synthetic/validation new-database factory on the exact tested tuple. It does not authorize production, operational DB or live runtime use.

## 6. Gate A — remains BLOCKED

Do not open, inspect, hash, copy, back up, migrate or probe an existing operational/Legacy DB or its WAL/SHM. Gate A requires separate authorization, metadata-only preflight, verified backup/restore on disposable copies, v0.1/v0.2 compatibility and migration plan, same-handle identity, sidecar/journal behavior on disposable copies, exact single-connection composition and later explicit operational authorization.

## 7. Minimum next actions

1. Owner supplies read-only Windows evidence for actual APSW wheel filename, origin, SHA256, compatibility tags and installed runtime tuple.
2. Keep dependency approval pending until those records are reviewed.
3. Resolve the executescript contract discrepancy before implementing the production adapter.
4. If dependency/ABI gates pass, implement only the narrow synthetic adapter contract in an isolated branch, with no Writer/Runtime/Consumer activation.
5. Re-run actual SQLite-owned HANDLE identity and Gate N failure/cleanup matrix at the exact adapter integration HEAD.
6. Reassess Gate N only after the same-HEAD evidence matrix is complete.

## 8. Non-actions

- No production code migration or dependency pin in this evidence-contract change.
- No Main edit, PR merge, Ready transition or GitHub Actions.
- No Writer/Runtime/Adapter/Consumer lifecycle or activation.
- No existing/operational/Legacy DB or WAL/SHM access.
- No credentials, provider/network calls, orders or execution.
- All PRs remain Draft/Open/Unmerged.