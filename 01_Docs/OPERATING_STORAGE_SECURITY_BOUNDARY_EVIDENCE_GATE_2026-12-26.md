# Operating Storage Security Boundary Evidence Gate

Date: 2026-12-26
Repository: cje2142/AI-Kiwoom-Gateway
Branch: fix/g1-writer-admission-lease-20261226

## Confirmed from source review

1. The Production Storage Host validates the SCM service configuration identity as NT AUTHORITY\LOCAL SERVICE and verifies the actual service-process token SID is S-1-5-19.
2. Production EntryPoint performs read-only APSW metadata verification before it builds the Runtime Store Factory. It then supplies WindowsExclusiveAPSWDatabaseFactory.open_existing_store() to the OpenAPI Runtime. That function acquires the sibling .writer.lock lease before the persistent SQLite READWRITE open.
3. StorageIngestionRuntime still has generic default store_factory=SQLiteStore.open, and SQLiteStore.open() calls sqlite3.connect(path). This is an unprotected alternate path for any caller that directs it to the operational DB. Production EntryPoint currently selects the reviewed Factory, but the repository-wide caller inventory is incomplete.
4. WindowsExclusiveAPSWDatabaseFactory.create_new_resources() has now also been updated to acquire and retain the same Admission Lease in APSWStorageResources for the full connection lifetime. New synthetic Windows tests were added; Owner revalidation is pending.
5. preflight_storage_ingestion_host.ps1 reads only metadata for the nearest existing parent ACL and explicitly emits acl_effective_write_access=NOT_PROVEN. It does not establish LocalService effective write access.
6. manage_storage_ingestion_host.ps1 contains Set-Acl operations for the ProgramData runtime, diagnostic and activation files. These do not prove that the dedicated Storage Root ACL is restricted.
7. Activation validation requires a fixed historical acl_write_probe_evidence_id string. It does not bind that evidence to the current Storage Root path, DACL hash, effective LocalService access outcome, timestamp or complete writer inventory.
8. inspect_storage_writer_security_boundary.ps1 is read-only. It reports owner, DACL ACE identities/SIDs, rights, inheritance, reparse flags, SCM configured identity and basic volume metadata for the supplied Storage Root, DB path and .writer.lock. It always reports EVIDENCE_ONLY_NOT_APPROVED and LocalService AccessCheck NOT_PERFORMED. It does not open DB/WAL/SHM, change ACLs, create/delete files, start/stop a service or impersonate LocalService.
9. The Win32 admission lease is a cooperative coordination gate. It blocks a second process that obeys the same .writer.lock protocol. A principal with direct write access to the Storage directory can bypass it by opening the DB directly. NTFS DACL restrictions, not the lease itself, are the security boundary.

## Required Owner evidence before Gate A

A. Run the read-only PowerShell report against the exact approved G2 Storage Root and expected volume identity. Retain the complete JSON including machine/operator SID/time, root/DB/lock owners, all allow/deny ACEs, inherited/protected flags, SCM StartName/StartMode and reparse-point flags. Do not pass the DB file to a file-content reader.

B. Read the Storage Root and lock file ACLs. Console-only commands are:
```powershell
icacls $StorageRoot
icacls (Join-Path $StorageRoot 'storage_raw.sqlite3.writer.lock')
```
Do not use an output file in the production Storage Root. An optional /save report must be placed in a separately approved non-production evidence directory.

C. Prove effective access under the actual LocalService token on a disposable non-production directory created only for that test. Use an owner-controlled service-token probe that attempts file creation/write/delete only in that disposable directory. Do not use the production Storage Root, DB, WAL, SHM or lock file for write probes. A SID/ACE display alone is insufficient.

D. Inventory Windows services, scheduled tasks, processes/accounts, scheduled scripts, shell tasks and administrator tooling that can reach the Storage Root. Classify effective Modify/Write/Delete permission for each. Confirm only the intended Storage Host security principal has write/modify/delete rights; read-only inspection roles may retain read access.

E. Review NTFS inheritance and parent-directory DELETE_CHILD / file DELETE rights. The lock file must not be replaceable/deletable by an unapproved principal while Storage Host is active. If the lock file does not yet exist, its future DACL must inherit from an already-restricted root. Do not create it on the production DB path just to conduct this inspection.

F. Complete a static Writer entrypoint inventory. Each sqlite3.connect, APSW READWRITE/CREATE open, backup/restore, schema/maintenance utility and PowerShell/other-language DB writer must be routed through the approved Admission Lease or statically prevented from targeting the operational DB. SQLiteStore.open() cannot be treated as protected.

G. After ACL and Writer inventory evidence is reviewed, bind Activation/manifest ACL evidence to the exact canonical Storage Root, service SID, DACL hash, evidence time and disposable-token probe result. A fixed historical comment ID alone is insufficient.

## Current disposition

- Admission Lease source and Factory tests: implemented; latest Owner Windows revalidation pending.
- Read-only ACL collector: added; Owner has not executed it yet.
- Storage Root ACL evidence: NOT PROVEN.
- LocalService effective access: NOT PROVEN.
- Complete Writer inventory: PARTIAL.
- Non-cooperating direct-process exclusion: NOT PROVEN.
- Gate A and production Storage Host activation: BLOCKED.

## Explicit safety boundary

No Production DB/WAL/SHM, Cursor/Raw, service lifecycle, SCM mutation, Adapter access/login/subscription, Actions, real order or live capture activity is authorized by this document. This is an evidence plan, not activation approval.