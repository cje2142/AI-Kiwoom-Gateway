# N2-E Offline Wheelhouse Procurement & Verification
Date: 2026-11-25
Status: procurement instructions only; no package downloaded, installed, or approved by this document.

## Scope and safety
This work item prepares the exact offline package intake for the isolated N2-E implementation work. It does not modify application code, install packages, access the Gateway, inspect operational databases, or authorize any Production/runtime action.
- Do not use GitHub Actions.
- Do not change Main or merge any PR.
- Do not access Gateway Adapter/Consumer processes, credentials, Credential Manager, operational SQLite/WAL/SHM, runtime_data, REST/OAuth/TR endpoints, or production capture.
- Do not commit wheel binaries or private signing keys to this repository.
- Do not use network installation from the Codex/local implementation worktree.
- Stop if target interpreter tags or artifact hashes cannot be established.

## Target interpreter — must be confirmed locally before choosing wheels
Previously reported runtime: CPython 3.13.15 on Windows. Architecture was not established in the stop report. Run read-only identification in the intended Python environment:

```powershell
py -3.13 -c "import sys,platform,struct,sysconfig; print('version=',sys.version); print('implementation=',sys.implementation.name); print('machine=',platform.machine()); print('bits=',struct.calcsize('P')*8); print('platform=',sysconfig.get_platform()); print('cache_tag=',sys.implementation.cache_tag)"
py -3.13 -m pip --version
```

Expected tag for 64-bit CPython 3.13 on Windows is typically `cp313-cp313-win_amd64`; for 32-bit it is typically `cp313-cp313-win32`. Do not assume either until the local command confirms it. Do not use `cp313t` free-threaded wheels unless the interpreter is confirmed free-threaded and the project explicitly approves it.

## Requested package set
Use a pinned, reviewed release set. Initial candidate versions below are procurement candidates only, not a compatibility approval:
- APSW: `3.54.1.0`
- cryptography: `50.0.2`

Reason: current official PyPI release records expose CPython 3.13 Windows wheel families for APSW and cryptography. The precise Windows architecture filename and artifact SHA-256 must be selected from the official release file metadata after confirming the target tags. Do not substitute source archives or build locally as a shortcut.

Official source pages:
- APSW release: https://pypi.org/project/apsw/3.54.1.0/
- cryptography release: https://pypi.org/project/cryptography/50.0.2/
- cryptography installation guidance: https://cryptography.io/en/stable/installation/

## Approved intake procedure
1. An authorized package custodian downloads only the exact wheel files matching the confirmed CPython ABI and Windows architecture from the official PyPI release pages or their official files.pythonhosted.org artifact URLs.
2. Retain the PyPI release metadata/provenance information and the published SHA-256 for each exact wheel. Record package name, version, complete wheel filename, size, upload date, source URL, SHA-256, and provenance/check status.
3. Transfer artifacts into a controlled local folder outside the repository, e.g. `D:\\approved-wheelhouse\\n2e\\2026-11-25\\`. Do not put binaries into Git.
4. On the target machine, calculate hashes before any install:
   
   ```powershell
   Get-ChildItem 'D:\\approved-wheelhouse\\n2e\\2026-11-25\\*.whl' |
     Get-FileHash -Algorithm SHA256 |
     Format-Table Path,Hash -AutoSize
   ```

5. Compare every calculated hash byte-for-byte with the trusted release metadata obtained independently from PyPI. Any mismatch, missing metadata, unexpected wheel tag, unexpected dependency, or source archive means STOP.
6. Produce a sanitized manifest (no keys/secrets) containing the above fields and an explicit approval record from the designated package owner. The package owner must approve both versions and hashes before local installation.
7. Only after approval, install into a disposable isolated virtual environment, never into the Gateway's runtime or system Python. Use only the approved local wheelhouse and disable indexes:

   ```powershell
   py -3.13 -m venv .venv-n2e-wheel-check
   .\.venv-n2e-wheel-check\Scripts\python.exe -m pip install --no-index --find-links 'D:\\approved-wheelhouse\\n2e\\2026-11-25' 'apsw==3.54.1.0' 'cryptography==50.0.2'
   .\.venv-n2e-wheel-check\Scripts\python.exe -c "import apsw,cryptography; print('apsw=',apsw.apswversion()); print('cryptography=',cryptography.__version__)"
   ```

8. Record installation output and interpreter identity. This proves only package availability/importability, not N2-E or runtime safety.
9. Give Codex the wheelhouse path and sanitized manifest; Codex must independently verify hashes, interpreter tags, installed versions, and package APIs before implementation. If anything differs, stop without source changes.

## Dependency/architecture cautions
- APSW is needed only if both actual Writer and Consumer SQLite connection owners can be migrated to use the documented connection-level file-control API. A separate APSW connection does not prove the identity of an existing stdlib sqlite3 connection.
- cryptography is proposed for asymmetric manifest signatures. Key design must use a Writer-only protected signing private key and a Consumer-pinned public key. Never use Kiwoom credentials, embed a private key, or generate a live signing key as part of offline package intake.
- A temporary test key may be created only later inside an isolated test procedure, after code/design approval. No key generation is authorized by this procurement task.
- If cryptography is not selected, an alternative asymmetric signing library requires separate security review and explicit approval; do not substitute silently.
- Avoid source distributions and local native compilation. The selected wheel must be a binary wheel matching the exact interpreter ABI and platform.

## Required intake manifest
Create a local, sanitized `wheelhouse-manifest.json` with:
- `target_python`: full version, implementation, ABI/cache tag, architecture, platform
- `artifacts[]`: package, version, filename, URL, size_bytes, sha256, PyPI provenance/check status
- `approved_by`, `approved_at`, `approval_reference`
- `installation_environment`: disposable venv path and pip version
Do not include passwords, API credentials, private keys, tokens, or user-specific secrets.

## Acceptance state
Until the exact wheels are delivered, independently hash-verified, and explicitly approved:
- package availability: NOT PROVEN
- connection-bound SQLite identity: NOT PROVEN
- signed manifest: NOT PROVEN
- mandatory Poller identity: NOT PROVEN
- live Writer–Consumer identity: NOT PROVEN
- overall N2-E: NOT PROVEN

This document is an intake work order, not evidence that packages have been obtained or approved.
