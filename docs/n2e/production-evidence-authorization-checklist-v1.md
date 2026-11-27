# N2-E Production Evidence Authorization Checklist v1

## Status
**NOT AUTHORIZED / NOT RUN.** This checklist is a preparation artifact only. It does not authorize production key access, service operations, API calls, capture, or database inspection.

## Evidence package required after explicit authorization
### A. Key custody
- approved HSM/keystore type and deployment identity;
- non-exportability/protection control evidence;
- authorized principals and access-control evidence;
- rotation/revocation procedure and audit retention;
- redacted proof of provisioning and authorized signing operations;
- never collect private-key bytes, secret values, tokens, or reusable credentials.

### B. Provider installation provenance
- installed distribution name and exact version;
- approved package source;
- wheel/artifact SHA-256;
- authenticated attestation verification result;
- entry-point identity;
- deployment/build identity.

### C. Writer physical DB identity
- process/build/deployment identity;
- identity collected from Writer's already-open APSW main DB handle;
- identity method, volume serial and file index;
- observation timestamp and approved evidence digest.

### D. Consumer physical DB identity
- process/build/deployment identity;
- identity collected independently from Consumer's already-open APSW main DB handle;
- identity method, volume serial and file index;
- observation timestamp and approved evidence digest.

### E. Comparison
- both identities use `WINDOWS_SQLITE_OPEN_HANDLE_VOLUME_SERIAL_FILE_INDEX`;
- exact volume serial, file index and identity key match;
- both identify `main`;
- neither result is inferred from a path string;
- mismatches fail; no automatic repair/repointing.

## Authorization must specify
- exact target host/processes and approved observer;
- exact read-only observation interface or script;
- maximum duration and request/count limits;
- allowed output fields and redaction;
- permitted directories for evidence output;
- explicit approval to observe already-running processes and open handles;
- stop conditions and rollback prohibition (no mutation is expected).

## Stop conditions
Stop if approval is unclear, target PID/process identity differs, a service is unavailable, access would require starting/restarting a process, credentials/key contents are exposed, database access would read payload rows or write, or an identity mismatch is observed.

## Current decision
No runtime command is provided by this checklist. Production key custody and Writer–Consumer physical identity remain **NOT PROVEN** until the owner separately authorizes and supplies the bounded evidence.
