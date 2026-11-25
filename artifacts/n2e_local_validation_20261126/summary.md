# N2-E Local Validation Summary

## Scope

- Implementation base: PR #111 candidate `ba22b8138a1fc92cb71f06069b5cc4726498955b`.
- Main checked immediately before submission: `69d64c5fbb0e1043c42a9cee2b4d873b720350a3`; GitHub comparison reported `main` identical.
- Python: CPython 3.13.15, 64-bit AMD64.
- Validation used the approved offline APSW 3.54.1.0 and cryptography 50.0.2 environment, ephemeral test keys, and temporary synthetic SQLite databases only.
- No operational Gateway/Consumer/Adapter, credentials, production database, runtime data, API, capture, poller service, or Actions workflow was accessed or started.

## Implementation

- APSW exposes the actual connection pointer, `file_control`, and `SQLITE_FCNTL_WIN32_GET_HANDLE`. Windows identity reads volume serial and file index from the SQLite-owned borrowed HANDLE; the HANDLE is never closed. Unsupported platforms/VFS fail closed.
- Writer manifests use canonical JSON and Ed25519 signatures. Verification requires a pinned public key, rejects duplicate JSON keys, invalid/missing signatures, payload tampering, unknown keys, and revoked keys. Private key creation/storage/provisioning is external and was not performed.
- Poller construction requires a complete `VerifiedDatabaseIdentity`; the actual read-only APSW connection is checked at schema validation and every poll connection.
- Source-Time exact-only / 300-second policy remains unchanged; `received_at` remains an independent delivery bound.

## Result

Focused tests: **54 passed, 1 skipped**. The skipped case was POSIX-only behavior on Windows. Changed-file `py_compile` and `git diff --check` passed.

Synthetic Windows open-handle identity and signature verification passed. **Live operational Writer–Consumer database identity remains NOT PROVEN**, and N2-E overall acceptance remains **NOT PROVEN** pending separately authorized operational evidence and key provisioning.
