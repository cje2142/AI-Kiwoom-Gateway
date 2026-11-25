# N2-E Acceptance Matrix

| Item | Result | Evidence / limit |
|---|---|---|
| Canonical DB Path | PASS | Existing resolver restricts Consumer input to the approved repository-relative canonical path; Main PR #110 policy was not changed. |
| Writer Manifest | PASS (synthetic) | Ed25519 canonical-payload signing/verification, pinned-key rejection, tamper/missing-signature rejection, rotation overlap, and revocation tested with disposable keys. Production key provisioning is not tested. |
| Physical File Identity | PASS (synthetic Windows) | Same file, distinct files, hardlink, path replacement/reconnect checked using the actual APSW connection's Windows VFS HANDLE. |
| Actual SQLite Handle Identity | PASS (offline Windows synthetic only) | `SQLITE_FCNTL_WIN32_GET_HANDLE` + `GetFileInformationByHandle`; borrowed SQLite HANDLE is not closed. Unsupported POSIX/VFS fails closed. |
| Fail-Closed | PASS | Missing/unverified Expected Identity, different DB identity, unsupported VFS/platform, bad signature, unpinned/revoked key, and malformed manifest rejected. |
| Poll Connection Continuity | PASS (synthetic) | Each reopened poll connection is checked against the signed Writer identity and prior observed identity before rows are read. |
| Read-Only | PASS (synthetic) | Poller opens with `SQLITE_OPEN_READONLY`; WAL-mode synthetic database was readable and rejected an INSERT. |
| Source-Time Contract | PASS | Exact-only Provider Source-Time remains capped at 300 seconds; `received_at` remains separate. Existing focused boundary test passed. |
| Live Writer–Consumer DB Identity | NOT PROVEN | No approved operational evidence was collected; production processes and databases were not accessed. |
| Overall N2-E Acceptance | NOT PROVEN | Operational identity evidence and real Writer signing-key provisioning remain outstanding. |
