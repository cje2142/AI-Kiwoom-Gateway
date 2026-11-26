# N2-E / Repository Branch Inventory — 2026-11-26

## Scope and method

- Repository: `cje2142/AI-Kiwoom-Gateway`
- Default branch: `main`
- Main HEAD at inventory review: `69d64c5fbb0e1043c42a9cee2b4d873b720350a3`
- Complete remote branch names collected using paged branch search: **222**.
- Candidate branches matching N2-E, Writer, Consumer, Identity, Manifest, Source-Time, Provider, Credential, or Issue #22 role/name: **110**.
- Per-branch HEAD SHA obtained using Git refs API for the core and high-priority candidate subset recorded below. This is **not yet an exhaustive SHA register for all 222 branches**.
- Pull-request metadata was read for PRs #90, #92, #93, #94, #97, #98, #99, #111, and #119–#130.
- No branch was deleted, renamed, force-updated, merged, or closed. Main was not modified. GitHub Actions were not run.

## Interpretation rules

1. `PR head SHA` and `branch ref SHA` are distinct evidence sources; where both are available they must match before calling the branch mapped.
2. Compare results `ahead/behind` describe graph distance from a specific base, not automatically the number of unique, unmerged semantic changes.
3. Equal branch HEAD SHA means two names point to the exact same commit; it does not by itself authorize deleting one alias.
4. Closed/unmerged PR history is not automatically disposable. Preserve unique evidence and ancestry.
5. Delete candidates require confirmation of PR linkage, ancestry, tags/releases, other branches, local worktrees and backup intent. These latter local/worktree facts were not checked here.

## A. Canonical active N2-E PR chain

| PR | Branch | HEAD SHA | Base branch / SHA | PR state | Relationship |
|---:|---|---|---|---|---|
| #125 | feat/n2e-joint-handle-manifest-20261126 | 68fa9da19fbc068b7187f405f563de61017c5c83 | main / 69d64c5fbb0e1043c42a9cee2b4d873b720350a3 | OPEN Draft | Main-base implementation candidate |
| #126 | feat/n2e-writer-cli-signer-20261126 | 7e552e4c7df0f146c4041621cd87f53c8cdac5c1 | #125 head / 68fa9da19fbc068b7187f405f563de61017c5c83 | OPEN Draft | #125 + 2 commits |
| #127 | docs/n2e-operational-readiness-20261126 | 71f88e8a71e6cfb308d245b10dab21d81eb42892 | #126 head / 7e552e4c7df0f146c4041621cd87f53c8cdac5c1 | OPEN Draft | #126 + 1 readiness document commit |
| #128 | docs/n2e-operating-key-security-design-20261126 | 5e4a6a96465e9a01b6452f03c049520d6be7a885 | #127 head / 71f88e8a71e6cfb308d245b10dab21d81eb42892 | OPEN Draft | #127 + 1 key design document commit |
| #129 | feat/n2e-provider-trust-challenge-clean-20261126 | 9271ddd46e5826b9b5532a0d0837db8187207979 | #128 head / 5e4a6a96465e9a01b6452f03c049520d6be7a885 | OPEN Draft | #128 + 25 commits |
| #130 | fix/n2e-provider-preflight-20261126 | f8a3e956528d47a2388116312be6ad6389615a55 | #129 head / 9271ddd46e5826b9b5532a0d0837db8187207979 | OPEN Draft | #129 + 39 commits (current branch head) |

Validated fast-forward relations:
- #125 HEAD -> #126 HEAD: ahead 2 / behind 0.
- #126 HEAD -> #127 HEAD: ahead 1 / behind 0.
- #127 HEAD -> #128 HEAD: ahead 1 / behind 0.
- #128 HEAD -> #129 HEAD: ahead 25 / behind 0.
- #129 HEAD -> #130 HEAD: ahead 39 / behind 0.
- #129 is the exact base of #130. #130 is a direct descendant of #129.
- These PRs remain candidates and are not Main functionality.

## B. Other PR-connected N2-E history

| PR | Branch | HEAD SHA | State | Evidence / relationship | Disposition |
|---:|---|---|---|---|---|
| #90 | integration/n2e-identity-sourcetime-20261116 | 71435ee16fb0aa445a528512cb547b0642017f00 | CLOSED, unmerged | Base #90 was integration/n2e-consumer-dbpath-bridgeoptout; predecessor Source-Time / identity candidate | Preserve history |
| #92 | integration/n2e-writer-consumer-identity-test-20261116 | 913788b57e8cce28c7c9bf0487b7fa76f185cb67 | CLOSED, unmerged | #92 base was integration/n2e-capture-no-raw-readback; test addition | Preserve history |
| #93 | integration/n2e-runtime-identity-handshake-20261116 | d65ca11516bc1d98344545ebb27309879eecae24 | CLOSED, unmerged | #92 head is exact base; #93 adds 17 commits | Preserve history |
| #94 | feature/n2e-windows-credential-provider-20261116 | eb54661c6153b18ed3459312e12ca4ad0d609266 | CLOSED, merged | Base main at a3e13ce; 1 commit, 2 files; merge confirmed | Preserve merged history; branch deletion not evaluated |
| #97 | fix/pr93-writer-manifest-test-store-fixture-20261116 | 31b6e7cc0a06cdd26b62ebf3115bea9d968916ad | CLOSED, unmerged | Base exactly #93 head; 1 fixture commit | Preserve history |
| #98 | fix/n2e-source-time-fail-closed-20261116 | d7dcef3de6c8e41d2c6eee8c22107ceb61778f81 | CLOSED, unmerged | Base exactly #97 head; 6 commits | Preserve Source-Time evidence |
| #99 | integration/n2e-credential-provider-source-time-20261116 | b915e8748112e6322d5646a3a6bec58d53c75197 | CLOSED, unmerged | Base exactly #98 head; 30 commits | Preserve integration evidence |
| #111 | feat/n2e-identity-main-20261124 | ba22b8138a1fc92cb71f06069b5cc4726498955b | OPEN Draft | Main-based identity candidate; this SHA is the parent ancestor of #125 | Superseded as implementation by #125 candidate; retain as source history |

Validated older ancestry:
- #92 head -> #93 head: ahead 17 / behind 0.
- #93 head -> #97 head: ahead 1 / behind 0.
- #97 head -> #98 head: ahead 6 / behind 0.
- #98 head -> #99 head: ahead 30 / behind 0.
- #111 head is an ancestor of #125's implementation ancestry; #125 is the later implementation branch built above it.

## C. N2-E design and report branches

| Branch | HEAD SHA | Main comparison / relationship | PR |
|---|---|---|---|
| docs/n2e-codex-local-proof-plan-20261125 | da09a192daf30a70fbef5f9a9669e78bd96dc985 | ahead 5 / behind 0, merge base Main | #119 |
| docs/n2e-final-codex-compact-plan-20261125 | de46c158bc14119148464014ec145f727c5350c5 | diverged from Main; based on #111 ancestry; one work-order commit distinct from #122 | #120 |
| docs/n2e-final-design-decision-20261125 | d80faf6c34aafdec69d759450641efc4c9d30125 | ahead 2 / behind 0, Main merge base | #121 |
| docs/n2e-joint-connection-manifest-implementation-20261125 | a41fde647d9dbef743d9076540990457c3c63488 | diverged; #120 and #122 have common merge base ba22b813; #122 adds a distinct work order | #122 |
| docs/n2e-joint-implementation-blocked-20261125 | f8a84a1de8aae23d18189b230f16c1d1e46459ac | diverged; adds 3 report files under artifacts/n2e_joint_identity_20261125 versus #122 | #123 |
| docs/n2e-offline-wheelhouse-procurement-20261125 | f0d7b4a1e176e1933a6dd4365e659f40da41c192 | ahead 3 / behind 0, Main merge base | #124 |
| docs/n2e-operational-readiness-20261126 | 71f88e8a71e6cfb308d245b10dab21d81eb42892 | ancestor of #128/#129/#130 chain | #127 |
| docs/n2e-operating-key-security-design-20261126 | 5e4a6a96465e9a01b6452f03c049520d6be7a885 | ancestor of #129/#130 chain | #128 |
| docs/n2e5-writer-consumer-path-contract-20261111 | c90cd2cbf203e6519a73aee69cbd807747ca6c16 | diverged from current Main; 1 unique path from older merge base | No matching N2-E PR found |
| chore/n2e-pr129-mergeability-check-20261126 | d585ca9aefbdb0278f8b1f5f0e9929d93801c16b | #128 SHA is parent; adds one mergeability investigation record | No matching PR found |

Disposition:
- #120/#122 are divergent work-order branches with overlapping identity/manifest code scope. Do not combine their implementation commits into #125–#130.
- #123 adds a separate blocked/acceptance report. Its findings are historical design evidence; preserve rather than discard.
- #119/#121/#124 are separate validation, design and wheel-intake records; not duplicate implementation branches.
- #127/#128 are live ancestors in the active #125–#130 review chain.
- `chore/n2e-pr129-mergeability-check` is an unlinked diagnostic record branch; preserve until PR/reference/worktree use is checked.

## D. Provider Trust alternate branches

| Branch | HEAD SHA | Relation to #129 head 9271ddd46e5826b9b5532a0d0837db8187207979 | Disposition |
|---|---|---|---|
| feat/n2e-provider-trust-challenge-20261126 | b444f35e9a101cecd66ea4ba190e8b7518e5f856 | Diverged; common merge base #128 head 5e4a6a9; branch has 19 commits ahead and 25 behind #129 | Alternate implementation candidate; review code and PR refs before deletion |
| feat/n2e-provider-trust-challenge-clean-20261126 | 9271ddd46e5826b9b5532a0d0837db8187207979 | Exact PR #129 head | Active PR #129 branch |
| feat/n2e-provider-trust-challenge-final-20261126 | 528b935db81cb0b8c21a747a937ce7c43f8afa60 | Diverged; merge base #128 head; 2 ahead and 25 behind #129 | Experimental alternate; not a deletion-confirmed orphan |
| feat/n2e-writer-cli-signer-20261126 | 7e552e4c7df0f146c4041621cd87f53c8cdac5c1 | Ancestor of #129 | Active PR #126 branch |
| feat/n2e-joint-handle-manifest-20261126 | 68fa9da19fbc068b7187f405f563de61017c5c83 | Ancestor of #129 | Active PR #125 branch |
| feat/n2e-identity-main-20261124 | ba22b8138a1fc92cb71f06069b5cc4726498955b | Ancestor of #125 | PR #111 source history; retain |

The alternate Provider branches share ancestry but must not be treated as exact duplicates. Their branch-specific code and docs differ.

## E. Credential / Source-Time branches

| Branch | HEAD SHA | Relationship / known status |
|---|---|---|
| feature/n2e-capture-secret-provider-selection-20261116 | e8867d8247b80a2889f572bf1cc8269e2ddaf23e | SHA obtained; full PR mapping/compare pending |
| feature/n2e-windows-credential-provider-20261116 | eb54661c6153b18ed3459312e12ca4ad0d609266 | PR #94 merged |
| feature/pr94-offline-provider-selection-20261122 | 861dc6fd6dc8be9436e26ad3ff62a0ed020ac0d5 | #94 branch plus 2 commits; likely downstream selector work, preserve |
| feature/windows-credential-manager-provider-20261113 | 6581f8bee8410826db662c656d450d613a52af3c | SHA obtained; full ancestry/PR mapping pending |
| design/runtime-secret-provider-integration-20261122 | cf93816ca4ee2e61f2c124e0c792e947810456f1 | SHA obtained; design branch |
| feat/runtime-secret-provider-wiring-20261122 | 1f60374731176c5f9d1d9865f2efffddd1f97baa | SHA obtained; implementation branch |
| docs/provider-source-time-investigation-20261119 | c72161523185ea5448a779bec1c83947bb779ed0 | SHA obtained; investigation record |
| docs/runtime-provider-realtime-validation-20261123 | 1eeacc499455741a58fd86d1490d3145c3bf9f1b | SHA obtained; validation record |
| fix/n2e-source-time-fail-closed-20261116 | d7dcef3de6c8e41d2c6eee8c22107ceb61778f81 | PR #98 head |
| integration/n2e-credential-provider-source-time-20261116 | b915e8748112e6322d5646a3a6bec58d53c75197 | PR #99 head; #98 + 30 commits |
| integration/n2e-identity-sourcetime-20261116 | 71435ee16fb0aa445a528512cb547b0642017f00 | PR #90 head |

These branches are semantically related but not necessarily duplicates. Source-Time contract, credential selection, Windows Credential Manager wiring, deployment readiness, and real-time validation are distinct change scopes. Preserve until PR/commit ancestry and final code path are reviewed.

## F. Shared Consumer/SQLite path and older integration branches

| Branch | HEAD SHA | Evidence |
|---|---|---|
| fix/n2e-db-path-contract-main-20261115 | f55b69a2946a05692aa3ebe5c1c3db97bcb727af | Diverged from current Main; 2 ahead / 16 behind from 2025 baseline ancestor |
| fix/n2e-explicit-operational-db-root-20261113 | 11b7383e15a50c2cbeafc07b5ee6c87f410d1a2a | Diverged; extensive changes in DB path, Consumer API, operational config/scripts |
| integration/n2e-consumer-dbpath-bridgeoptout-20261115 | 64743d9c56811ceb0145ea5509cce21e81bfa3f0 | Ancestor branch for #90 base lineage, but diverged relative to no-raw-readback path |
| integration/n2e-capture-no-raw-readback-20261116 | 5a0e3c04f67e38495ad00e4fdaf962fd155fde98 | #92 base; base for the Writer–Consumer physical identity test sequence |
| integration/n2e-writer-consumer-identity-test-20261116 | 913788b57e8cce28c7c9bf0487b7fa76f185cb67 | #92 head; 1 test commit after its base |
| integration/n2e-runtime-identity-handshake-20261116 | d65ca11516bc1d98344545ebb27309879eecae24 | #93 head; #92 + 17 commits |
| fix/pr93-writer-manifest-test-store-fixture-20261116 | 31b6e7cc0a06cdd26b62ebf3115bea9d968916ad | #97 head; #93 + 1 fixture commit |
| integration/n2e-writer-manifest-identity-20261116 | 52be4345a2bff3ef48bd891ede9dbd7bea802a6d | SHA obtained; ancestry relation pending |
| integration/n2e-operational-root-credential-20261116 | f907dd38b8e146aee01e1120883760048fc4189d | SHA obtained; ancestry relation pending |
| integration/n2e-operational-root-credential-handshake-20261116 | cdb6c1b1229d4c40d43c1e01c8993f9e6114fd2c | SHA obtained; ancestry relation pending |
| fix/n2e6-shared-writer-consumer-path-20261111 | 5bbd27e174c3fd0c902d3522d51415467fc04a03 | SHA obtained; ancestry relation pending |
| fix/n2e8-explicit-shared-db-path-20261111 | 80a3f34331ab0a64eef21578190a4b36b4e37b6a | SHA obtained; ancestry relation pending |

Main comparisons must be interpreted with their common merge base. The older path branches contain changes in consumer bridge, DB path, SQLite identity, validation, and operational scripts. They are not deletion candidates based on their names.

## G. Issue #22 and Consumer branch subset

The following refs had SHA successfully retrieved; their full PR association and individual Main unique-commit counts remain pending:

| Branch | HEAD SHA |
|---|---|
| feat/issue22-consumer-api-only-diagnostics-20261025 | 4fedf5ae0f31824c2015cac4400dcec65c3c9df5 |
| feat/issue22-shared-market-capture-writer-20261022 | 476765169e22154c556685df8d3c915120267a1b |
| feat/issue22-bounded-persistent-market-feed-20261022 | de6a2fde10f8ac52101d9db2a46e693c6fcecfcd |
| feat/issue22-bounded-run-policy-guard-20261024 | b5c198d9d0a5f108abf91eb6d9e8314caa3e9f87 |
| feat/issue22-durable-feed-state-synthetic-20261024 | be356a3c885526e82c50d04d0002de339126bf99 |
| feat/issue22-realtime-orderbook-shadow-design-20261022 | 57c21e049ebf5b1229db7c1ff4f09704a36b6935 |
| feat/issue22-runtime-market-state-diagnostics-20261024 | 6f13694b61706d4b23973e2088183614921ab58a |
| feat/issue22-runtime-rejection-reasons-20261024 | 0bfae4f62baaf96134619878a8978697e0a86ab0 |
| fix/issue22-consumer-market-runtime-wiring-20261022 | 938e2421d6e37e0f5da214c117de9d5909af65e8 |
| fix/issue22-opt-in-market-capture-launcher-20261020 | 7f50be8e227a7748f181f5b78d5bcaf9249900d8 |
| fix/issue22-capture-restart-args-20261030 | e0f5802682e25ce080706d45b3a021317b31cbb1 |
| fix/issue22-capture-session-finalization | 7f32b02e3a21159a7aeb5ee07d22ac6688874e2a |
| fix/issue22-manifest-numeric-return-code-20261030 | 83c9c7f97f02aebcf8805272fe3d0b09189aebe0 |
| fix/issue22-one-shot-failclosed-capture-20261023 | c37c519d94d01da354acf920aace8fcaed3196ea |
| issue22-budgeted-capture-runner-20261020 | 9981df1097a05c9680f70f269c51aba9038c0305 |
| issue22-capture-hardening-20261020 | 44397c5b92c7c0867802d0061c93a95561d01027 |
| test/issue22-shared-writer-poller-synthetic-20261022 | 1519386d02942633573ab29db2cfe8f0f21b6240 |
| test/issue22-writer-lock-session-finalization-20261024 | 55957e3003fb1e764b4b313e47aaf344ebd4e669 |
| test/issue22-wal-lifecycle-acceptance-20261024 | 327dfec4f77c4871fa4050e97ae48d0b022fe836 |
| validation/issue22-bwu18-source-time-cursor-20261102 | 937e81ec6247b35cb6a1be7f7308c899e5ab43e3 |

Do not collapse these into N2-E duplicates. Bounded feed state, capture lifecycle, Writer lock and WAL acceptance, cursor validation, and diagnostic reports have separate roles.

## H. Confirmed exact HEAD aliases

| Branch A | Branch B | Shared HEAD SHA | Meaning |
|---|---|---|---|
| backup/pre-consumer-api-batch2-master-contract-20260924 | backup/consumer-api-batch1-pass-20260924 | 948cbea4ebadee06f16fc669f467cda148ef36cf | Exact same commit/ref target |
| feat/n2e-provider-trust-challenge-clean-20261126 | PR #129 head | 9271ddd46e5826b9b5532a0d0837db8187207979 | Same active branch ref |
| fix/n2e-provider-preflight-20261126 | PR #130 head | f8a3e956528d47a2388116312be6ad6389615a55 | Same active branch ref |

Other comparisons:
- `backup/consumer-api-batch2-master-contract-pass` is at 3b82903..., and contains `948cbea...` as an ancestor in the visible top commit list. It is not the same HEAD as the two aliases above.
- `feat/n2e-identity-main` is the parent ancestor of #125's implementation branch.
- `feat/n2e-joint-handle-manifest` is exactly #125 head.
- `feat/n2e-provider-trust-challenge` and `...-final` are divergent alternatives, not exact duplicate refs.

## I. Full inventory completion status

- Complete remote branch count: **222**.
- Role/name-filtered candidate count: **110**.
- Refs with actual SHA captured in this document: priority subset only.
- PR-linked N2-E refs: #90, #92, #93, #94, #97, #98, #99, #111, #119–#130 documented above.
- PR #94 is the sole merged PR in the listed N2-E sequence; #90/#92/#93/#97/#98/#99 are closed and unmerged; #111 and #119–#130 are open drafts.
- Exact branch SHA alias: two backup refs at 948cbea... confirmed.
- Unique commits vs Main: graph comparison available for selected core branches; not independently tallied for all 110 candidate branches.
- Non-PR branch refs: some mapped by SHA but full PR/issue/tag/worktree reference check remains incomplete.
- Remaining uninspected branches, including the rest of Issue #22, Source-Time, P0, backups, promotion/restack, and operational recovery branches, must remain **UNCLASSIFIED / DO NOT DELETE**.

## J. Recommended disposition

### Preserve
- #125–#130 active candidate chain and all direct ancestors.
- #119/#121/#124 separate work-order/design/intake history.
- #90/#92/#93/#97/#98/#99 closed-unmerged records and their unique evidence.
- #94 merged branch history.
- #120/#122/#123 divergent design/blocked evidence.
- All Issue #22, Source-Time, operational capture, test, validation and backup branches until complete reference analysis.

### Superseded implementation candidates (do not merge into active chain)
- #111 implementation branch `feat/n2e-identity-main` is superseded as the next code candidate by #125 but remains an ancestor and historical reference.
- `feat/n2e-joint-handle-manifest` is active PR #125, not a redundant branch.
- #120/#122/#123 overlap older identity/manifest implementation concepts; preserve their unique docs and stop findings, do not merge their code into #125–#130.

### Deletion review only — not approved for deletion
- `feat/n2e-provider-trust-challenge-final-20261126`: alternate branch with 2 commits on #128 base and 25 commits behind #129; inspect PR/refs/worktrees and preserve its unique changes if any.
- `feat/n2e-provider-trust-challenge-20261126`: diverged alternate Provider implementation; 19 ahead / 25 behind #129; not an exact duplicate.
- `chore/n2e-pr129-mergeability-check-20261126`: no matching PR discovered; one unique mergeability investigation commit above #128; preserve until issue/reference check.
- `backup/pre-consumer-api-batch2-master-contract-20260924`: exact same HEAD as `backup/consumer-api-batch1-pass`; duplicate alias candidate only, preserve until backup policy and consumers confirmed.
- `backup/consumer-api-batch2-master-contract-pass`: related ancestor/descendant backup, not same HEAD; do not group with exact alias.

No deletion is approved by this inventory.

## K. Outstanding exact work

1. Capture actual HEAD SHA for all remaining 112 remote branches (the exact 222-branch list is retained from paged search but not embedded in this focused N2-E file).
2. Map all 222 branches to OPEN/CLOSED/MERGED PR heads and bases, and record no-PR explicitly.
3. Inspect refs/tags/releases, branch protection and all repository uses before any delete review.
4. Count commits not reachable from Main for the complete candidate set, not just ahead/behind compare counts.
5. Verify unique file-level diffs for likely duplicates and document content-preservation plan.
6. Only after independent review, produce a separate deletion proposal. Do not delete as part of inventory work.

## Current safety status

- No branch deletions or renames.
- No PR merges or closures.
- Main unchanged.
- No GitHub Actions.
- No Gateway runtime/configuration, credentials, secrets, or operational DB accessed.
- Overall N2-E operational acceptance: **NOT PROVEN**.
