# APSW Windows SQLite Main-DB HANDLE Identity Prototype — Owner Validation Record

작성일: 2026-12-06 (KST)
Status: SYNTHETIC WINDOWS PROTOTYPE PASS / GATE N PARTIAL
Branch: `docs/apsw-same-handle-windows-evidence-20261206`
Prototype branch: `feat/apsw-same-handle-prototype-20261206`
Validated commit: `1dcec25456335f19bd959f0e892af2d47cc32b0a`
Base: PR #215 exact HEAD `48bf850faf06dfd2125802e1bfb670b6993c2114`

## 1. Owner-run exact-HEAD evidence

The repository owner executed the focused Windows test from a fresh detached worktree created after fetching the exact remote branch commit.

- Platform: Windows (`win32`)
- Python: 3.12.10, 64-bit AMD64 (previously inspected on the same validation setup)
- pytest: 9.2.0
- APSW: 3.54.1.0 (previously inspected on the same validation setup)
- APSW SQLite: 3.54.1 (previously inspected on the same validation setup)
- Python stdlib SQLite: 3.49.1 (not used by this APSW-only prototype connection)
- Test file: `08_Tests/windows/test_apsw_sqlite_main_db_handle.py`
- Test: `test_apsw_main_db_handle_matches_exclusive_create_reservation`
- Result: **1 passed, 0 failed** (0.07s)
- Corrected call confirmed in the checked-out file: `ctypes.addressof(native_handle)` passed as APSW file_control's third argument.
- The test obtained SQLite's actual main database HANDLE through `SQLITE_FCNTL_WIN32_GET_HANDLE`, then compared volume serial and 128-bit file ID against the held exclusive CREATE_NEW reservation HANDLE.
- Synthetic table insert/readback, `PRAGMA integrity_check`, rename/delete denial while reservation held, close/reopen and post-reopen integrity/readback were included in this test.
- pytest emitted the existing `pytest-asyncio` unset `asyncio_default_fixture_loop_scope` deprecation warning; it did not fail the test.

The owner first attempted to create a worktree before fetching the remote commit. That attempt failed because the commit was not present in local Git objects. Pytest then ran in the older worktree and failed with a missing third APSW `file_control` argument. That run tested the old code and is not counted as validation of this commit. After fetching the branch and creating the detached worktree at the exact SHA above, the corrected test passed.

## 2. What this proves

For the tested Windows/Python/APSW/filesystem combination and this synthetic temporary database only:

1. APSW's documented `SQLITE_FCNTL_WIN32_GET_HANDLE` call returned the actual SQLite main-db HANDLE.
2. The returned SQLite HANDLE's volume/file ID matched the separately held exclusive CREATE_NEW reservation HANDLE.
3. SQLite successfully wrote, committed, read back and integrity-checked the same synthetic database while the reservation was held.
4. The tested rename/delete operations were denied while the reservation handle was held.
5. The synthetic database remained readable and passed integrity check after close/reopen.

This is direct same-file-object identity evidence for this isolated synthetic prototype. It is not evidence that the existing stdlib `SQLiteStore`/Writer runtime already uses this bridge.

## 3. Remaining Gate N work

Gate N is **PARTIAL**, not fully passed. The current test covers its positive path, but required negative/failure and integration checks remain:

- BR-02: open a different SQLite DB and assert identity mismatch.
- BR-03: demonstrate unsafe reservation-release ordering is rejected.
- BR-05: existing-target CREATE_NEW collision leaves original bytes unchanged.
- BR-06/BR-08: unsupported file-control or file-ID API fails closed.
- BR-09: closed connection cannot yield/use a stale SQLite HANDLE.
- BR-10: inject cleanup/close failures and prove safe owned-resource handling.
- N8: stage-by-stage failure injection and conservative cleanup behavior.
- N10 / BR-11: prove the Runtime, StoreSequenceAllocator and Writer share exactly one Store connection object.
- APSW dependency provenance/version pin, packaging and compatibility review against the current stdlib SQLiteStore API, transaction, exception, journal, and connection-lifecycle expectations.

Do not widen the task into consumer connection migration. Any Store/Writer migration requires a separate reviewed compatibility design. Consumer identity-bearing connections stay unchanged.

## 4. Gate A remains BLOCKED

No existing or operational database was opened, read, hashed, copied, backed up, migrated or inspected. No WAL/SHM files were accessed. This synthetic proof does not satisfy Gate A requirements for independent authorization, verified backup/restore on a disposable copy, schema v0.1/v0.2 compatibility, disposable-copy WAL/SHM behavior, exact Store connection identity in the production composition, or further live-operation authorization.

## 5. Safety / non-actions

- No Main modification or merge.
- No GitHub Actions run.
- No Adapter, Consumer, Runtime, Host, Launcher, Scheduler or Collector activation.
- No credentials, provider/network calls, REST/OAuth, orders or execution enablement.
- No production/Legacy DB, WAL/SHM access.
- No PR #215 or PR #216 modification.
- No claim of production readiness or operational Gate N/Gate A completion.

## 6. Next minimal step

Add the smallest synthetic negative/failure-injection tests to the APSW prototype branch, then perform an API/packaging compatibility review. Keep this evidence record separate from implementation and keep all related PRs Draft/Open/Unmerged.
