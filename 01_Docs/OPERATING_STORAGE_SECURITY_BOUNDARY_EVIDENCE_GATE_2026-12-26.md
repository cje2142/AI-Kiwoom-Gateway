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


## 2026-12-26 — Residual Writer Admission security review (exact source HEAD fd332c50)

Review basis:
- Branch: fix/g1-writer-admission-lease-20261226; exact source HEAD: fd332c50eb61ac7a508c686b72477ac9a447dd05.
- Owner evidence: Issue #229 comments #8089271948 (Storage Root/DB ACL snapshot), #8089432332 (PowerShell Parser PASS), and #8089552671 (five-file Windows suite: 82 passed, 1 skipped).
- Owner governance: one Owner / one Windows PC personal-use model. No ACL, service, production DB, Cursor/Raw or activation change was made by this review.

### Confirmed interpretation

1. **Trusted Owner/Admin exception.** The observed Root DACL grants SYSTEM FullControl, LocalService Modify, Administrators FullControl and the interactive Owner FullControl. The DB inherits these entries. Therefore the current DACL is not an exclusive LocalService-only writer boundary. For the approved one-Owner personal-use threat model, Owner and Administrators may be documented as trusted operator principals with direct administrative capability. This is an explicit exception, not an assertion that the lease can stop them. Direct Owner/Admin DB access bypasses the cooperative admission protocol and must not overlap Storage Host operation. No ACL narrowing is authorized or required by this review.
2. **Admission Lease scope.** WindowsStorageWriterAdmissionLease uses a sibling .writer.lock opened with Win32 FILE_SHARE_NONE and retains that handle for the Store/Resources connection lifetime. It serializes only callers that honor the same lease protocol. It is not a kernel-enforced SQLite writer ACL and cannot prevent a process with direct Storage write permission from ignoring the protocol.
3. **Production composition.** The Production Storage Host EntryPoint selects WindowsExclusiveAPSWDatabaseFactory.open_existing_store() as the runtime Store factory. The factory acquires the lease before its persistent SQLite READWRITE connection and transfers lease ownership to SQLiteStore. The new-database resource factory also retains the lease until the resources close. Owner focused Windows tests at exact HEAD fd332c50 passed 82 with 1 skip; Bootstrap PowerShell Parser also passed. The skip reason was not present in the Owner transcript and is intentionally not inferred.
4. **Generic alternate API.** SQLiteStore.open() remains a direct sqlite3.connect() route, and generic Runtime construction may use it if no explicit factory is supplied. It is not selected by the inspected Production EntryPoint, but there is no global path-scoped prohibition in this review proving it cannot be pointed at the operational DB. The live Writer inventory is therefore PARTIAL. Keep this generic API for synthetic/test compatibility; do not remove it in this bounded security review. Operational code must continue to inject the reviewed Factory, and caller restrictions must be made explicit before claiming all writers are covered.
5. **Preflight TOCTOU.** Production EntryPoint snapshots DB/WAL/SHM with short-lived no-sharing handles, performs APSW READONLY integrity/schema/cursor verification, snapshots again, then proceeds to construct the persistent Factory. The snapshot handles are released before the Store Factory later acquires its lifetime lease. The snapshot helper and Admission Lease have different scopes; source does not establish one atomic admission span from preflight snapshot through persistent Writer acquisition. Record this as a residual preflight-to-writer handoff race, not as proven absence of all concurrent Writers.
6. **Owner/Admin and other ACL evidence.** The supplied icacls evidence observes Owner/Admin full control and LocalService Modify, but does not establish complete parent-chain ACL state, owner/inheritance protection, effective access or actual token behavior. The .writer.lock file is absent; do not create it during inspection.
7. **Read-only collector limitation.** inspect_storage_writer_security_boundary.ps1 collects Root/DB/lock owner, DACL ACEs, inheritance/reparse facts, SCM configured identity and DriveInfo metadata. It always emits LocalService AccessCheck NOT_PERFORMED. Its ExpectedVolumeIdentity parameter is merely echoed in output; the current source does not independently obtain and compare the volume GUID/serial to the expected identity. Thus it is not a volume identity verifier. Do not run it with a guessed or placeholder expected identity or present its output as a volume-pin PASS.
8. **LocalService token/access distinction.** Production EntryPoint verifies that its running process token SID is S-1-5-19; this verifies the service process identity. It does not, by itself, independently demonstrate effective create/write/delete rights on a disposable directory. Actual LocalService token effective-access behavior remains NOT PROVEN by the supplied evidence.

### Minimal residual work — no broad R04/R05 expansion

A. Preserve the trusted Owner/Admin exception in this document and the Owner operating record. Owner/Admin direct writes are administrative operations outside the cooperative Lease guarantee; they must not overlap an active Storage Host writer.

B. Run the current read-only collector only after the expected volume identity input has been sourced from an authoritative local/G2 record or the collector is narrowly corrected to report actual volume identity and explicitly mark comparison status. Do not invent a value. Do not use the production DB as a content input; the script is metadata/ACL only. The current report remains evidence-only.

C. On a disposable non-production directory, separately approve an Owner-run LocalService-token probe for create/write/flush/delete. The probe must verify the actual token SID and must not target the operational Storage Root or any DB/WAL/SHM/lock file. ACL display alone is not a substitute.

D. Limit Writer inventory to the operational Production EntryPoint, the explicitly approved Bootstrap, and named DB maintenance/validation tools. Record each direct READWRITE/CREATE route and whether it acquires the shared Lease. Do not claim a repository-wide complete inventory unless it is actually completed. Keep generic SQLiteStore.open() available for non-operational callers, but do not route the operational target through it.

E. Keep the preflight snapshot-to-lifetime-Lease handoff race visible. Any remediation must be synthetic-first, separately reviewed and tested; do not silently imply current atomic handoff.

### Updated disposition

- Owner/Admin trusted-operator exception: DOCUMENTED FOR THREAT-MODEL REVIEW; not an OS-level exclusion.
- Cooperative Admission Lease implementation and selected Windows tests: PASS for exact HEAD fd332c50.
- Storage Root ACL observed: PARTIAL; LocalService Modify and Owner/Admin FullControl observed.
- Lease path ACL / replacement/deletion resistance: NOT PROVEN; lock file absent.
- Collector volume identity comparison: NOT IMPLEMENTED.
- Actual LocalService effective create/write/delete: NOT PROVEN.
- Operational Writer inventory: PARTIAL; generic direct SQLite route remains available outside the Production EntryPoint composition.
- Preflight-to-Writer atomic handoff: NOT PROVEN; residual TOCTOU noted.
- Gate A / Production activation: BLOCKED.

No ACL, service, SCM, Adapter, DB/WAL/SHM, Cursor/Raw, Activation, Actions, Main, PR state, or merge operation was performed or authorized by this review.


## 2026-12-26 — Collector volume identity correction (Owner Windows validation pending)

Implementation branch: fix/g1-writer-admission-lease-20261226
Collector change commit: 4a9123435f1f70dcc4e72cc8dadbfac1067162cb
Collector file: 10_Ops/scripts/inspect_storage_writer_security_boundary.ps1
Current branch HEAD at documentation update: 4a9123435f1f70dcc4e72cc8dadbfac1067162cb

### G2 record review — no historical literal identity found

Reviewed G2 provisioning and alignment comments #7506185694 and #7536194526. They record the dedicated target on drive D: and the fact that the approved target is on the D: volume. They do not retain a literal volume GUID path or volume serial number. Comment #8088452734 describes serial capture in a separate synthetic snapshot implementation but does not establish the current production D: volume's historical identity.

Therefore:
- Do not copy a serial or GUID from the synthetic snapshot branch.
- Do not infer the GUID/serial from the drive letter D:.
- The current machine's observed identity must first be collected locally, then reviewed/confirmed by Owner as the same dedicated G2 target volume. It is not a retroactive cryptographic proof of the 2026-12-09 G2 copy.

### Collector v1.1 changes

The previous ExpectedVolumeIdentity field was an opaque string that was echoed without comparison. It has been replaced by two separately typed optional inputs:
- ExpectedVolumeGuidPath — canonical Win32 volume GUID path (example shape: \\?\Volume{GUID}\\).
- ExpectedVolumeSerialNumber — 1-to-8 hexadecimal digit input normalized to an eight-character UInt32 hex value.

The collector now:
1. Canonicalizes StorageRoot using GetFullPath and derives the exact drive root/database/lock paths from that canonical root.
2. Queries Win32_Volume through Get-CimInstance, filtered by the target drive letter, and requires exactly one result.
3. Reports DeviceID as the actual volume GUID path, SerialNumber as eight-digit hexadecimal and decimal, plus volume label, filesystem and capacity/free-space metadata.
4. Compares GUID and serial independently when each expected value is supplied. It emits MATCH, MISMATCH or NOT_SUPPLIED for each comparison and aggregate MATCH/MISMATCH/NOT_SUPPLIED. It never derives an expected value from the current actual value.
5. Emits a separate finding for an omitted expected identity and for GUID/serial mismatch.
6. Remains EVIDENCE_ONLY_NOT_APPROVED regardless of match; this script is not an activation gate or effective-access proof.
7. Continues to report LocalService AccessCheck NOT_PERFORMED. It does not open DB/WAL/SHM, create the .writer.lock file, change ACLs, or start/stop the service. Win32_Volume SerialNumber is a filesystem volume serial, not a physical disk hardware serial or immutable hardware identifier.

### Owner validation required before accepting the collector

- Run PowerShell 5.1 Parser against the exact branch HEAD above.
- Run the collector once with no expected GUID/serial values against the exact approved StorageRoot. This is discovery only; expected comparisons should read NOT_SUPPLIED and the report remains evidence-only.
- Review the returned volume GUID path and serial with Owner confirmation that this is the intended G2 dedicated target volume. The historic G2 comments did not record those literal values.
- Only after Owner confirms the current values as the intended G2 volume should a second read-only collector call supply both ExpectedVolumeGuidPath and ExpectedVolumeSerialNumber and require both comparisons to MATCH.
- Do not run with a placeholder or guessed expected value. Do not query the production database contents, open DB/WAL/SHM, create the lock file, change ACLs, invoke Bootstrap -Apply, or start/stop/query the running service process. The collector reads SCM configuration metadata only.
- Preserve the complete JSON output outside the production Storage Root. Do not redirect output to the DB directory.

### Validation state

- Source correction: committed.
- GitHub static source review: confirms Win32_Volume query, DeviceID/SerialNumber reporting, independent expected comparisons, NOT_SUPPLIED handling, evidence-only disposition, and no SQLite/ACL mutation call in this script.
- Owner PowerShell 5.1 Parser: PENDING.
- Owner Windows collector execution: PENDING.
- Actual intended G2 volume identity confirmation: PENDING Owner review.
- Gate A: BLOCKED.


### Source/API cross-check after implementation

The implementation uses the documented Win32_Volume WMI/CIM properties:
- Microsoft Learn identifies DeviceID as the unique identifier for a volume on the system.
- Microsoft Learn identifies SerialNumber as a read-only UInt32 volume serial number.
- Reference: https://learn.microsoft.com/en-us/previous-versions/windows/desktop/legacy/aa394515(v=vs.85)

The Collector reads these properties using Get-CimInstance -ClassName Win32_Volume filtered by DriveLetter. It canonicalizes the actual DeviceID by removing the trailing slash and formats the UInt32 SerialNumber as eight hexadecimal digits. It deliberately labels this as a filesystem volume serial, not a disk hardware serial.

Important historical limitation: G2 comments #7506185694 and #7536194526 identify the target drive letter as D: but do not include the old DeviceID or SerialNumber. A current read proves the present D: mapping, not by itself that this same underlying volume was continuously mounted since the G2 provisioning date. Owner must attest that the displayed current path is the intended G2 Storage target. The new GUID/serial pair then becomes the explicit current evidence baseline; do not backdate it as a 2026-12-09 measurement.

Final implementation source at this documentation checkpoint:
- Branch HEAD before this documentation-only update: 87d5ac2a6d5f9b6f08d3e8ca4bcc8d420fa936ee
- Collector file SHA: 87cad4f46a084f7ed760c485eb73ef7682853caa
- Service identity comparison string has one Windows account separator: undefined
- Collector discovery has no SQLite connection, DB content read, ACL mutation, lock-file creation or service lifecycle action.
- Owner PowerShell 5.1 Parser and discovery execution remain PENDING.
