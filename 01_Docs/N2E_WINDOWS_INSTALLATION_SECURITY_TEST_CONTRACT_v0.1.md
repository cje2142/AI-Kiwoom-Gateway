# N2-E Windows Installation Security and Adversarial Test Contract v0.1

Status: DESIGN PROPOSAL — NOT PRODUCTION APPROVED. These are offline test requirements, not permission to touch a live Gateway, Writer, Consumer, service, registry, credential store, database, or production path.

## Immutable design defaults
- Dedicated versioned installation root per installation_id and target_id; never overwrite the active directory in place.
- Installer stages into a newly created sibling directory with inherited ACLs disabled and an explicit allowlist.
- SYSTEM/Administrators and the dedicated Installer identity may modify; Writer identity is read/execute only; ordinary users receive no write access.
- Reject unknown ACL principals, deny ACEs, inherited write grants, owner drift, parent-directory write by untrusted principals, and writable ancestor directories.
- Publish by same-volume atomic directory rename only after verification. Keep prior version immutable for rollback evidence; do not delete automatically.
- Writer opens by resolved canonical root identity, rejects reparse points and verifies file identity and content immediately before load.
- File Inventory v1 includes regular files only; directories are traversal containers, not records. All distribution-owned files and .dist-info metadata are included.

## Required isolated test harness
Use a temporary directory owned by the test process, synthetic package tree, fake identities/ACL adapter, and injected filesystem operations. Never target a configured operational path. Windows ACL tests require a disposable Windows runner or a test adapter that models security descriptors; no live account or service ACL mutation.

## Adversarial test matrix
1. Root ACL: inherited broad write ACE -> reject.
2. Writer ACL: Writer granted MODIFY/WRITE_DAC/WRITE_OWNER -> reject.
3. Installer ACL: missing required modify or unexpected principal -> reject.
4. Parent ACL: untrusted principal can rename/delete installation root -> reject.
5. Owner/ACL drift after approval -> reject before inventory acceptance.
6. Junction/reparse point at root, ancestor, package directory, file -> reject.
7. Symlink file, directory symlink, hard-link alias outside root -> reject by v1 default.
8. ADS path (file.py:payload) -> reject.
9. UNC, drive-relative, device namespace, \\\\?\\, \\\\.\\, rooted and traversal paths -> reject.
10. Case-only duplicate paths and Unicode normalization collision -> reject.
11. Reserved DOS device names and trailing dot/space aliases -> reject.
12. Alternate separator, mixed slash, percent-encoded traversal and NUL/control characters -> reject.
13. Unexpected executable/importable file and extra file -> reject.
14. Missing file, zero-byte substitution, same-size byte substitution, changed mode -> reject.
15. .dist-info/RECORD tampering cannot establish trust; actual bytes are rehashed.
16. Stage path replaced between open and hash -> reject using stable file identity/reopen.
17. Stage file modified during install -> reject after post-install inventory.
18. Install root swapped after validation -> reject root file identity mismatch.
19. Inventory changed after Receipt issue -> Writer blocks before EntryPoint.load().
20. Race replacing module after hash but before import -> block unless immutable ACL + versioned root + handle/path identity strategy closes the gap.
21. Atomic rename across volumes -> reject; non-atomic copy fallback prohibited.
22. Crash before publish -> leave inactive staging evidence; active version unchanged.
23. Crash after rename but before Receipt persistence -> state INDETERMINATE; block acceptance; reconcile evidence before retry.
24. Receipt conditional-create collision with different bytes -> block and preserve evidence references.
25. ACL/owner changed during transaction -> abort; no receipt.
26. Path length/total files/total bytes exceed signed policy bounds -> reject before resource exhaustion.
27. Concurrent install to same installation_id/target_id -> one CAS winner; other request blocked or exact idempotent replay.
28. Reparse/ACL scan unavailable or access denied -> fail closed.

## TOCTOU control contract
- Inventory walk must use handle-relative traversal where supported, reject reparse attributes, and avoid path-following APIs for security decisions.
- Record stable file identity (volume serial + file ID) for every opened file in transient verification results; identity is not substituted for SHA-256.
- Hash through the opened handle; compare pre/post file identity, size and last-write metadata, then re-open and re-hash before acceptance.
- Installation directory is immutable after publish to all identities except a separately controlled maintenance identity; Writer has no write permissions on files or parents.
- Resolve Entry Point module to an exact inventory path. Reject namespace/package resolution outside the canonical root.
- Any inability to guarantee identity-to-import-path binding blocks loading. A last-moment path hash alone does not mathematically eliminate the race.

## Required tests per layer
- Pure path canonicalization unit tests (portable, no OS mutation).
- Inventory builder/verifier tests using synthetic trees and fake filesystem.
- Windows-specific ACL/security descriptor tests on disposable isolated temp roots.
- Windows reparse/junction/ADS/device-path tests with capability skips recorded as NOT RUN, never PASS.
- Concurrent mutation/race tests with deterministic barriers/hooks, no sleeps as correctness mechanism.
- Crash-recovery fault injection at every transaction boundary.
- Negative assertions prove EntryPoint.load() call count is exactly zero for every rejected case.
- Positive synthetic case proves exactly one load after every trust and integrity gate succeeds.

## Evidence format
Each test record: case_id, test_commit, host OS/build, Python/ABI, filesystem, capability flags, setup hash, expected state, observed state, Entry Point load counter, return code, full log digest.
Unsupported privileged cases are SKIPPED/NOT RUN. No claim of Windows ACL coverage without actual disposable Windows evidence.

`N2E_WINDOWS_SECURITY_TEST_CONTRACT: PROPOSAL_NOT_PRODUCTION_APPROVED`
