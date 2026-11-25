# N2-E Codex Local Validation — Result Record (2026-11-25)

## Source artifacts received
- `summary.md`
- `test_results.txt`
- `acceptance_matrix.md`
- `commands.txt`

These are sanitized operator-provided Codex outputs. This record summarizes them; it does not claim an independent rerun by GitHub.

## Exact refs and scope
- Main observed: `69d64c5fbb0e1043c42a9cee2b4d873b720350a3`
- PR #111 exact HEAD: `ba22b8138a1fc92cb71f06069b5cc4726498955b`
- Merge base: `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`
- Compare: 7 commits ahead / 4 behind; Main-only change is the Registry documentation, with no overlapping paths across the 11 PR #111 paths.
- Exact PR #111 source was checked out in a new detached worktree; it was clean before testing. No source files changed.

## Environment and test results
- Windows, Python 3.13.15, pytest 9.1.1, SQLite 3.50.4.
- `git diff --check`: PASS.
- `py_compile`: six changed production Python files PASS.
- Focused identity/path/manifest tests: **26 passed, 0 failed**.
- Four additional synthetic checks: hardlink alias identity PASS; path replacement detected on next poll connection PASS; malformed manifest rejected PASS; incomplete manifest rejected PASS.
- First pytest collection attempt exited 2 because `04_Core/src` was missing from PYTHONPATH; it collected no tests. Corrected rerun with `PYTHONPATH=04_Core/src` passed 26 tests.
- The prior claimed 60-test run could not be reproduced because its exact command/selection was not preserved. The Codex work order correctly prohibited guessing a larger suite.
- Production capture script was compiled but not executed. No live process, API, credentials, Provider, operational DB, WAL/SHM, runtime_data, Poller or Consumer API was accessed or started.

## Findings
1. Canonical Consumer DB path + Writer manifest path consistency: PASS for the supported CLI handshake. Writer's default is per-run; future approved shared DB use must explicitly supply the canonical DB path.
2. Manifest shape/invariants/key consistency: PASS structurally. Provenance is not cryptographically authenticated.
3. Windows file identity same/different file and hardlink alias: PASS on temporary synthetic files using volume serial + file index.
4. Actual open SQLite handle binding: NOT PROVEN. Implementation reads `PRAGMA database_list` and reopens that path with `CreateFileW`; it does not identify SQLite's already-open internal file handle. A TOCTOU race remains.
5. Fail-closed: PASS through configured CLI. Direct Poller class construction can omit expected identity and show `NOT_CONFIGURED`; this is a residual API-level bypass if external code constructs it directly.
6. Poll connection continuity: PASS — identity is checked at schema validation and every new polling connection; replacement was rejected on next connection.
7. Read-only: PASS for these synthetic checks; URI `mode=ro`, `PRAGMA query_only=ON`, SELECT/schema-only operations used.
8. Source-Time contract: PASS unchanged from Main #110: exact Provider Source-Time, 300 seconds, no receive-time substitute, missing/RECEIVE_TIME_FALLBACK/DERIVED_DATE fail closed.
9. Live Writer–Consumer operational DB identity: NOT PROVEN.
10. Overall N2-E: NOT PROVEN.

## Classification
### MUST FIX before N2-E acceptance
- Bind identity proof to the actual SQLite open file handle (or an explicitly accepted equivalent trustworthy evidence source). Current path-reopen method cannot meet this criterion. No implementation patch was made.

### Acceptable documented limitations / follow-up hardening
- Path replacement between path lookup and identity sampling.
- Manifest is structurally checked but not authenticated; provenance can be forged by an actor able to edit it.
- Direct Poller construction can omit expected identity; supported CLI configuration requires manifest.
- `CloseHandle` return value is not checked; hardening opportunity.
- Previous exact 60-test selection unavailable; 26 precise tests were run instead.

### Separate authorization required
- Any live process observation, operational DB/sidecar access, live manifest acquisition, Poller activation, provider/credential access, or lifecycle/configuration change.

## Disposition
No code patch is recommended from this bounded offline run. PR #111 remains an unaccepted Draft candidate. Keep N2-E NOT PROVEN. The next engineering decision is to design a safe handle-bound identity mechanism and trusted Writer-manifest provenance, without touching live Gateway. A later live identity proof, if needed, requires a separate explicit operator authorization and a narrowly scoped plan.

## Evidence files
The original sanitized artifacts are supplied in this conversation. No raw application data or host-specific paths are included here.
