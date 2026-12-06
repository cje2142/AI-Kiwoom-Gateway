# APSW Store / Allocator Windows HANDLE identity proof

## Scope

This proof is limited to a unique disposable SQLite file under pytest's temporary directory and the explicitly injected APSW connection. It does not open the runtime factory, Writer, Runtime, Consumer, production or legacy DB, or any existing operational file.

## Identity chain under test

1. Win32 `CreateFileW(CREATE_NEW)` creates and pins the unique target file. The reservation handle omits `FILE_SHARE_DELETE`.
2. APSW opens the same target path while the reservation remains alive.
3. `SQLITE_FCNTL_WIN32_GET_HANDLE` retrieves the actual main-database HANDLE from the APSW connection. The output pointer is a live `ctypes.c_void_p` object passed by address.
4. Win32 `GetFileInformationByHandleEx(FileIdInfo)` reads volume serial plus 128-bit file ID from both the reservation HANDLE and SQLite-owned HANDLE. The identities must match exactly.
5. The exact APSW adapter instance is injected into both `SQLiteStore` and `StoreSequenceAllocator`; the test asserts both consumers reference the same object, executes the real Store schema initialization and allocator reservation, then repeats identity inspection on that same raw APSW connection.
6. Rename and unlink must fail while the reservation is held; integrity check must remain `ok`. Cleanup releases Store/adapter and reservation handles, then removes the disposable file.

## Validation contract

- A Windows owner run against this branch's exact HEAD is required.
- The test must not be considered passed from Linux skip behavior.
- No Actions run is requested or permitted.
- Passing this test proves the tested APSW+Windows VFS+Store/Allocator wiring and synthetic file identity only. It does not prove production factory exclusivity, directory ACLs, reparse-point policy beyond the test flags, crash durability, WAL identity, or Runtime/Writer/Consumer composition.

## Safety boundary

No `main` change, no PR merge, no Actions, no production factory wiring, no production/legacy DB access, no credentials or provider calls, and no order/execution path.
