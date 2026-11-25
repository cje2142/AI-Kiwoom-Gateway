# N2-E Joint Connection + Manifest Trust Implementation Work Order
Revision: 2026-11-25

## Objective
Implement the remaining N2-E source-code safeguards in one isolated local Codex session and one Draft PR:
1. Writer and Consumer must obtain physical identity from their own actual open SQLite `main` connection using a documented, supported connection API.
2. Writer output manifest must have verifiable provenance without reusing Kiwoom REST/OAuth credentials or embedding secrets.
3. Any Poller construction used for Writer capture ingestion must require a complete expected identity; no implicit `NOT_CONFIGURED` bypass.
4. Preserve PR #110 Source-Time behavior without modification.

This is a code implementation task, not permission to run the Gateway.

## Authoritative prior evidence
- PR #111 candidate HEAD: `ba22b8138a1fc92cb71f06069b5cc4726498955b`.
- Design decision: PR #121, branch `docs/n2e-final-design-decision-20261125`.
- Prior local evidence: 26 focused tests + 4 synthetic tests PASS; no need to repeat unchanged tests.
- Main observed previously: `69d64c5fbb0e1043c42a9cee2b4d873b720350a3`.
- PR #111 is currently 7 ahead / 4 behind that Main; recheck refs and source deltas before coding.
- Main PR #110 is the accepted Source-Time contract.

## Required repository-side preparation
Read only:
- This work order.
- PR #121 design decision and implementation report.
- PR #111 changed files and relevant source.
- Main #110's Source-Time gate and current source delta.
Do not reread giant Issue #22/#87 timelines.

Create a new isolated worktree from the exact PR #111 candidate. Do not modify the canonical checkout, old worktrees, PR #111, PR #119, PR #120 or PR #121 branches.

Before coding, verify latest Main SHA and PR #111 HEAD. If the candidate HEAD changes, rebase is not automatic: inspect exact deltas, update the implementation plan, and continue only if the source/API contract is compatible. Never push to PR #111. Create one new implementation branch/PR targeting Main.

## A. Actual SQLite open-handle identity
The goal is to query OS file identity for the actual SQLite file handle owned by each relevant open connection, not a separately reopened path.

Evaluate a supported connection API:
- Prefer a documented APSW connection API if feasible and compatible.
- Verify the exact SQLite library/VFS used by Writer and Consumer, API availability, lifetime and borrowed-handle ownership.
- If adopting APSW, migrate both identity-bearing connections (Writer SQLiteStore and Consumer SQLiteMarketCapturePoller) consistently; do not use a second APSW connection to inspect a stdlib connection's file.
- If a small supported C extension/adapter is proposed, use documented SQLite C APIs and a maintained build path; no guessed object layouts or undocumented CPython offsets.
- Windows: use the documented SQLite file-control path for `main` and `SQLITE_FCNTL_WIN32_GET_HANDLE`; do not close SQLite-owned borrowed handles. Derive volume/file index from the returned handle using documented Win32 APIs.
- Non-Windows: provide a documented handle identity path or fail closed with an explicit unsupported-platform result. Do not silently revert to path identity.
- Fail closed if the handle or identity cannot be obtained, VFS does not support it, or SQLite wrapper/library compatibility is uncertain.
- Preserve connection lifetime while sampling handle identity. Detect if the underlying DB changes across reconnects.

Do not implement until the mechanism can be supported and tested without private internals. If no viable supported mechanism exists within this scope, stop implementation and submit a design-only Draft PR explaining the precise blocker; do not fake handle-level proof.

## B. Writer manifest authenticity
Threat model: prevent a Consumer from treating arbitrary edited JSON identity fields as trusted Writer evidence.

Design and implement only after the trust boundary is explicit:
- Use a dedicated Gateway Writer signing identity, separate from Kiwoom API credentials.
- No app key/secret, access token, user password, shared secret pasted into source, environment or config, or embedded private key.
- Prefer asymmetric signature: Writer-only protected private key; Consumer pins/loads only the public verification key.
- Decide a supported Windows key-protection boundary (for example OS-protected key store/ACL) without reading or changing any existing Credential Manager entry.
- Canonicalize the signed payload deterministically; bind at least schema/version, database main identity, canonical DB path, capture/session identifier, creation time, Writer code identity, and safety invariants. Reject missing, duplicate, unknown-critical, malformed, stale or invalid signatures.
- Define key creation/provisioning, ACL owner, public key distribution/pinning, rotation, revocation, backup/recovery and test-key isolation.
- Do not auto-generate or persist any key during validation. Unit tests use temporary ephemeral test keys only.
- If key provisioning cannot be safely completed, implement only a clean signer/verifier interface plus synthetic test keys, and record operational trust provisioning as NOT PROVEN. No production key is created.

## C. Mandatory Poller identity
- Poller paths that can ingest Writer capture data must require a complete, verified expected identity at construction.
- Remove the ambiguous `expected_database_identity=None => NOT_CONFIGURED` path for the ingestion-capable Poller.
- Do not create a production opt-out or compatibility switch.
- Adjust only directly affected unit tests/callers; make fixture identities from temporary synthetic databases.
- Confirm mismatch/absent/invalid identity prevents schema acceptance and row delivery.

## D. Read-only invariants
- Consumer remains URI `mode=ro`, sets `PRAGMA query_only=ON` before schema/identity/read operations, and uses read-only SQL.
- No new write capability is introduced into Consumer.
- Writer writes only its explicitly designed data/manifest paths in synthetic tests; live storage is untouched.
- No WAL/SHM or runtime_data access during Codex validation.

## E. Source-Time invariants — absolutely unchanged
Main #110 remains authoritative:
- exact Provider Source-Time only;
- fixed maximum 300 seconds;
- `MISSING`, `RECEIVE_TIME_FALLBACK`, `DERIVED_DATE` fail closed;
- `received_at` remains a separate delivery-recency bound only;
- no request-date + `cntr_tm` inference.
Do not modify code, tests, thresholds or documentation to relax these rules.

## F. Minimal one-pass tests
Do not rerun the prior 26 + 4 unchanged checks. Run only tests needed for changed behavior, plus compile and diff-check.

Required synthetic coverage for this implementation:
1. Writer open handle and Consumer open handle to same file => identities match.
2. Writer and Consumer open handles to different files with identical schema/content => mismatch.
3. Path replacement after each SQLite connection is open => identity remains tied to that connection's actual handle (or fails closed), not replacement path.
4. Hardlink aliases => same physical identity.
5. Unsupported VFS/platform or unavailable native handle => fail closed.
6. Identity rechecked on schema init and every new poll connection.
7. Reconnect to different physical DB => fail closed.
8. Missing/invalid/modified manifest signature => reject before ingestion.
9. Valid signature from untrusted/other test key => reject.
10. Valid signature from pinned test key => accept.
11. Key rotation/revocation behavior per the test trust policy.
12. Poller direct construction without identity => constructor rejects.
13. Consumer read-only remains enforced.
14. WAL-mode synthetic DB behaves safely without inspecting or modifying operational sidecars.
15. Main #110 Source-Time regression cases remain unchanged; run existing exact gate tests only if changed files could affect them.

Record exact commands, exit codes, number of tests, environment, duration. If any test needs external dependencies/network or live resources, replace it with a deterministic synthetic test or stop and report.

## G. Dependencies and packaging
- Pin exact driver/extension version and declare it in the repository's correct dependency file.
- Check Windows Python 3.13.15 compatibility and supported wheels/build.
- Avoid dependency sprawl. Document install/update instructions and lockfile impact.
- No network install during validation unless package source and installation are explicitly approved; prefer already available packages or document the dependency requirement.

## H. Output and PR
Create one branch from the PR #111 candidate and one Draft PR targeting Main. No Main changes, no merge, no Actions.
Expected concise changed scope:
- connection adapter / Writer / Consumer identity changes;
- manifest signer/verifier and trust config interface;
- directly affected tests;
- dependency declaration if needed;
- one short design/implementation report.

Do not create duplicate handoff docs or large logs. Put only sanitized artifacts under `artifacts/n2e_joint_identity_20261125/`:
- `summary.md`
- `test_results.txt`
- `acceptance_matrix.md`

PR body must state exact base/head SHA, API/driver chosen, manifest trust mechanism, tests, remaining not-proven gates. Link PR #111/#121; do not duplicate their entire discussion.

## Hard prohibitions
- No Adapter/Consumer process inspection or lifecycle action.
- No localhost API/health calls.
- No Kiwoom REST/OAuth/Provider/TR requests.
- No secrets, Credential Manager, token caches, or live signing key access.
- No live manifest or production capture collection.
- No operational DB, WAL, SHM, runtime_data access.
- No Market Capture/Poller activation or Consumer API server startup.
- No GitHub Actions.
- No Main direct edits or PR merges.
- No git clean/reset/stash/prune, worktree removal, branch/commit/artifact deletion.
- No modifications of installed Gateway config or services.

If any hard prohibition is required to proceed, stop and report the blocker. Do not improvise.

## Completion states
- Code PASS does not equal operational acceptance.
- Actual handle-bound identity must be explicitly proven by synthetic tests on both connections.
- Manifest cryptographic validation with temporary test keys may PASS while real key provisioning remains NOT PROVEN.
- Live Writer–Consumer operational DB identity remains NOT PROVEN until separately authorized evidence exists.
- N2-E overall must remain NOT PROVEN if live identity or trust provisioning is absent.

## Final report
Use one compact table with PASS/FAIL/NOT PROVEN for handle identity, manifest authenticity, mandatory Poller identity, Source-Time preservation, read-only behavior, live identity and overall N2-E. Include one recommended next operator action only.