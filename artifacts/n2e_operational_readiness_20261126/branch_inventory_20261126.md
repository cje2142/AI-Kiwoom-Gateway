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
| #130 | fix/n2e-provider-preflight-20261126 | b977c065b4d229966f47cfe61c1c28cab219075f | #129 head / 9271ddd46e5826b9b5532a0d0837db8187207979 | OPEN Draft | #129 exact base; current PR API HEAD at 2026-11-27 snapshot |

Validated fast-forward relations:
- #125 HEAD -> #126 HEAD: ahead 2 / behind 0.
- #126 HEAD -> #127 HEAD: ahead 1 / behind 0.
- #127 HEAD -> #128 HEAD: ahead 1 / behind 0.
- #128 HEAD -> #129 HEAD: ahead 25 / behind 0.
- #129 HEAD -> #130 HEAD: ahead 45 / behind 0 at current PR metadata snapshot (2026-11-27).
- #129 is the exact base of #130. #130 is a direct descendant of #129.
- PR #130's previous inventory SHA `4f6a917...` was stale; current PR API HEAD is `0e597806...` after subsequent branch commits.
- Relative to Main HEAD `69d64c5fbb0e1043c42a9cee2b4d873b720350a3`, current PR #130 head compares 82 ahead / 4 behind. This is a divergent review branch, not a Main-ready claim.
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
| fix/n2e-provider-preflight-20261126 | PR #130 head | 4f6a917272b250c2673faa6df2da39f420973978 | Same active branch ref |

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


## L. Expanded repository branch census — follow-up pass

### Entire remote branch census
The paginated unfiltered branch search was repeated from the first page through terminal cursor. The complete current remote branch list remains **222 branches**. The earlier figure of 75 was a keyword-search subset, not the repository total.

Actual ref SHAs have now been obtained for the additional branches listed below. The previously documented N2-E subset remains valid; this section expands the all-repository census beyond N2-E.

### Additional exact branch HEAD SHAs

#### Backup / frozen checkpoints

| Branch | HEAD SHA |
|---|---|
| backup/ci-start-failure-investigation-2026-10-12 | ada9d08b479b72af9c300aea5307e55dd003ba8e |
| backup/consumer-api-batch1-pass-20260924 | 948cbea4ebadee06f16fc669f467cda148ef36cf |
| backup/consumer-api-batch2-master-contract-pass-20260924 | 3b82903cf73f13445e8600803e34e68bff00545c |
| backup/ka10063-capture-replay-ready-20260924 | 246cafea311cfcb719347ffc72b51600f6ef73ae |
| backup/ka10063-normalizer-dq-pass-20260924 | 98b207384f9992bfd27eb4d9ddd52c7b590c09b5 |
| backup/ka90005-series-runner-ready-20260924 | d9746a6530f06cd26ab2d997301771f30098f141 |
| backup/ka90005-v0.2.0-freshness-gate-20260924 | 78cda569589a3711b12fae0eac631f2aae72e602 |
| backup/ka90005-v0.2.0-frozen-20260924 | 4bc47db55446c588c0e2fda6979f87718adfcb1d |
| backup/manual-20260924-phase7-preflight-90f9d02 | 90f9d026282bf397b4802f9423b2b924c0426ebb |
| backup/market-snapshot-batch1-pass-20260924 | 4b2ffd44f6a9d409d1790f44e7ea52192eb0b783 |
| backup/market-snapshot-batch2-pass-20260924 | dfb75aef6689c7a3f07b1e9a79254bffb86ef711 |
| backup/openapi-core-bridge-batch3-pass-20260924 | b811a39eb05382700143723eb6d6f25d3c21652a |
| backup/openapi-futures-batch2-pass-20260924 | 59934b8546fc9676a4dac8958f98b47938341765 |
| backup/openapi-futures-normalizer-dq-pass-20260924 | 0ced662ef01d3fc159f4f3bffc3010128af278e9 |
| backup/openapi-windows-batch1-pass-20260924 | 386f3f70447af57812b914673a43667cfc0fc2ce |
| backup/phase7-direct-runtime-preflight-pass-20260924 | 90f9d026282bf397b4802f9423b2b924c0426ebb |
| backup/phase7-direct-runtime-ready-20260924 | 460b96d475b5789f63dc01619602acf2987fdc46 |
| backup/phase7-preflight-pass-20260924 | 460b96d475b5789f63dc01619602acf2987fdc46 |
| backup/pre-ka10063-normalizer-20260924 | d9746a6530f06cd26ab2d997301771f30098f141 |
| backup/pre-ka90005-series-runner-20260924 | 78cda569589a3711b12fae0eac631f2aae72e602 |
| backup/pre-market-snapshot-batch1-20260924 | 3b82903cf73f13445e8600803e34e68bff00545c |
| backup/pre-market-snapshot-batch2-20260924 | 4b2ffd44f6a9d409d1790f44e7ea52192eb0b783 |
| backup/pre-openapi-futures-adapter-20260924 | 4ae87a0042c4a28d8fbeae414a5b3dda78e832df |
| backup/pre-openapi-futures-normalizer-dq-20260924 | b811a39eb05382700143723eb6d6f25d3c21652a |
| backup/pre-pythonpath-promotion-pr12-20261018 | a62a59f6b48d811f1dd1df092e2289b71f431b61 |
| backup/pre-pythonpath-promotion-pr13-20261018 | 6c23d813d9403f17d1c21588d8c1e2e337b957e4 |
| backup/pre-pythonpath-promotion-pr14-20261018 | 112d3d67f9fe92609a861e345cbe79f8b2b0edfb |
| backup/pre-pythonpath-promotion-pr15-20261018 | 199cc22e3d3ae857bd5d6acc54db8d857b4797ed |
| backup/pre-realtime-0b0d-20260924 | 246cafea311cfcb719347ffc72b51600f6ef73ae |
| backup/pre-realtime-normalizer-dq-20260924 | d5bf59bf8f21e9d09013ce5a2dd7193a10cd4449 |
| backup/pre-realtime-runtime-validation-20260924 | 0d9b3376cf61fd8597d13e81ae37eddd378698f1 |
| backup/pre-restack-pr12-20261018 | ff6957dc3da2c366b7ffeb6cfe8f4c880cbe809a |
| backup/pre-restack-pr13-20261018 | db3fead209b6e55ede53a30611b8265661eac3ce |
| backup/pre-restack-pr14-20261018 | 19c6744d73e466696d8cf3a79f3f2ba8e012add9 |
| backup/pre-restack-pr15-20261018 | 9deeb5f62a6d89ca5baa0c7821ddd96c3a18cab6 |
| backup/pre-sector-snapshot-batch1-20260924 | dfb75aef6689c7a3f07b1e9a79254bffb86ef711 |
| backup/pre-shadow-runtime-batch1-20260924 | aad3dcab20d9ff1c5f6a81413ec6aa437577c6fb |
| backup/pre-shadow-runtime-batch2-master-adapter-20260924 | a2be4d4cd58d69491ff07c85d12233db322daf26 |
| backup/pre-snapshot-feature-engine-20260924 | 0ced662ef01d3fc159f4f3bffc3010128af278e9 |
| backup/realtime-batch1-pass-20260924 | 49432e0e709e44aad5e2ce4fe571ad0cda3b8c0a |
| backup/realtime-batch2-pass-20260924 | 1aa9c95378a1aa327d0306ce8e2078cb18eb879e |
| backup/realtime-batch3-pass-20260924 | 0d9b3376cf61fd8597d13e81ae37eddd378698f1 |
| backup/realtime-normalizer-dq-pass-20260924 | 4ae87a0042c4a28d8fbeae414a5b3dda78e832df |
| backup/realtime-runtime-validation-ready-20260924 | d5bf59bf8f21e9d09013ce5a2dd7193a10cd4449 |
| backup/safeoffline-pythonpath-restore-20261015 | 5883c183878f36409a7aa1a304a916ea04b150e1 |
| backup/sector-snapshot-batch1-pass-20260924 | aad3dcab20d9ff1c5f6a81413ec6aa437577c6fb |
| backup/shadow-runtime-batch1-pass-20260924 | a2be4d4cd58d69491ff07c85d12233db322daf26 |
| backup/shadow-runtime-batch2-master-integration-pass-20260924 | 213670dc1c222231ee478b19986bcbd2cbb95203 |
| backup/snapshot-feature-batch1-pass-20260924 | 8ac3ddc23e1252d09be3cf4dd7445fa66702e4aa |
| backup/stock-optin-build-failure-20261014 | 3ded1a7c9a172616ced34c7e74aade60f6305a1d |

#### Documentation / integration / governance / operational

| Branch | HEAD SHA |
|---|---|
| change/stock-realtime-opt-in-20261124 | 61ae795fafc1e5e9a0819edfafa70fdf28e51cd7 |
| ci/targeted-market-runtime-tests-2026-10-12 | eb7b26d3b60f7be90c575a405b71b262ae419db4 |
| delivery/safeoffline-main-scope-20261018 | 3b999f69afe88f50685c07087da5138f8b8daa08 |
| docs/current-gateway-state-20261123 | 5631054fef3d0b2ac5541375bfc08f0dbc6d3f2f |
| docs/gateway-normalization-3-stage-plan-20261105 | 389849a0dd922dee48f4b7d863d11fef83f74983 |
| docs/github-codex-shared-work-record-20261126 | cd34bdac7367b10d9952bde119615d7ae16a46d5 |
| docs/handoff-20261125-runtime-recovery | e6ca9fb122d19686b362af565d04146b0270dd9f |
| docs/handoff-continuation-20261018 | 430f7b30c64cbfb54edb74e4b0f9f3a6c1e2d8db |
| docs/handoff-continuation-20261030 | 4a1d0733d3fb23862db27909e017691ea8041594 |
| docs/handoff-continuation-20261103-v9 | 6ea6243af0434809cfc92f8da7271ec819257d2a |
| docs/handoff-continuation-20261104-bwu19-review | 14d42ece0116d29bc07cd006409ddd281b04592e |
| docs/handoff-continuation-20261104-v10 | f6249ecafd7b407e2404534225c4c63298180ef9 |
| docs/handoff-continuation-20261110 | 1a0aa0da4ade6573a5a10080eca682a6edc45efd |
| docs/issue22-adapter-consumer-runtime-identity-20261105 | 3dfcaa4f5c4238dae9b328615b2b5d2ba09806c6 |
| docs/issue22-bounded-feed-operating-policy-20261024 | 281c80958b79ed849178f44d6c95a68047a2b82a |
| docs/issue22-grouped-post-capture-validation-20261022 | 92af7240cc62441e0736c9c3da59c19a9e6cac8b |
| docs/issue22-grouped-postmarket-validation-20261023 | 96af36d871747dd6fb800a032a05a79af1b4cc99 |
| docs/issue22-implementation-gap-review-20261024 | a49df8b2595eeab45b2fd8f2c95a706e6e182137 |
| docs/issue22-runtime-observation-approval-packet-20261024 | 4ea0d9a126784c4f10d795d527b4804dc726b229 |
| docs/issue22-stepwise-plan-20261026 | c778a2743f6f35f7b7e70d46c9ae6424c65f419e |
| docs/issue22-validation-handoff-20261020 | 1da5175a2c3f6ee84731f8ac31e47531ecce8269 |
| docs/issue23-continuation-contract-20261019 | 5c914c7efd7e91a9ae8da102ce9bbf8376b221f9 |
| docs/ops-normalization-handoff-20261119 | 7e8805aa79cfa904ec76594981461046d9b0b3ac |
| docs/postmerge-safeoffline-validation-20261018 | 575ee86cdf4b5f7d92b6a7ee0415b251b732ba2b |
| docs/private-project-review-policy-20261109 | adce5542db0cec30615c650af72649c2540ecf4e |
| docs/project-boundary-clarification-20261013 | 0c1ddc23df6ab9faf911797d1024c74468e5a4fe |
| docs/provider-source-time-investigation-20261119 | c72161523185ea5448a779bec1c83947bb779ed0 |
| docs/realtime-ingress-diagnosis-20261119 | efc4a7648426c98372a2a1297c6e9560de06d5b2 |
| docs/registry-diagnostic-validation-20261125 | 085a83d652cfb9fa109f7c3f9e05ba5f96ffa42d |
| docs/repository-normalization-20261125-current-main | 75d0e2dc64ac04e2c7363eb52e6c3001e341e2e0 |
| docs/repository-normalization-20261125-followup | 90569e62ce9bb8becdff45e0545912bc8efa042a |
| docs/repository-normalization-review-20261105-clean | c0e830d3df63a3d0fd482c4b6eb4442509aaf0b5 |
| docs/repository-normalization-review-20261105 | b778928278c9e66f8eceff18b9bcf590cc13a59e |
| docs/repository-state-registry-20261123 | acb3be79ed002931266cecfc32848c409eebd3ed |
| docs/runtime-provider-realtime-validation-20261123 | 1eeacc499455741a58fd86d1490d3145c3bf9f1b |
| docs/safeoffline-handoff-20261016 | 70cde2cff8a5df53b747d55d367441f48bfd6b71 |
| docs/safeoffline-merge-reference-fix-20261018 | 954251107156ccb047ed5b3a204cf864b5776d9b |
| docs-private-review-policy-20261109 | 9e36cde6fbaaea0d9f71722146a31c60a8c5e204 |
| draft/issue22-stock-optin-guard-20261023 | cb373f50caa052da637c66d461ad221c56874aa0 |
| feat/p0-source-time-ab-collector-20261125 | f262c64dcb93b2e4070c666f93448a81ef483469 |
| feature/rest-auth-composition-test-20261119 | 04c2d5bfaa6d798ce9aadb0844806a4fca3c0fff |
| fix/issue4-stale-bundle-notifications-20261018 | da4df416ce958158b1d819a358f0a86c41300d7e |
| fix/source-time-exact-gate-main-20261124 | 1c4e4c7f623b482da083e3ff4f8d1b818098c37f |
| governance/repository-preservation-standard-20261112 | 7ad15ca991e00f8309c7ca4d68fce455b31652b0 |
| governance/scope-lock-deploy-20261110 | 6db0e4cf3bdad7f886f95e1f87ca731bc3767722 |
| incident-recovery/issue22-post-violation-review-20261019 | 0824b3dd602a9f4425579e01213d031040122726 |
| integration/main-based-gateway-20261112 | 92d4efd4bb1a4b47d82055982b45b94c70248d13 |
| integration/n1-n2-minimal-20261112 | 252c2e78bb72588340964e2729bc9c59bb2a73eb |
| issue22-budgeted-capture-runner-20261020 | 9981df1097a05c9680f70f269c51aba9038c0305 |
| issue22-capture-hardening-20261020 | 44397c5b92c7c0867802d0061c93a95561d01027 |
| issue22-market-bridge-stage5 | b291be9c98ea2ee90120bacd6443200553003ca3 |
| issue22-request-budget-guard-20261020 | d61fc845b115bd6293714bdfe236d4dfb7b0a7dc |
| ops/intraday-runtime-checkpoint-2026-10-12 | f22755664392dba374a2782dc19fa158a1d2fcfe |

#### Promotion / restack / review / test / tooling / validation

| Branch | HEAD SHA |
|---|---|
| promote/pr12-pythonpath-test-20261018 | 981235dd65ac2229547c3fc0b094bde037aa574b |
| promote/pr13-pythonpath-test-20261018 | 9c21c6821651328b134ac4308e6c117b2a47ea6e |
| promote/pr14-pythonpath-test-20261018 | 876b79342f9eaf7f7118344f688f97cd9b826a23 |
| promote/pr15-pythonpath-test-20261018 | 290f1dbe292c430eb816b8d618d327d53e51247a |
| restack/pr12-20261018 | a62a59f6b48d811f1dd1df092e2289b71f431b61 |
| restack/pr13-20261018 | 6c23d813d9403f17d1c21588d8c1e2e337b957e4 |
| restack/pr14-20261018 | 112d3d67f9fe92609a861e345cbe79f8b2b0edfb |
| restack/pr15-20261018 | 199cc22e3d3ae857bd5d6acc54db8d857b4797ed |
| review/issue22-feed-lifecycle-acceptance-20261023 | d88cd97212b72419bd50f6ec544465d8cd206cee |
| review/pr12-pythonpath-behavior-tests-20261018 | 132b6315bc5ca2ec73d898c0dc52b355fecda2d5 |
| review/pr12-pythonpath-behavior-tests-v2-20261018 | 44c07bdc9c40645822a1e4c72befb06747e1e9d7 |
| review/pr12-pythonpath-behavior-tests-v3-stack-20261018 | 2026d534b46aeaa7d59f3222c7ee750fab1a63bd |
| review/pr103-offline-selector-main-20261123 | c7d080af9be3cf9e9a82c664af8fa51a0f784566 |
| review/pr95-capture-provider-main-20261123 | 0db2e837eccb657f284da3d9b14fe1392b2ad6d4 |
| review/pr106-capture-provider-current-main-20261123 | 483acfe8d51a83c06b3e76a6d732f63b2fd2657b |
| test/consumer-bundle-interleaving-2026-10-12 | 95ea2dc645181b034e3f0d2ba23c17f09ac2a929 |
| test/consumer-fixed-clock-20261109 | ee1e9272d2e1a62b98bd215a50b44afe69f95fd8 |
| test/consumer-generation-asof-contract-2026-10-12 | 19c6530177f1e51c1b392134c5a250a8115d7d14 |
| test/issue22-diagnostics-contract-hardening-20261028 | 302939d355a518ddca5b00aeafe13bb03a3432cb |
| test/issue22-diagnostics-freshness-boundaries-20261028 | 0628475a6d5d0f378379279a5a8176d9a60e954d |
| test/issue22-explicit-cursor-contract-20261028 | 80902b9edd5a6440c5eedb9fe97fa7a4957fa36d |
| test/issue22-poller-restart-schema-20261024 | 955630cadae14e14bb3a7f02782ab36d116d9f5f |
| test/issue22-runtime-rejection-reason-coverage-20261024 | 2ddd5350c58adc72b7f4c9b637426890649746d6 |
| test/issue22-shared-writer-poller-synthetic-20261022 | 1519386d02942633573ab29db2cfe8f0f21b6240 |
| test/issue22-synthetic-feed-lifecycle-20261024 | 8f964c733f4a9ed53458006256ac8a58523c0113 |
| test/issue82-source-time-synthetic-contract-20261110 | ad41ecefddc7936ceaa8261a5650dfd54987ce81 |
| test/n2e-capture-ack-guard-20261116 | 06dc58c61f0d06d6dded62d621bc375e6a517cba |
| test/offline-provider-consumer-contract-20261122 | 00fb9b5418d4345cf1a90c55e4c711849a3e4b90 |
| test/stale-bundle-subscriber-contract-2026-10-12 | 5e33be9f20ce594868965306cf4e5348b4ef65ec |
| test/stale-market-accept-contract-2026-10-12 | 5450fd91fb96e6ad1c01899a8f6b65c78bc59066 |
| test/stale-subscriber-main-baseline-20261018 | b92c158b40d625c8b89813d7212cd0f67b90c295 |
| test/stock-ingestion-runtime-20261013 | e653d111a1499d41d03ad9e14a2b16b3a192b1cf |
| tooling/issue22-bwu17-window-0930-1100-20261102 | c3c8bbda4bfd13991f54e929c37b879540fa3388 |
| tooling/issue22-fresh-input-harness-20261029 | 12518117cc8cace8dd8a2676a504ffdc946c5a81 |
| tooling/safe-offline-local-validation-20261014 | 453490fe5c55e5acf16e6f3be1520d0a0ae0f304 |
| validation/issue22-bwu18-source-time-cursor-20261102 | 937e81ec6247b35cb6a1be7f7308c899e5ab43e3 |
| validation/safeoffline-latest-candidate-20261018 | 290f1dbe292c430eb816b8d618d327d53e51247a |
| verify/quality-report-extraction-20261124 | 7108ec3a710e6a50fd2b10bfdca526e001303956 |

### Additional PR-to-branch SHA mappings confirmed

| PR | Branch | Head SHA | Base branch | State |
|---:|---|---|---|---|
| #131 | docs/github-codex-shared-work-record-20261126 | cd34bdac7367b10d9952bde119615d7ae16a46d5 | main | OPEN Draft |
| #118 | docs/registry-diagnostic-validation-20261125 | 085a83d652cfb9fa109f7c3f9e05ba5f96ffa42d | main | OPEN Draft |
| #117 | docs/repository-normalization-20261125-followup | 90569e62ce9bb8becdff45e0545912bc8efa042a | main | CLOSED merged |
| #116 | feat/readonly-bridge-diagnostic-current-main | b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd | main | OPEN Draft |
| #115 | feat/readonly-bridge-diagnostic-20261125 | f5f379876d60eff5a154b9b901c730f345a3cc16 | main | CLOSED unmerged |
| #114 | docs/repository-normalization-20261125-current-main | 75d0e2dc64ac04e2c7363eb52e6c3001e341e2e0 | main | CLOSED merged |
| #112 | change/stock-realtime-opt-in-20261124 | 61ae795fafc1e5e9a0819edfafa70fdf28e51cd7 | main | OPEN Draft |
| #110 | fix/source-time-exact-gate-main-20261124 | 1c4e4c7f623b482da083e3ff4f8d1b818098c37f | main | CLOSED merged |
| #109 | docs/current-gateway-state-20261123 | 5631054fef3d0b2ac5541375bfc08f0dbc6d3f2f | main | CLOSED unmerged |
| #108 | fix/rest-shadow-secret-provider-selector | 4bcac4922181c463c14a2e0defd63d5d89a5ccde | main | CLOSED merged |
| #107 | review/pr106-capture-provider-current-main-20261123 | 483acfe8d51a83c06b3e76a6d732f63b2fd2657b | main | CLOSED merged |
| #106 | review/pr95-capture-provider-main-20261123 | 0db2e837eccb657f284da3d9b14fe1392b2ad6d4 | main | CLOSED unmerged |
| #105 | review/pr103-offline-selector-main-20261123 | c7d080af9be3cf9e9a82c664af8fa51a0f784566 | main | CLOSED merged |
| #104 | docs/repository-state-registry-20261123 | acb3be79ed002931266cecfc32848c409eebd3ed | main | CLOSED unmerged |
| #103 | feature/pr94-offline-provider-selection-20261122 | 861dc6fd6dc8be9436e26ad3ff62a0ed020ac0d5 | feature/n2e-windows-credential-provider-20261116 | CLOSED unmerged |
| #102 | feature/pr94-offline-provider-selection-20261122 | 861dc6fd6dc8be9436e26ad3ff62a0ed020ac0d5 | main | CLOSED unmerged |
| #101 | docs/ops-normalization-handoff-20261119 | 7e8805aa79cfa904ec76594981461046d9b0b3ac | main | OPEN Draft |
| #100 | fix/consumer-reconnect-pythonpath-20261118 | e33524271986c7da86c78a4ee33bc266e0f65aa8 | main | CLOSED merged |
| #96 | test/n2e-capture-ack-guard-20261116 | 06dc58c61f0d06d6dded62d621bc375e6a517cba | feature/n2e-capture-secret-provider-selection-20261116 | CLOSED unmerged |
| #95 | feature/n2e-capture-secret-provider-selection-20261116 | e8867d8247b80a2889f572bf1cc8269e2ddaf23e | feature/n2e-windows-credential-provider-20261116 | CLOSED unmerged |

Notes:
- #102 and #103 share the exact same head branch and SHA, but have different base branches and distinct PR-level change scopes. This is a same-head multiple-PR case, not two separate branches.
- #105 and #107 are merged follow-up PRs in the offline/explicit capture Provider selection line.
- #110 is the merged Source-Time exact gate; PR #99 later builds on a prior Source-Time/credential provider lineage but is not the same PR.
- #114/#117 are merged repository normalization docs. #118/#131 are separate open registry and shared-work records.
- #115 is closed/unmerged, while #116 is a later open diagnostic candidate; inspect their exact diffs before any cleanup.

### Confirmed additional same-SHA branch aliases

| SHA | Branches sharing exact HEAD |
|---|---|
| 948cbea4ebadee06f16fc669f467cda148ef36cf | backup/pre-consumer-api-batch2-master-contract-20260924; backup/consumer-api-batch1-pass-20260924 |
| 90f9d026282bf397b4802f9423b2b924c0426ebb | backup/manual-20260924-phase7-preflight-90f9d02; backup/phase7-direct-runtime-preflight-pass-20260924 |
| 460b96d475b5789f63dc01619602acf2987fdc46 | backup/phase7-direct-runtime-ready-20260924; backup/phase7-preflight-pass-20260924 |
| d9746a6530f06cd26ab2d997301771f30098f141 | backup/ka90005-series-runner-ready-20260924; backup/pre-ka10063-normalizer-20260924 |
| 78cda569589a3711b12fae0eac631f2aae72e602 | backup/ka90005-v0.2.0-freshness-gate-20260924; backup/pre-ka90005-series-runner-20260924 |
| 3b82903cf73f13445e8600803e34e68bff00545c | backup/consumer-api-batch2-master-contract-pass-20260924; backup/pre-market-snapshot-batch1-20260924 |
| 4b2ffd44f6a9d409d1790f44e7ea52192eb0b783 | backup/market-snapshot-batch1-pass-20260924; backup/pre-market-snapshot-batch2-20260924 |
| b811a39eb05382700143723eb6d6f25d3c21652a | backup/openapi-core-bridge-batch3-pass-20260924; backup/pre-openapi-futures-normalizer-dq-20260924 |
| 0ced662ef01d3fc159f4f3bffc3010128af278e9 | backup/openapi-futures-normalizer-dq-pass-20260924; backup/pre-snapshot-feature-engine-20260924 |
| 246cafea311cfcb719347ffc72b51600f6ef73ae | backup/ka10063-capture-replay-ready-20260924; backup/pre-realtime-0b0d-20260924 |
| 4ae87a0042c4a28d8fbeae414a5b3dda78e832df | backup/pre-openapi-futures-adapter-20260924; backup/realtime-normalizer-dq-pass-20260924 |
| d5bf59bf8f21e9d09013ce5a2dd7193a10cd4449 | backup/pre-realtime-normalizer-dq-20260924; backup/realtime-runtime-validation-ready-20260924 |
| 0d9b3376cf61fd8597d13e81ae37eddd378698f1 | backup/pre-realtime-runtime-validation-20260924; backup/realtime-batch3-pass-20260924 |
| dfb75aef6689c7a3f07b1e9a79254bffb86ef711 | backup/market-snapshot-batch2-pass-20260924; backup/pre-sector-snapshot-batch1-20260924 |
| aad3dcab20d9ff1c5f6a81413ec6aa437577c6fb | backup/pre-shadow-runtime-batch1-20260924; backup/sector-snapshot-batch1-pass-20260924 |
| a2be4d4cd58d69491ff07c85d12233db322daf26 | backup/pre-shadow-runtime-batch2-master-adapter-20260924; backup/shadow-runtime-batch1-pass-20260924 |
| 213670dc1c222231ee478b19986bcbd2cbb95203 | backup/shadow-runtime-batch2-master-integration-pass-20260924; backup/shadow-runtime-batch2-master-adapter-20260924 |
| a62a59f6b48d811f1dd1df092e2289b71f431b61 | backup/pre-pythonpath-promotion-pr12-20261018; restack/pr12-20261018 |
| 6c23d813d9403f17d1c21588d8c1e2e337b957e4 | backup/pre-pythonpath-promotion-pr13-20261018; restack/pr13-20261018 |
| 112d3d67f9fe92609a861e345cbe79f8b2b0edfb | backup/pre-pythonpath-promotion-pr14-20261018; restack/pr14-20261018 |
| 199cc22e3d3ae857bd5d6acc54db8d857b4797ed | backup/pre-pythonpath-promotion-pr15-20261018; restack/pr15-20261018 |
| adce5542db0cec30615c650af72649c2540ecf4e | docs/private-project-review-policy-20261109; fix/market-snapshot-schema-timestamps-20261109 |

These exact aliases show duplicated refs, but many are intentionally named preservation checkpoints. They are not automatically deletion candidates.

### Additional Source-Time / Provider and Consumer SHAs

| Branch | HEAD SHA |
|---|---|
| feature/n2e-capture-secret-provider-selection-20261116 | e8867d8247b80a2889f572bf1cc8269e2ddaf23e |
| feature/n2e-windows-credential-provider-20261116 | eb54661c6153b18ed3459312e12ca4ad0d609266 |
| feature/pr94-offline-provider-selection-20261122 | 861dc6fd6dc8be9436e26ad3ff62a0ed020ac0d5 |
| feature/windows-credential-manager-provider-20261113 | 6581f8bee8410826db662c656d450d613a52af3c |
| design/runtime-secret-provider-integration-20261122 | cf93816ca4ee2e61f2c124e0c792e947810456f1 |
| feat/runtime-secret-provider-wiring-20261122 | 1f60374731176c5f9d1d9865f2efffddd1f97baa |
| docs/provider-source-time-investigation-20261119 | c72161523185ea5448a779bec1c83947bb779ed0 |
| docs/runtime-provider-realtime-validation-20261123 | 1eeacc499455741a58fd86d1490d3145c3bf9f1b |
| integration/n2e-capture-no-raw-readback-20261116 | 5a0e3c04f67e38495ad00e4fdaf962fd155fde98 |
| integration/n2e-consumer-dbpath-bridgeoptout-20261115 | 64743d9c56811ceb0145ea5509cce21e81bfa3f0 |
| integration/n2e-credential-provider-source-time-20261116 | b915e8748112e6322d5646a3a6bec58d53c75197 |
| integration/n2e-identity-sourcetime-20261116 | 71435ee16fb0aa445a528512cb547b0642017f00 |
| integration/n2e-operational-root-credential-20261116 | f907dd38b8e146aee01e1120883760048fc4189d |
| integration/n2e-operational-root-credential-handshake-20261116 | cdb6c1b1229d4c40d43c1e01c8993f9e6114fd2c |
| integration/n2e-runtime-identity-handshake-20261116 | d65ca11516bc1d98344545ebb27309879eecae24 |
| integration/n2e-writer-consumer-identity-test-20261116 | 913788b57e8cce28c7c9bf0487b7fa76f185cb67 |
| integration/n2e-writer-manifest-identity-20261116 | 52be4345a2bff3ef48bd891ede9dbd7bea802a6d |
| fix/n2e6-shared-writer-consumer-path-20261111 | 5bbd27e174c3fd0c902d3522d51415467fc04a03 |
| fix/n2e8-explicit-shared-db-path-20261111 | 80a3f34331ab0a64eef21578190a4b36b4e37b6a |
| fix/n2e-db-path-contract-main-20261115 | f55b69a2946a05692aa3ebe5c1c3db97bcb727af |
| fix/n2e-explicit-operational-db-root-20261113 | 11b7383e15a50c2cbeafc07b5ee6c87f410d1a2a |
| fix/n2e-source-time-fail-closed-20261116 | d7dcef3de6c8e41d2c6eee8c22107ceb61778f81 |
| fix/n2e-provider-preflight-20261126 | 4f6a917272b250c2673faa6df2da39f420973978 |

### Expanded PR state classification from PR metadata

- Merged and retain history: #94, #100, #105, #107, #108, #110, #114, #117.
- Closed but unmerged historical candidates: #90, #92, #93, #95, #96, #97, #98, #99, #102, #103, #104, #106, #109, #115.
- Open Draft candidates: #101, #111, #112, #116, #118, #119–#131 (where individually checked, #119–#131 are still candidates).
- PR #102 and #103 point to the same branch and exact HEAD SHA but have different Base branches; do not treat this as two independent branch refs.
- PR #110 is merged Source-Time exact-gate work. PR #108 is merged REST Shadow secret-provider selector. PR #94 is merged Windows Credential Manager provider; these are already historical Main-line changes, not delete candidates.

### Updated completion assessment

- Complete paginated remote branch names: **222 / 222**.
- Actual ref HEAD SHA: **broad coverage collected across N2-E, backups, Source-Time, Issue #22, test, tooling, governance, promotion/restack and docs; an explicit automated 222-row machine-verified cross-check was not completed**.
- N2-E related and PR-connected head SHAs: captured for priority branches, including #90–#131 subset where metadata calls succeeded.
- PR association: expanded to #131, #118–#90 and Issue #22/Provider history; no-PR classification still not exhaustive.
- Main comparison / unique unmerged commits: exact ancestry established for #125–#130 and #90/#92/#93/#97/#98/#99 plus selected alternatives. Not every 222 branch was compared to Main.
- Same-SHA aliases: multiple exact backup/ref aliases listed above.
- Tag/release references, branch protection, worktree references and external issue references: **NOT CHECKED**. Therefore no branch can be approved for deletion.

## M. Final disposition

1. Preserve all PR branches and all branches with open PRs, including Draft.
2. Preserve merged PR branch history unless a separate backup-retention decision explicitly permits deletion.
3. Preserve all closed/unmerged PR branches that carry unique tests, docs, design findings or implementation history.
4. Treat same-SHA backup aliases as duplicated references, not as redundant data. If consolidation is later approved, retain at least one canonical checkpoint and archive a mapping before deleting any alias.
5. Do not merge #120/#122/#123 alternate identity implementation paths into #125–#130.
6. Do not merge alternate Provider branches into #129/#130 without a code review of the divergent changes.
7. The current inventory does not authorize any deletion.
8. Main remains unchanged. No Actions, Gateway runtime, credentials, secrets, operational DB, REST/OAuth/API or Production capture used.
9. Overall N2-E operational acceptance remains **NOT PROVEN**.


## N. Supplemental verification — 2026-11-26 evening

### Latest ref and PR reconciliation
- Paged branch search was repeated to the terminal cursor. It again returned **222 remote branches** across pages 1–3.
- Main was re-read at `69d64c5fbb0e1043c42a9cee2b4d873b720350a3`.
- PR #119–#131 metadata was fetched again. All thirteen PRs are OPEN, Draft, and Unmerged. Exact branch, head SHA, base, and changed-file values are in the connector result for this review; key #125–#130 chain is tabulated in section A.
- Current #130 HEAD is `4f6a917272b250c2673faa6df2da39f420973978`; its base is #129 HEAD `9271ddd46e5826b9b5532a0d0837db8187207979`; changed files: 8. It remains OPEN/Draft/Unmerged. The extra change was an inventory-document update, not a Main update.
- #125–#130 exact ancestry confirmed again:
  - #125 → #126: +2 / -0
  - #126 → #127: +1 / -0
  - #127 → #128: +1 / -0
  - #128 → #129: +25 / -0
  - #129 → #130: current #130 directly based on #129; no divergence in the PR base relationship.
- Current comparison to Main:
  - #130: diverged, ahead 78 / behind 4; merge base `5d70fc8b9261b3a05bdfa68b66a04a2381320a3a`; 36 changed files.
  - #129: diverged, ahead 37 / behind 4; same merge base; 35 changed files.
  - #111: diverged, ahead 7 / behind 4; same merge base; 11 changed files.
  - #124: ahead 3 / behind 0; Main itself is merge base.
- Important interpretation: 78 ahead on #130 is not equal to 78 unique new semantic commits against present Main. It includes stacked ancestry from the common merge base. Do not translate the ahead count into a number of unmerged feature commits.

### Additional actual HEAD SHAs retrieved directly from Git refs
These refs were read from `GET /git/ref/heads/{branch}`; values are authoritative for the time of this snapshot. The expanded rows are captured below to support a later machine-generated 222-row inventory.

| Branch | Actual HEAD SHA |
|---|---|
| backup/ci-start-failure-investigation-2026-10-12 | ada9d08b479b72af9c300aea5307e55dd003ba8e |
| backup/consumer-api-batch1-pass-20260924 | 948cbea4ebadee06f16fc669f467cda148ef36cf |
| backup/consumer-api-batch2-master-contract-pass-20260924 | 3b82903cf73f13445e8600803e34e68bff00545c |
| backup/ka10063-capture-replay-ready-20260924 | 246cafea311cfcb719347ffc72b51600f6ef73ae |
| backup/ka10063-normalizer-dq-pass-20260924 | 98b207384f9992bfd27eb4d9ddd52c7b590c09b5 |
| backup/ka90005-series-runner-ready-20260924 | d9746a6530f06cd26ab2d997301771f30098f141 |
| backup/ka90005-v0.2.0-freshness-gate-20260924 | 78cda569589a3711b12fae0eac631f2aae72e602 |
| backup/ka90005-v0.2.0-frozen-20260924 | 4bc47db55446c588c0e2fda6979f87718adfcb1d |
| backup/manual-20260924-phase7-preflight-90f9d02 | 90f9d026282bf397b4802f9423b2b924c0426ebb |
| backup/market-snapshot-batch1-pass-20260924 | 4b2ffd44f6a9d409d1790f44e7ea52192eb0b783 |
| backup/market-snapshot-batch2-pass-20260924 | dfb75aef6689c7a3f07b1e9a79254bffb86ef711 |
| backup/openapi-core-bridge-batch3-pass-20260924 | b811a39eb05382700143723eb6d6f25d3c21652a |
| backup/openapi-futures-batch2-pass-20260924 | 59934b8546fc9676a4dac8958f98b47938341765 |
| backup/openapi-futures-normalizer-dq-pass-20260924 | 0ced662ef01d3fc159f4f3bffc3010128af278e9 |
| backup/openapi-windows-batch1-pass-20260924 | 386f3f70447af57812b914673a43667cfc0fc2ce |
| backup/phase7-direct-runtime-preflight-pass-20260924 | 90f9d026282bf397b4802f9423b2b924c0426ebb |
| backup/phase7-direct-runtime-ready-20260924 | 460b96d475b5789f63dc01619602acf2987fdc46 |
| backup/phase7-preflight-pass-20260924 | 460b96d475b5789f63dc01619602acf2987fdc46 |
| backup/pre-consumer-api-batch1-20260924 | 8ac3ddc23e1252d09be3cf4dd7445fa66702e4aa |
| backup/pre-consumer-api-batch2-master-contract-20260924 | 948cbea4ebadee06f16fc669f467cda148ef36cf |
| backup/pre-ka10063-normalizer-20260924 | d9746a6530f06cd26ab2d997301771f30098f141 |
| backup/pre-ka90005-series-runner-20260924 | 78cda569589a3711b12fae0eac631f2aae72e602 |
| backup/pre-market-snapshot-batch1-20260924 | 3b82903cf73f13445e8600803e34e68bff00545c |
| backup/pre-market-snapshot-batch2-20260924 | 4b2ffd44f6a9d409d1790f44e7ea52192eb0b783 |
| backup/pre-openapi-futures-adapter-20260924 | 4ae87a0042c4a28d8fbeae414a5b3dda78e832df |
| backup/pre-openapi-futures-normalizer-dq-20260924 | b811a39eb05382700143723eb6d6f25d3c21652a |
| backup/pre-pythonpath-promotion-pr12-20261018 | a62a59f6b48d811f1dd1df092e2289b71f431b61 |
| backup/pre-pythonpath-promotion-pr13-20261018 | 6c23d813d9403f17d1c21588d8c1e2e337b957e4 |
| backup/pre-pythonpath-promotion-pr14-20261018 | 112d3d67f9fe92609a861e345cbe79f8b2b0edfb |
| backup/pre-pythonpath-promotion-pr15-20261018 | 199cc22e3d3ae857bd5d6acc54db8d857b4797ed |
| backup/pre-realtime-0b0d-20260924 | 246cafea311cfcb719347ffc72b51600f6ef73ae |
| backup/pre-realtime-normalizer-dq-20260924 | d5bf59bf8f21e9d09013ce5a2dd7193a10cd4449 |
| backup/pre-realtime-runtime-validation-20260924 | 0d9b3376cf61fd8597d13e81ae37eddd378698f1 |
| backup/pre-restack-pr12-20261018 | ff6957dc3da2c366b7ffeb6cfe8f4c880cbe809a |
| backup/pre-restack-pr13-20261018 | db3fead209b6e55ede53a30611b8265661eac3ce |
| backup/pre-restack-pr14-20261018 | 19c6744d73e466696d8cf3a79f3f2ba8e012add9 |
| backup/pre-restack-pr15-20261018 | 9deeb5f62a6d89ca5baa0c7821ddd96c3a18cab6 |
| backup/pre-sector-snapshot-batch1-20260924 | dfb75aef6689c7a3f07b1e9a79254bffb86ef711 |
| backup/pre-shadow-runtime-batch1-20260924 | aad3dcab20d9ff1c5f6a81413ec6aa437577c6fb |
| backup/pre-shadow-runtime-batch2-master-adapter-20260924 | a2be4d4cd58d69491ff07c85d12233db322daf26 |
| backup/pre-snapshot-feature-engine-20260924 | 0ced662ef01d3fc159f4f3bffc3010128af278e9 |
| backup/realtime-batch1-pass-20260924 | 49432e0e709e44aad5e2ce4fe571ad0cda3b8c0a |
| backup/realtime-batch2-pass-20260924 | 1aa9c95378a1aa327d0306ce8e2078cb18eb879e |
| backup/realtime-batch3-pass-20260924 | 0d9b3376cf61fd8597d13e81ae37eddd378698f1 |
| backup/realtime-normalizer-dq-pass-20260924 | 4ae87a0042c4a28d8fbeae414a5b3dda78e832df |
| backup/realtime-runtime-validation-ready-20260924 | d5bf59bf8f21e9d09013ce5a2dd7193a10cd4449 |
| backup/safeoffline-pythonpath-restore-20261015 | 5883c183878f36409a7aa1a304a916ea04b150e1 |
| backup/sector-snapshot-batch1-pass-20260924 | aad3dcab20d9ff1c5f6a81413ec6aa437577c6fb |
| backup/shadow-runtime-batch1-pass-20260924 | a2be4d4cd58d69491ff07c85d12233db322daf26 |
| backup/shadow-runtime-batch2-master-integration-pass-20260924 | 213670dc1c222231ee478b19986bcbd2cbb95203 |
| backup/snapshot-feature-batch1-pass-20260924 | 8ac3ddc23e1252d09be3cf4dd7445fa66702e4aa |
| backup/stock-optin-build-failure-20261014 | 3ded1a7c9a172616ced34c7e74aade60f6305a1d |
| change/stock-realtime-opt-in-20261124 | 61ae795fafc1e5e9a0819edfafa70fdf28e51cd7 |
| chore/n2e-pr129-mergeability-check-20261126 | d585ca9aefbdb0278f8b1f5f0e9929d93801c16b |
| ci/targeted-market-runtime-tests-2026-10-12 | eb7b26d3b60f7be90c575a405b71b262ae419db4 |
| delivery/safeoffline-main-scope-20261018 | 3b999f69afe88f50685c07087da5138f8b8daa08 |
| design/runtime-secret-provider-integration-20261122 | cf93816ca4ee2e61f2c124e0c792e947810456f1 |
| docs/current-gateway-state-20261123 | 5631054fef3d0b2ac5541375bfc08f0dbc6d3f2f |
| docs/gateway-normalization-3-stage-plan-20261105 | 389849a0dd922dee48f4b7d863d11fef83f74983 |
| docs/github-codex-shared-work-record-20261126 | cd34bdac7367b10d9952bde119615d7ae16a46d5 |
| docs/handoff-20261125-runtime-recovery | e6ca9fb122d19686b362af565d04146b0270dd9f |
| docs/handoff-continuation-20261018 | 430f7b30c64cbfb54edb74e4b0f9f3a6c1e2d8db |
| docs/handoff-continuation-20261030 | 4a1d0733d3fb23862db27909e017691ea8041594 |
| docs/handoff-continuation-20261103-v9 | 6ea6243af0434809cfc92f8da7271ec819257d2a |
| docs/handoff-continuation-20261104-bwu19-review | 14d42ece0116d29bc07cd006409ddd281b04592e |
| docs/handoff-continuation-20261104-v10 | f6249ecafd7b407e2404534225c4c63298180ef9 |
| docs/handoff-continuation-20261110 | 1a0aa0da4ade6573a5a10080eca682a6edc45efd |
| docs/issue22-adapter-consumer-runtime-identity-20261105 | 3dfcaa4f5c4238dae9b328615b2b5d2ba09806c6 |
| docs/issue22-bounded-feed-operating-policy-20261024 | 281c80958b79ed849178f44d6c95a68047a2b82a |
| docs/issue22-grouped-post-capture-validation-20261022 | 92af7240cc62441e0736c9c3da59c19a9e6cac8b |
| docs/issue22-grouped-postmarket-validation-20261023 | 96af36d871747dd6fb800a032a05a79af1b4cc99 |
| docs/issue22-implementation-gap-review-20261024 | a49df8b2595eeab45b2fd8f2c95a706e6e182137 |
| docs/issue22-runtime-observation-approval-packet-20261024 | 4ea0d9a126784c4f10d795d527b4804dc726b229 |
| docs/issue22-stepwise-plan-20261026 | c778a2743f6f35f7b7e70d46c9ae6424c65f419e |
| docs/issue22-validation-handoff-20261020 | 1da5175a2c3f6ee84731f8ac31e47531ecce8269 |
| docs/issue23-continuation-contract-20261019 | 5c914c7efd7e91a9ae8da102ce9bbf8376b221f9 |
| docs/n2e5-writer-consumer-path-contract-20261111 | c90cd2cbf203e6519a73aee69cbd807747ca6c16 |
| docs/n2e-codex-local-proof-plan-20261125 | da09a192daf30a70fbef5f9a9669e78bd96dc985 |
| docs/n2e-final-codex-compact-plan-20261125 | de46c158bc14119148464014ec145f727c5350c5 |
| docs/n2e-final-design-decision-20261125 | d80faf6c34aafdec69d759450641efc4c9d30125 |
| docs/n2e-joint-connection-manifest-implementation-20261125 | a41fde647d9dbef743d9076540990457c3c63488 |
| docs/n2e-joint-implementation-blocked-20261125 | f8a84a1de8aae23d18189b230f16c1d1e46459ac |
| docs/n2e-offline-wheelhouse-procurement-20261125 | f0d7b4a1e176e1933a6dd4365e659f40da41c192 |
| docs/n2e-operating-key-security-design-20261126 | 5e4a6a96465e9a01b6452f03c049520d6be7a885 |
| docs/n2e-operational-readiness-20261126 | 71f88e8a71e6cfb308d245b10dab21d81eb42892 |
| docs/ops-normalization-handoff-20261119 | 7e8805aa79cfa904ec76594981461046d9b0b3ac |
| docs/postmerge-safeoffline-validation-20261018 | 575ee86cdf4b5f7d92b6a7ee0415b251b732ba2b |
| docs/private-project-review-policy-20261109 | adce5542db0cec30615c650af72649c2540ecf4e |
| docs/project-boundary-clarification-20261013 | 0c1ddc23df6ab9faf911797d1024c74468e5a4fe |
| docs/provider-source-time-investigation-20261119 | c72161523185ea5448a779bec1c83947bb779ed0 |
| docs/realtime-ingress-diagnosis-20261119 | efc4a7648426c98372a2a1297c6e9560de06d5b2 |
| docs/registry-diagnostic-validation-20261125 | 085a83d652cfb9fa109f7c3f9e05ba5f96ffa42d |
| docs/repository-normalization-20261125-current-main | 75d0e2dc64ac04e2c7363eb52e6c3001e341e2e0 |
| docs/repository-normalization-20261125-followup | 90569e62ce9bb8becdff45e0545912bc8efa042a |
| docs/repository-normalization-review-20261105-clean | c0e830d3df63a3d0fd482c4b6eb4442509aaf0b5 |
| docs/repository-normalization-review-20261105 | b778928278c9e66f8eceff18b9bcf590cc13a59e |
| docs/repository-state-registry-20261123 | acb3be79ed002931266cecfc32848c409eebd3ed |
| docs/runtime-provider-realtime-validation-20261123 | 1eeacc499455741a58fd86d1490d3145c3bf9f1b |
| docs/safeoffline-handoff-20261016 | 70cde2cff8a5df53b747d55d367441f48bfd6b71 |
| docs/safeoffline-merge-reference-fix-20261018 | 954251107156ccb047ed5b3a204cf864b5776d9b |
| docs-private-review-policy-20261109 | 9e36cde6fbaaea0d9f71722146a31c60a8c5e204 |
| draft/issue22-stock-optin-guard-20261023 | cb373f50caa052da637c66d461ad221c56874aa0 |
| feat/issue22-bounded-persistent-market-feed-20261022 | de6a2fde10f8ac52101d9db2a46e693c6fcecfcd |
| feat/issue22-bounded-run-policy-guard-20261024 | b5c198d9d0a5f108abf91eb6d9e8314caa3e9f87 |
| feat/issue22-consumer-api-only-diagnostics-20261025 | 4fedf5ae0f31824c2015cac4400dcec65c3c9df5 |
| feat/issue22-durable-feed-state-synthetic-20261024 | be356a3c885526e82c50d04d0002de339126bf99 |
| feat/issue22-realtime-orderbook-shadow-design-20261022 | 57c21e049ebf5b1229db7c1ff4f09704a36b6935 |
| feat/issue22-runtime-market-state-diagnostics-20261024 | 6f13694b61706d4b23973e2088183614921ab58a |
| feat/issue22-runtime-rejection-reasons-20261024 | 0bfae4f62baaf96134619878a8978697e0a86ab0 |
| feat/issue22-shared-market-capture-writer-20261022 | 476765169e22154c556685df8d3c915120267a1b |
| feat/n2e-identity-main-20261124 | ba22b8138a1fc92cb71f06069b5cc4726498955b |
| feat/n2e-joint-handle-manifest-20261126 | 68fa9da19fbc068b7187f405f563de61017c5c83 |
| feat/n2e-provider-trust-challenge-20261126 | b444f35e9a101cecd66ea4ba190e8b7518e5f856 |
| feat/n2e-provider-trust-challenge-clean-20261126 | 9271ddd46e5826b9b5532a0d0837db8187207979 |
| feat/n2e-provider-trust-challenge-final-20261126 | 528b935db81cb0b8c21a747a937ce7c43f8afa60 |
| feat/n2e-writer-cli-signer-20261126 | 7e552e4c7df0f146c4041621cd87f53c8cdac5c1 |
| feat/p0-source-time-ab-collector-20261125 | f262c64dcb93b2e4070c666f93448a81ef483469 |
| feat/readonly-bridge-diagnostic-20261125 | f5f379876d60eff5a154b9b901c730f345a3cc16 |
| feat/readonly-bridge-diagnostic-current-main | b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd |
| feat/runtime-secret-provider-wiring-20261122 | 1f60374731176c5f9d1d9865f2efffddd1f97baa |
| feature/n2e-capture-secret-provider-selection-20261116 | e8867d8247b80a2889f572bf1cc8269e2ddaf23e |
| feature/n2e-windows-credential-provider-20261116 | eb54661c6153b18ed3459312e12ca4ad0d609266 |
| feature/pr94-offline-provider-selection-20261122 | 861dc6fd6dc8be9436e26ad3ff62a0ed020ac0d5 |
| feature/rest-auth-composition-test-20261119 | 04c2d5bfaa6d798ce9aadb0844806a4fca3c0fff |
| feature/windows-credential-manager-provider-20261113 | 6581f8bee8410826db662c656d450d613a52af3c |
| fix/consumer-isolated-bridge-optout-20261105 | a24aa722221a76e418b171e6cd7a2899c560f497 |
| fix/consumer-reconnect-market-capture-parity-20261105 | a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7 |
| fix/consumer-reconnect-pythonpath-20261118 | e33524271986c7da86c78a4ee33bc266e0f65aa8 |
| fix/issue4-stale-bundle-notifications-20261018 | da4df416ce958158b1d819a358f0a86c41300d7e |
| fix/issue22-cadence-freshness-gate-20261024 | 81e3c73a6fedf6b094b3eadc593683b0355984ae |
| fix/issue22-capture-restart-args-20261030 | e0f5802682e25ce080706d45b3a021317b31cbb1 |
| fix/issue22-capture-session-finalization | 7f32b02e3a21159a7aeb5ee07d22ac6688874e2a |
| fix/issue22-conditional-cooldown-20261023 | 6f60a234ce40bdb4d0e5316a73f0142f575016c9 |
| fix/issue22-conditional-cooldown-narrow-20261023 | bb135020ab77afdd03756fde825ce2ab5733394b |
| fix/issue22-conditional-cooldown-pr32-20261023 | 9f8504016b680ff9d91ed67aaed75397e76e3b52 |
| fix/issue22-consumer-market-runtime-wiring-20261022 | 938e2421d6e37e0f5da214c117de9d5909af65e8 |
| fix/issue22-freshness-delivery-contract-20261030 | 8f28edbe50c90967b96509d30870c8da91bb0a00 |
| fix/issue22-gate-evidence-types-20261024 | d1b4881ac1b5dec647423051693561aa4893c0d8 |
| fix/issue22-ingestor-rejection-reasons-20261022 | b3429b19cd35396c4d44ac76efb7409c586a7562 |
| fix/issue22-manifest-numeric-return-code-20261030 | 83c9c7f97f02aebcf8805272fe3d0b09189aebe0 |
| fix/issue22-market-freshness-20261029 | 448a83c698b6a4da117aee67a7e5f867aaf7c2ee |
| fix/issue22-nonwaivable-cadence-freshness-20261024 | 27e7d2cac11ffaeb123c62f031fff922c2ac9f2a |
| fix/issue22-one-shot-failclosed-capture-20261023 | c37c519d94d01da354acf920aace8fcaed3196ea |
| fix/issue22-opt-in-market-capture-launcher-20261020 | 7f50be8e227a7748f181f5b78d5bcaf9249900d8 |
| fix/issue22-sanitize-runtime-component-status-20261024 | ed7ea78b59f5dcc1bf8aac8559140b5f275d2192 |
| fix/issue22-stock-guard-offline-testfix-20261023 | 63bc5d7e91dde3c9dcfb9291e439391a0e944b64 |
| fix/issue23-callback-invocation-20261105 | aee665e9f326b807c38ecaaf683f7af73cb2c471 |
| fix/issue23-history-selftest-diagnostics-20261105 | dbec15040756ef82236ff2db17641153321cc54a |
| fix/market-snapshot-schema-timestamps-20261109 | adce5542db0cec30615c650af72649c2540ecf4e |
| fix/n2e6-shared-writer-consumer-path-20261111 | 5bbd27e174c3fd0c902d3522d51415467fc04a03 |
| fix/n2e8-explicit-shared-db-path-20261111 | 80a3f34331ab0a64eef21578190a4b36b4e37b6a |
| fix/n2e-db-path-contract-main-20261115 | f55b69a2946a05692aa3ebe5c1c3db97bcb727af |
| fix/n2e-explicit-operational-db-root-20261113 | 11b7383e15a50c2cbeafc07b5ee6c87f410d1a2a |
| fix/n2e-provider-preflight-20261126 | 4f6a917272b250c2673faa6df2da39f420973978 |
| fix/n2e-source-time-fail-closed-20261116 | d7dcef3de6c8e41d2c6eee8c22107ceb61778f81 |
| fix/pr93-writer-manifest-test-store-fixture-20261116 | 31b6e7cc0a06cdd26b62ebf3115bea9d968916ad |
| fix/raw-capture-market-metadata-20261109 | 6d9207fb2f6bd44b61ae89375c2023aadb8bb6c4 |
| fix/rest-shadow-secret-provider-selector | 4bcac4922181c463c14a2e0defd63d5d89a5ccde |
| fix/safeoffline-clean-checkout-foundation-test-20261015 | 2a632400ec3594cf111b29fcd57a063e6157e113 |
| fix/safeoffline-pythonpath-restore-20261015 | e12f2135eb869dc9fdfc4b79fd1bdd5018c7deba |
| fix/stale-bundle-subscriber-notifications-2026-10-12 | a05e3c651cb37c7f9b85d37c76da7fa3066c3778 |
| governance/repository-preservation-standard-20261112 | 7ad15ca991e00f8309c7ca4d68fce455b31652b0 |
| governance/scope-lock-deploy-20261110 | 6db0e4cf3bdad7f886f95e1f87ca731bc3767722 |
| incident-recovery/issue22-post-violation-review-20261019 | 0824b3dd602a9f4425579e01213d031040122726 |
| integration/main-based-gateway-20261112 | 92d4efd4bb1a4b47d82055982b45b94c70248d13 |
| integration/n1-n2-minimal-20261112 | 252c2e78bb72588340964e2729bc9c59bb2a73eb |
| integration/n2e-capture-no-raw-readback-20261116 | 5a0e3c04f67e38495ad00e4fdaf962fd155fde98 |
| integration/n2e-consumer-dbpath-bridgeoptout-20261115 | 64743d9c56811ceb0145ea5509cce21e81bfa3f0 |
| integration/n2e-credential-provider-source-time-20261116 | b915e8748112e6322d5646a3a6bec58d53c75197 |
| integration/n2e-identity-sourcetime-20261116 | 71435ee16fb0aa445a528512cb547b0642017f00 |
| integration/n2e-operational-root-credential-20261116 | f907dd38b8e146aee01e1120883760048fc4189d |
| integration/n2e-operational-root-credential-handshake-20261116 | cdb6c1b1229d4c40d43c1e01c8993f9e6114fd2c |
| integration/n2e-runtime-identity-handshake-20261116 | d65ca11516bc1d98344545ebb27309879eecae24 |
| integration/n2e-writer-consumer-identity-test-20261116 | 913788b57e8cce28c7c9bf0487b7fa76f185cb67 |
| integration/n2e-writer-manifest-identity-20261116 | 52be4345a2bff3ef48bd891ede9dbd7bea802a6d |
| issue22-budgeted-capture-runner-20261020 | 9981df1097a05c9680f70f269c51aba9038c0305 |
| issue22-capture-hardening-20261020 | 44397c5b92c7c0867802d0061c93a95561d01027 |
| issue22-market-bridge-stage5 | b291be9c98ea2ee90120bacd6443200553003ca3 |
| issue22-request-budget-guard-20261020 | d61fc845b115bd6293714bdfe236d4dfb7b0a7dc |
| ops/intraday-runtime-checkpoint-2026-10-12 | f22755664392dba374a2782dc19fa158a1d2fcfe |
| promote/pr12-pythonpath-test-20261018 | 981235dd65ac2229547c3fc0b094bde037aa574b |
| promote/pr13-pythonpath-test-20261018 | 9c21c6821651328b134ac4308e6c117b2a47ea6e |
| promote/pr14-pythonpath-test-20261018 | 876b79342f9eaf7f7118344f688f97cd9b826a23 |
| promote/pr15-pythonpath-test-20261018 | 290f1dbe292c430eb816b8d618d327d53e51247a |
| restack/pr12-20261018 | a62a59f6b48d811f1dd1df092e2289b71f431b61 |
| restack/pr13-20261018 | 6c23d813d9403f17d1c21588d8c1e2e337b957e4 |
| restack/pr14-20261018 | 112d3d67f9fe92609a861e345cbe79f8b2b0edfb |
| restack/pr15-20261018 | 199cc22e3d3ae857bd5d6acc54db8d857b4797ed |
| review/issue22-feed-lifecycle-acceptance-20261023 | d88cd97212b72419bd50f6ec544465d8cd206cee |
| review/pr12-pythonpath-behavior-tests-20261018 | 132b6315bc5ca2ec73d898c0dc52b355fecda2d5 |
| review/pr12-pythonpath-behavior-tests-v2-20261018 | 44c07bdc9c40645822a1e4c72befb06747e1e9d7 |
| review/pr12-pythonpath-behavior-tests-v3-stack-20261018 | 2026d534b46aeaa7d59f3222c7ee750fab1a63bd |
| review/pr95-capture-provider-main-20261123 | 0db2e837eccb657f284da3d9b14fe1392b2ad6d4 |
| review/pr103-offline-selector-main-20261123 | c7d080af9be3cf9e9a82c664af8fa51a0f784566 |
| review/pr106-capture-provider-current-main-20261123 | 483acfe8d51a83c06b3e76a6d732f63b2fd2657b |
| test/consumer-bundle-interleaving-2026-10-12 | 95ea2dc645181b034e3f0d2ba23c17f09ac2a929 |
| test/consumer-fixed-clock-20261109 | ee1e9272d2e1a62b98bd215a50b44afe69f95fd8 |
| test/consumer-generation-asof-contract-2026-10-12 | 19c6530177f1e51c1b392134c5a250a8115d7d14 |
| test/issue22-diagnostics-contract-hardening-20261028 | 302939d355a518ddca5b00aeafe13bb03a3432cb |
| test/issue22-diagnostics-freshness-boundaries-20261028 | 0628475a6d5d0f378379279a5a8176d9a60e954d |
| test/issue22-explicit-cursor-contract-20261028 | 80902b9edd5a6440c5eedb9fe97fa7a4957fa36d |
| test/issue22-poller-restart-schema-20261024 | 955630cadae14e14bb3a7f02782ab36d116d9f5f |
| test/issue22-runtime-rejection-reason-coverage-20261024 | 2ddd5350c58adc72b7f4c9b637426890649746d6 |
| test/issue22-shared-writer-poller-synthetic-20261022 | 1519386d02942633573ab29db2cfe8f0f21b6240 |
| test/issue22-synthetic-feed-lifecycle-20261024 | 8f964c733f4a9ed53458006256ac8a58523c0113 |
| test/issue22-wal-lifecycle-acceptance-20261024 | 327dfec4f77c4871fa4050e97ae48d0b022fe836 |
| test/issue22-writer-lock-session-finalization-20261024 | 55957e3003fb1e764b4b313e47aaf344ebd4e669 |
| test/issue82-source-time-synthetic-contract-20261110 | ad41ecefddc7936ceaa8261a5650dfd54987ce81 |
| test/n2e-capture-ack-guard-20261116 | 06dc58c61f0d06d6dded62d621bc375e6a517cba |
| test/offline-provider-consumer-contract-20261122 | 00fb9b5418d4345cf1a90c55e4c711849a3e4b90 |
| test/stale-bundle-subscriber-contract-2026-10-12 | 5e33be9f20ce594868965306cf4e5348b4ef65ec |
| test/stale-market-accept-contract-2026-10-12 | 5450fd91fb96e6ad1c01899a8f6b65c78bc59066 |
| test/stale-subscriber-main-baseline-20261018 | b92c158b40d625c8b89813d7212cd0f67b90c295 |
| test/stock-ingestion-runtime-20261013 | e653d111a1499d41d03ad9e14a2b16b3a192b1cf |
| tooling/issue22-bwu17-window-0930-1100-20261102 | c3c8bbda4bfd13991f54e929c37b879540fa3388 |
| tooling/issue22-fresh-input-harness-20261029 | 12518117cc8cace8dd8a2676a504ffdc946c5a81 |
| tooling/safe-offline-local-validation-20261014 | 453490fe5c55e5acf16e6f3be1520d0a0ae0f304 |
| validation/issue22-bwu18-source-time-cursor-20261102 | 937e81ec6247b35cb6a1be7f7308c899e5ab43e3 |
| validation/safeoffline-latest-candidate-20261018 | 290f1dbe292c430eb816b8d618d327d53e51247a |
| verify/quality-report-extraction-20261124 | 7108ec3a710e6a50fd2b10bfdca526e001303956 |

### Verification limits and next required work
- Branch names: **222/222 paged census reconfirmed**.
- Actual ref SHA: materially expanded with direct ref lookups, but still **not certified 222/222**; the last attempted batch was interrupted by the connector call limit. The full 222-row automated completeness check remains OPEN.
- PR #119–#131: all individually re-read, OPEN/Draft/Unmerged. Other historical PR state mappings remain as recorded in section L.
- Main compare: rechecked key #125–#130 ancestry and #130/#129/#111/#124 versus Main.
- All-222 branch-to-PR resolution, all-222 Main reachability/unique commit accounting, exhaustive no-PR classification, tags/releases, branch-protection, and local worktree references remain pending.
- No deletion, rename, force push, merge, PR state change, Actions run, Main modification, or Gateway/runtime operation was performed.

## O. Canonical 222-branch SHA / PR / Issue / Tag reconciliation — 2026-11-26

### Method and integrity checks
- Actual branch refs captured in one authoritative Git Data response: `GET /git/matching-refs/`, filtered to `refs/heads/`.
- Cross-check: GitHub `/branches` pages 1–3 returned 100 + 100 + 22 branch records.
- Exact branch HEAD count: **222**. SHA comparison against `/branches[].commit.sha`: **222/222 exact; 0 mismatches**.
- Full Git refs: **422** = 222 branch refs + 121 PR head refs + 79 PR merge refs + 0 tag refs.
- Tag refs: **0**. Releases API result was an empty list (0 releases).
- Branch protection: `protected=false` for **222/222** branch API records. Rulesets endpoint returned HTTP 403; ruleset-level protection remains UNVERIFIED.
- Complete PR metadata: `/pulls?state=all` pages 1–2 returned 121 PRs. PR head branch names were matched to live branch refs.
- Direct Issue mapping: literal branch name or literal current branch HEAD SHA found in Issue bodies/comments for #22, #4, #9, #11, #23, #79, #82, #86, #87, #113. This is a bounded direct-reference check only.

### Reconciliation summary
- Branch refs: **222**; unique HEAD SHA values: **199**; duplicate HEAD alias groups: **23**.
- PRs: **121**; OPEN 79 (Draft 79, Ready 0); CLOSED 42 (Merged 22, Unmerged 20).
- Branches with PR head mapping: **120**; branches without PR head mapping: **102**.
- Branches with direct Issue reference in the checked Issues: **105**; branches without one in this bounded check: **117**.
- Branch/PR SHA mismatch: 0 when names matched; branch `/branches` SHA drift: 0.
- Multi-PR same-head branch: `feature/pr94-offline-provider-selection-20261122` is used by #102 and #103 with different base refs.

### Full 222-branch register

| Branch | Current HEAD SHA | PR link(s) | PR state / base | Direct Issue hit(s) | Same-HEAD alias | protected | Disposition |
|---|---|---|---|---|---|---|---|
| `backup/ci-start-failure-investigation-2026-10-12` | `ada9d08b479b72af9c300aea5307e55dd003ba8e` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/consumer-api-batch1-pass-20260924` | `948cbea4ebadee06f16fc669f467cda148ef36cf` | — | — | — | backup/pre-consumer-api-batch2-master-contract-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/consumer-api-batch2-master-contract-pass-20260924` | `3b82903cf73f13445e8600803e34e68bff00545c` | — | — | — | backup/pre-market-snapshot-batch1-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/ka10063-capture-replay-ready-20260924` | `246cafea311cfcb719347ffc72b51600f6ef73ae` | — | — | — | backup/pre-realtime-0b0d-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/ka10063-normalizer-dq-pass-20260924` | `98b207384f9992bfd27eb4d9ddd52c7b590c09b5` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/ka90005-series-runner-ready-20260924` | `d9746a6530f06cd26ab2d997301771f30098f141` | — | — | — | backup/pre-ka10063-normalizer-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/ka90005-v0.2.0-freshness-gate-20260924` | `78cda569589a3711b12fae0eac631f2aae72e602` | — | — | — | backup/pre-ka90005-series-runner-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/ka90005-v0.2.0-frozen-20260924` | `4bc47db55446c588c0e2fda6979f87718adfcb1d` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/manual-20260924-phase7-preflight-90f9d02` | `90f9d026282bf397b4802f9423b2b924c0426ebb` | — | — | — | backup/phase7-direct-runtime-preflight-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/market-snapshot-batch1-pass-20260924` | `4b2ffd44f6a9d409d1790f44e7ea52192eb0b783` | — | — | — | backup/pre-market-snapshot-batch2-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/market-snapshot-batch2-pass-20260924` | `dfb75aef6689c7a3f07b1e9a79254bffb86ef711` | — | — | — | backup/pre-sector-snapshot-batch1-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/openapi-core-bridge-batch3-pass-20260924` | `b811a39eb05382700143723eb6d6f25d3c21652a` | — | — | — | backup/pre-openapi-futures-normalizer-dq-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/openapi-futures-batch2-pass-20260924` | `59934b8546fc9676a4dac8958f98b47938341765` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/openapi-futures-normalizer-dq-pass-20260924` | `0ced662ef01d3fc159f4f3bffc3010128af278e9` | — | — | — | backup/pre-snapshot-feature-engine-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/openapi-windows-batch1-pass-20260924` | `386f3f70447af57812b914673a43667cfc0fc2ce` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/phase7-direct-runtime-preflight-pass-20260924` | `90f9d026282bf397b4802f9423b2b924c0426ebb` | — | — | — | backup/manual-20260924-phase7-preflight-90f9d02 | false | UNCLASSIFIED-BACKUP |
| `backup/phase7-direct-runtime-ready-20260924` | `460b96d475b5789f63dc01619602acf2987fdc46` | — | — | — | backup/phase7-preflight-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/phase7-preflight-pass-20260924` | `460b96d475b5789f63dc01619602acf2987fdc46` | — | — | — | backup/phase7-direct-runtime-ready-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-consumer-api-batch1-20260924` | `8ac3ddc23e1252d09be3cf4dd7445fa66702e4aa` | — | — | — | backup/snapshot-feature-batch1-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-consumer-api-batch2-master-contract-20260924` | `948cbea4ebadee06f16fc669f467cda148ef36cf` | — | — | — | backup/consumer-api-batch1-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-ka10063-normalizer-20260924` | `d9746a6530f06cd26ab2d997301771f30098f141` | — | — | — | backup/ka90005-series-runner-ready-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-ka90005-series-runner-20260924` | `78cda569589a3711b12fae0eac631f2aae72e602` | — | — | — | backup/ka90005-v0.2.0-freshness-gate-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-market-snapshot-batch1-20260924` | `3b82903cf73f13445e8600803e34e68bff00545c` | — | — | — | backup/consumer-api-batch2-master-contract-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-market-snapshot-batch2-20260924` | `4b2ffd44f6a9d409d1790f44e7ea52192eb0b783` | — | — | — | backup/market-snapshot-batch1-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-openapi-futures-adapter-20260924` | `4ae87a0042c4a28d8fbeae414a5b3dda78e832df` | — | — | — | backup/realtime-normalizer-dq-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-openapi-futures-normalizer-dq-20260924` | `b811a39eb05382700143723eb6d6f25d3c21652a` | — | — | — | backup/openapi-core-bridge-batch3-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-pythonpath-promotion-pr12-20261018` | `a62a59f6b48d811f1dd1df092e2289b71f431b61` | — | — | — | restack/pr12-20261018 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-pythonpath-promotion-pr13-20261018` | `6c23d813d9403f17d1c21588d8c1e2e337b957e4` | — | — | — | restack/pr13-20261018 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-pythonpath-promotion-pr14-20261018` | `112d3d67f9fe92609a861e345cbe79f8b2b0edfb` | — | — | — | restack/pr14-20261018 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-pythonpath-promotion-pr15-20261018` | `199cc22e3d3ae857bd5d6acc54db8d857b4797ed` | — | — | — | restack/pr15-20261018 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-realtime-0b0d-20260924` | `246cafea311cfcb719347ffc72b51600f6ef73ae` | — | — | — | backup/ka10063-capture-replay-ready-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-realtime-normalizer-dq-20260924` | `d5bf59bf8f21e9d09013ce5a2dd7193a10cd4449` | — | — | — | backup/realtime-runtime-validation-ready-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-realtime-runtime-validation-20260924` | `0d9b3376cf61fd8597d13e81ae37eddd378698f1` | — | — | — | backup/realtime-batch3-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-restack-pr12-20261018` | `ff6957dc3da2c366b7ffeb6cfe8f4c880cbe809a` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/pre-restack-pr13-20261018` | `db3fead209b6e55ede53a30611b8265661eac3ce` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/pre-restack-pr14-20261018` | `19c6744d73e466696d8cf3a79f3f2ba8e012add9` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/pre-restack-pr15-20261018` | `9deeb5f62a6d89ca5baa0c7821ddd96c3a18cab6` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/pre-sector-snapshot-batch1-20260924` | `dfb75aef6689c7a3f07b1e9a79254bffb86ef711` | — | — | — | backup/market-snapshot-batch2-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-shadow-runtime-batch1-20260924` | `aad3dcab20d9ff1c5f6a81413ec6aa437577c6fb` | — | — | — | backup/sector-snapshot-batch1-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-shadow-runtime-batch2-master-adapter-20260924` | `a2be4d4cd58d69491ff07c85d12233db322daf26` | — | — | — | backup/shadow-runtime-batch1-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/pre-snapshot-feature-engine-20260924` | `0ced662ef01d3fc159f4f3bffc3010128af278e9` | — | — | — | backup/openapi-futures-normalizer-dq-pass-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/realtime-batch1-pass-20260924` | `49432e0e709e44aad5e2ce4fe571ad0cda3b8c0a` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/realtime-batch2-pass-20260924` | `1aa9c95378a1aa327d0306ce8e2078cb18eb879e` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/realtime-batch3-pass-20260924` | `0d9b3376cf61fd8597d13e81ae37eddd378698f1` | — | — | — | backup/pre-realtime-runtime-validation-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/realtime-normalizer-dq-pass-20260924` | `4ae87a0042c4a28d8fbeae414a5b3dda78e832df` | — | — | — | backup/pre-openapi-futures-adapter-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/realtime-runtime-validation-ready-20260924` | `d5bf59bf8f21e9d09013ce5a2dd7193a10cd4449` | — | — | — | backup/pre-realtime-normalizer-dq-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/safeoffline-pythonpath-restore-20261015` | `5883c183878f36409a7aa1a304a916ea04b150e1` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/sector-snapshot-batch1-pass-20260924` | `aad3dcab20d9ff1c5f6a81413ec6aa437577c6fb` | — | — | — | backup/pre-shadow-runtime-batch1-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/shadow-runtime-batch1-pass-20260924` | `a2be4d4cd58d69491ff07c85d12233db322daf26` | — | — | — | backup/pre-shadow-runtime-batch2-master-adapter-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/shadow-runtime-batch2-master-integration-pass-20260924` | `213670dc1c222231ee478b19986bcbd2cbb95203` | — | — | — | — | false | UNCLASSIFIED-BACKUP |
| `backup/snapshot-feature-batch1-pass-20260924` | `8ac3ddc23e1252d09be3cf4dd7445fa66702e4aa` | — | — | — | backup/pre-consumer-api-batch1-20260924 | false | UNCLASSIFIED-BACKUP |
| `backup/stock-optin-build-failure-20261014` | `3ded1a7c9a172616ced34c7e74aade60f6305a1d` | — | — | #9(5) | — | false | PRESERVE-ISSUE-LINKED |
| `change/stock-realtime-opt-in-20261124` | `61ae795fafc1e5e9a0819edfafa70fdf28e51cd7` | #112 | #112:OPEN-DRAFT->main | #87(2), #113(2) | — | false | PRESERVE-OPEN-PR |
| `chore/n2e-pr129-mergeability-check-20261126` | `d585ca9aefbdb0278f8b1f5f0e9929d93801c16b` | — | — | — | — | false | UNCLASSIFIED |
| `ci/targeted-market-runtime-tests-2026-10-12` | `eb7b26d3b60f7be90c575a405b71b262ae419db4` | #3 | #3:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `delivery/safeoffline-main-scope-20261018` | `3b999f69afe88f50685c07087da5138f8b8daa08` | #16 | #16:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `design/runtime-secret-provider-integration-20261122` | `cf93816ca4ee2e61f2c124e0c792e947810456f1` | — | — | — | — | false | UNCLASSIFIED |
| `docs-private-review-policy-20261109` | `9e36cde6fbaaea0d9f71722146a31c60a8c5e204` | #81 | #81:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/current-gateway-state-20261123` | `5631054fef3d0b2ac5541375bfc08f0dbc6d3f2f` | #109 | #109:CLOSED-UNMERGED->main | #87(2) | — | false | PRESERVE-CLOSED-UNMERGED |
| `docs/gateway-normalization-3-stage-plan-20261105` | `389849a0dd922dee48f4b7d863d11fef83f74983` | #75 | #75:OPEN-DRAFT->main | #22(14), #23(1) | — | false | PRESERVE-OPEN-PR |
| `docs/github-codex-shared-work-record-20261126` | `cd34bdac7367b10d9952bde119615d7ae16a46d5` | #131 | #131:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/handoff-20261125-runtime-recovery` | `e6ca9fb122d19686b362af565d04146b0270dd9f` | — | — | #113(1) | — | false | PRESERVE-ISSUE-LINKED |
| `docs/handoff-continuation-20261018` | `430f7b30c64cbfb54edb74e4b0f9f3a6c1e2d8db` | #20 | #20:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/handoff-continuation-20261030` | `4a1d0733d3fb23862db27909e017691ea8041594` | #65 | #65:OPEN-DRAFT->main | #22(8) | — | false | PRESERVE-OPEN-PR |
| `docs/handoff-continuation-20261103-v9` | `6ea6243af0434809cfc92f8da7271ec819257d2a` | #69 | #69:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/handoff-continuation-20261104-bwu19-review` | `14d42ece0116d29bc07cd006409ddd281b04592e` | #71 | #71:OPEN-DRAFT->main | #22(4) | — | false | PRESERVE-OPEN-PR |
| `docs/handoff-continuation-20261104-v10` | `f6249ecafd7b407e2404534225c4c63298180ef9` | #70 | #70:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/handoff-continuation-20261110` | `1a0aa0da4ade6573a5a10080eca682a6edc45efd` | #83 | #83:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/issue22-adapter-consumer-runtime-identity-20261105` | `3dfcaa4f5c4238dae9b328615b2b5d2ba09806c6` | #74 | #74:OPEN-DRAFT->main | #22(1) | — | false | PRESERVE-OPEN-PR |
| `docs/issue22-bounded-feed-operating-policy-20261024` | `281c80958b79ed849178f44d6c95a68047a2b82a` | #44 | #44:OPEN-DRAFT->main | #22(1) | — | false | PRESERVE-OPEN-PR |
| `docs/issue22-grouped-post-capture-validation-20261022` | `92af7240cc62441e0736c9c3da59c19a9e6cac8b` | #33 | #33:OPEN-DRAFT->feat/issue22-bounded-persistent-market-feed-20261022 | #22(2) | — | false | PRESERVE-OPEN-PR |
| `docs/issue22-grouped-postmarket-validation-20261023` | `96af36d871747dd6fb800a032a05a79af1b4cc99` | — | — | #22(3) | — | false | PRESERVE-ISSUE-LINKED |
| `docs/issue22-implementation-gap-review-20261024` | `a49df8b2595eeab45b2fd8f2c95a706e6e182137` | #45 | #45:OPEN-DRAFT->main | #22(1) | — | false | PRESERVE-OPEN-PR |
| `docs/issue22-runtime-observation-approval-packet-20261024` | `4ea0d9a126784c4f10d795d527b4804dc726b229` | #55 | #55:OPEN-DRAFT->test/issue22-runtime-rejection-reason-coverage-20261024 | #22(14) | — | false | PRESERVE-OPEN-PR |
| `docs/issue22-stepwise-plan-20261026` | `c778a2743f6f35f7b7e70d46c9ae6424c65f419e` | — | — | #22(132) | — | false | PRESERVE-ISSUE-LINKED |
| `docs/issue22-validation-handoff-20261020` | `1da5175a2c3f6ee84731f8ac31e47531ecce8269` | #26 | #26:CLOSED-UNMERGED->main | — | — | false | PRESERVE-CLOSED-UNMERGED |
| `docs/issue23-continuation-contract-20261019` | `5c914c7efd7e91a9ae8da102ce9bbf8376b221f9` | #24 | #24:OPEN-DRAFT->main | #22(4), #23(12) | — | false | PRESERVE-OPEN-PR |
| `docs/n2e-codex-local-proof-plan-20261125` | `da09a192daf30a70fbef5f9a9669e78bd96dc985` | #119 | #119:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/n2e-final-codex-compact-plan-20261125` | `de46c158bc14119148464014ec145f727c5350c5` | #120 | #120:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/n2e-final-design-decision-20261125` | `d80faf6c34aafdec69d759450641efc4c9d30125` | #121 | #121:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/n2e-joint-connection-manifest-implementation-20261125` | `a41fde647d9dbef743d9076540990457c3c63488` | #122 | #122:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/n2e-joint-implementation-blocked-20261125` | `f8a84a1de8aae23d18189b230f16c1d1e46459ac` | #123 | #123:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/n2e-offline-wheelhouse-procurement-20261125` | `f0d7b4a1e176e1933a6dd4365e659f40da41c192` | #124 | #124:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/n2e-operating-key-security-design-20261126` | `5e4a6a96465e9a01b6452f03c049520d6be7a885` | #128 | #128:OPEN-DRAFT->docs/n2e-operational-readiness-20261126 | — | — | false | PRESERVE-OPEN-PR |
| `docs/n2e-operational-readiness-20261126` | `71f88e8a71e6cfb308d245b10dab21d81eb42892` | #127 | #127:OPEN-DRAFT->feat/n2e-writer-cli-signer-20261126 | — | — | false | PRESERVE-OPEN-PR |
| `docs/n2e5-writer-consumer-path-contract-20261111` | `c90cd2cbf203e6519a73aee69cbd807747ca6c16` | — | — | #22(1) | — | false | PRESERVE-ISSUE-LINKED |
| `docs/ops-normalization-handoff-20261119` | `7e8805aa79cfa904ec76594981461046d9b0b3ac` | #101 | #101:OPEN-DRAFT->main | #87(1) | — | false | PRESERVE-OPEN-PR |
| `docs/postmerge-safeoffline-validation-20261018` | `575ee86cdf4b5f7d92b6a7ee0415b251b732ba2b` | #17 | #17:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `docs/private-project-review-policy-20261109` | `adce5542db0cec30615c650af72649c2540ecf4e` | — | — | #22(4), #79(3) | fix/market-snapshot-schema-timestamps-20261109 | false | PRESERVE-ISSUE-LINKED |
| `docs/project-boundary-clarification-20261013` | `0c1ddc23df6ab9faf911797d1024c74468e5a4fe` | #8 | #8:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `docs/provider-source-time-investigation-20261119` | `c72161523185ea5448a779bec1c83947bb779ed0` | — | — | — | — | false | UNCLASSIFIED |
| `docs/realtime-ingress-diagnosis-20261119` | `efc4a7648426c98372a2a1297c6e9560de06d5b2` | — | — | — | — | false | UNCLASSIFIED |
| `docs/registry-diagnostic-validation-20261125` | `085a83d652cfb9fa109f7c3f9e05ba5f96ffa42d` | #118 | #118:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/repository-normalization-20261125-current-main` | `75d0e2dc64ac04e2c7363eb52e6c3001e341e2e0` | #114 | #114:MERGED->main | #87(3) | — | false | PRESERVE-MERGED-HISTORY |
| `docs/repository-normalization-20261125-followup` | `90569e62ce9bb8becdff45e0545912bc8efa042a` | #117 | #117:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `docs/repository-normalization-review-20261105` | `b778928278c9e66f8eceff18b9bcf590cc13a59e` | #72 | #72:OPEN-DRAFT->main | #22(1) | — | false | PRESERVE-OPEN-PR |
| `docs/repository-normalization-review-20261105-clean` | `c0e830d3df63a3d0fd482c4b6eb4442509aaf0b5` | #73 | #73:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `docs/repository-state-registry-20261123` | `acb3be79ed002931266cecfc32848c409eebd3ed` | #104 | #104:CLOSED-UNMERGED->main | #87(5) | — | false | PRESERVE-CLOSED-UNMERGED |
| `docs/runtime-provider-realtime-validation-20261123` | `1eeacc499455741a58fd86d1490d3145c3bf9f1b` | — | — | — | — | false | UNCLASSIFIED |
| `docs/safeoffline-handoff-20261016` | `70cde2cff8a5df53b747d55d367441f48bfd6b71` | #14 | #14:MERGED->fix/safeoffline-clean-checkout-foundation-test-20261015 | — | — | false | PRESERVE-MERGED-HISTORY |
| `docs/safeoffline-merge-reference-fix-20261018` | `954251107156ccb047ed5b3a204cf864b5776d9b` | #18 | #18:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `draft/issue22-stock-optin-guard-20261023` | `cb373f50caa052da637c66d461ad221c56874aa0` | — | — | #22(5) | — | false | PRESERVE-ISSUE-LINKED |
| `feat/issue22-bounded-persistent-market-feed-20261022` | `de6a2fde10f8ac52101d9db2a46e693c6fcecfcd` | #32 | #32:OPEN-DRAFT->fix/issue22-ingestor-rejection-reasons-20261022 | #22(20) | — | false | PRESERVE-OPEN-PR |
| `feat/issue22-bounded-run-policy-guard-20261024` | `b5c198d9d0a5f108abf91eb6d9e8314caa3e9f87` | #48 | #48:OPEN-DRAFT->test/issue22-synthetic-feed-lifecycle-20261024 | #22(5) | — | false | PRESERVE-OPEN-PR |
| `feat/issue22-consumer-api-only-diagnostics-20261025` | `4fedf5ae0f31824c2015cac4400dcec65c3c9df5` | #57 | #57:OPEN-DRAFT->fix/issue22-sanitize-runtime-component-status-20261024 | #22(13) | — | false | PRESERVE-OPEN-PR |
| `feat/issue22-durable-feed-state-synthetic-20261024` | `be356a3c885526e82c50d04d0002de339126bf99` | #46 | #46:OPEN-DRAFT->test/issue22-writer-lock-session-finalization-20261024 | #22(9) | — | false | PRESERVE-OPEN-PR |
| `feat/issue22-realtime-orderbook-shadow-design-20261022` | `57c21e049ebf5b1229db7c1ff4f09704a36b6935` | #34 | #34:OPEN-DRAFT->docs/issue22-grouped-post-capture-validation-20261022 | #22(2) | — | false | PRESERVE-OPEN-PR |
| `feat/issue22-runtime-market-state-diagnostics-20261024` | `6f13694b61706d4b23973e2088183614921ab58a` | #52 | #52:OPEN-DRAFT->fix/issue22-nonwaivable-cadence-freshness-20261024 | #22(10) | — | false | PRESERVE-OPEN-PR |
| `feat/issue22-runtime-rejection-reasons-20261024` | `0bfae4f62baaf96134619878a8978697e0a86ab0` | #53 | #53:OPEN-DRAFT->feat/issue22-runtime-market-state-diagnostics-20261024 | #22(11) | — | false | PRESERVE-OPEN-PR |
| `feat/issue22-shared-market-capture-writer-20261022` | `476765169e22154c556685df8d3c915120267a1b` | #29 | #29:OPEN-DRAFT->main | #22(17) | — | false | PRESERVE-OPEN-PR |
| `feat/n2e-identity-main-20261124` | `ba22b8138a1fc92cb71f06069b5cc4726498955b` | #111 | #111:OPEN-DRAFT->main | #87(19), #113(2) | — | false | PRESERVE-OPEN-PR |
| `feat/n2e-joint-handle-manifest-20261126` | `68fa9da19fbc068b7187f405f563de61017c5c83` | #125 | #125:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `feat/n2e-provider-trust-challenge-20261126` | `b444f35e9a101cecd66ea4ba190e8b7518e5f856` | — | — | — | — | false | UNCLASSIFIED |
| `feat/n2e-provider-trust-challenge-clean-20261126` | `9271ddd46e5826b9b5532a0d0837db8187207979` | #129 | #129:OPEN-DRAFT->docs/n2e-operating-key-security-design-20261126 | — | — | false | PRESERVE-OPEN-PR |
| `feat/n2e-provider-trust-challenge-final-20261126` | `528b935db81cb0b8c21a747a937ce7c43f8afa60` | — | — | — | — | false | UNCLASSIFIED |
| `feat/n2e-writer-cli-signer-20261126` | `7e552e4c7df0f146c4041621cd87f53c8cdac5c1` | #126 | #126:OPEN-DRAFT->feat/n2e-joint-handle-manifest-20261126 | — | — | false | PRESERVE-OPEN-PR |
| `feat/p0-source-time-ab-collector-20261125` | `f262c64dcb93b2e4070c666f93448a81ef483469` | — | — | #113(1) | — | false | PRESERVE-ISSUE-LINKED |
| `feat/readonly-bridge-diagnostic-20261125` | `f5f379876d60eff5a154b9b901c730f345a3cc16` | #115 | #115:CLOSED-UNMERGED->main | #87(4), #113(2) | — | false | PRESERVE-CLOSED-UNMERGED |
| `feat/readonly-bridge-diagnostic-current-main` | `b38a7a674718d1cc2e8ff6c4f5a23ebb863132cd` | #116 | #116:OPEN-DRAFT->main | #87(5), #113(3) | — | false | PRESERVE-OPEN-PR |
| `feat/runtime-secret-provider-wiring-20261122` | `1f60374731176c5f9d1d9865f2efffddd1f97baa` | — | — | — | — | false | UNCLASSIFIED |
| `feature/n2e-capture-secret-provider-selection-20261116` | `e8867d8247b80a2889f572bf1cc8269e2ddaf23e` | #95 | #95:CLOSED-UNMERGED->feature/n2e-windows-credential-provider-20261116 | — | — | false | PRESERVE-CLOSED-UNMERGED |
| `feature/n2e-windows-credential-provider-20261116` | `eb54661c6153b18ed3459312e12ca4ad0d609266` | #94 | #94:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `feature/pr94-offline-provider-selection-20261122` | `861dc6fd6dc8be9436e26ad3ff62a0ed020ac0d5` | #103, #102 | #103:CLOSED-UNMERGED->feature/n2e-windows-credential-provider-20261116; #102:CLOSED-UNMERGED->main | — | — | false | PRESERVE-CLOSED-UNMERGED |
| `feature/rest-auth-composition-test-20261119` | `04c2d5bfaa6d798ce9aadb0844806a4fca3c0fff` | — | — | #87(2) | — | false | PRESERVE-ISSUE-LINKED |
| `feature/windows-credential-manager-provider-20261113` | `6581f8bee8410826db662c656d450d613a52af3c` | — | — | #86(3) | — | false | PRESERVE-ISSUE-LINKED |
| `fix/consumer-isolated-bridge-optout-20261105` | `a24aa722221a76e418b171e6cd7a2899c560f497` | #77 | #77:CLOSED-UNMERGED->main | #22(18), #87(2) | — | false | PRESERVE-CLOSED-UNMERGED |
| `fix/consumer-reconnect-market-capture-parity-20261105` | `a77ca97c2cbd8a9cd571c02147ac29508d5cf7f7` | #76 | #76:OPEN-DRAFT->main | #22(11), #87(1) | — | false | PRESERVE-OPEN-PR |
| `fix/consumer-reconnect-pythonpath-20261118` | `e33524271986c7da86c78a4ee33bc266e0f65aa8` | #100 | #100:MERGED->main | #87(1) | — | false | PRESERVE-MERGED-HISTORY |
| `fix/issue22-cadence-freshness-gate-20261024` | `81e3c73a6fedf6b094b3eadc593683b0355984ae` | #50 | #50:OPEN-DRAFT->fix/issue22-gate-evidence-types-20261024 | #22(5) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-capture-restart-args-20261030` | `e0f5802682e25ce080706d45b3a021317b31cbb1` | #66 | #66:OPEN-DRAFT->fix/issue22-freshness-delivery-contract-20261030 | #22(8) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-capture-session-finalization` | `7f32b02e3a21159a7aeb5ee07d22ac6688874e2a` | #25 | #25:MERGED->main | #22(5) | — | false | PRESERVE-MERGED-HISTORY |
| `fix/issue22-conditional-cooldown-20261023` | `6f60a234ce40bdb4d0e5316a73f0142f575016c9` | #37 | #37:CLOSED-UNMERGED->main | #22(2) | — | false | PRESERVE-CLOSED-UNMERGED |
| `fix/issue22-conditional-cooldown-narrow-20261023` | `bb135020ab77afdd03756fde825ce2ab5733394b` | #38 | #38:CLOSED-UNMERGED->main | #22(3) | — | false | PRESERVE-CLOSED-UNMERGED |
| `fix/issue22-conditional-cooldown-pr32-20261023` | `9f8504016b680ff9d91ed67aaed75397e76e3b52` | #39 | #39:OPEN-DRAFT->feat/issue22-bounded-persistent-market-feed-20261022 | #22(3) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-consumer-market-runtime-wiring-20261022` | `938e2421d6e37e0f5da214c117de9d5909af65e8` | #28 | #28:OPEN-DRAFT->main | #22(1) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-freshness-delivery-contract-20261030` | `8f28edbe50c90967b96509d30870c8da91bb0a00` | #64 | #64:OPEN-DRAFT->fix/issue22-market-freshness-20261029 | #22(7), #87(1) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-gate-evidence-types-20261024` | `d1b4881ac1b5dec647423051693561aa4893c0d8` | #49 | #49:OPEN-DRAFT->feat/issue22-bounded-run-policy-guard-20261024 | #22(4) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-ingestor-rejection-reasons-20261022` | `b3429b19cd35396c4d44ac76efb7409c586a7562` | #31 | #31:OPEN-DRAFT->test/issue22-shared-writer-poller-synthetic-20261022 | #22(10) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-manifest-numeric-return-code-20261030` | `83c9c7f97f02aebcf8805272fe3d0b09189aebe0` | #63 | #63:OPEN-DRAFT->tooling/issue22-fresh-input-harness-20261029 | #22(11), #82(1) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-market-freshness-20261029` | `448a83c698b6a4da117aee67a7e5f867aaf7c2ee` | #61 | #61:OPEN-DRAFT->feat/issue22-consumer-api-only-diagnostics-20261025 | #22(21), #87(1) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-nonwaivable-cadence-freshness-20261024` | `27e7d2cac11ffaeb123c62f031fff922c2ac9f2a` | #51 | #51:OPEN-DRAFT->fix/issue22-cadence-freshness-gate-20261024 | #22(7) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-one-shot-failclosed-capture-20261023` | `c37c519d94d01da354acf920aace8fcaed3196ea` | #40 | #40:OPEN-DRAFT->main | #22(1) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-opt-in-market-capture-launcher-20261020` | `7f50be8e227a7748f181f5b78d5bcaf9249900d8` | #27 | #27:MERGED->main | #22(5) | — | false | PRESERVE-MERGED-HISTORY |
| `fix/issue22-sanitize-runtime-component-status-20261024` | `ed7ea78b59f5dcc1bf8aac8559140b5f275d2192` | #56 | #56:OPEN-DRAFT->test/issue22-runtime-rejection-reason-coverage-20261024 | #22(20) | — | false | PRESERVE-OPEN-PR |
| `fix/issue22-stock-guard-offline-testfix-20261023` | `63bc5d7e91dde3c9dcfb9291e439391a0e944b64` | #35 | #35:OPEN-DRAFT->draft/issue22-stock-optin-guard-20261023 | #22(2) | — | false | PRESERVE-OPEN-PR |
| `fix/issue23-callback-invocation-20261105` | `aee665e9f326b807c38ecaaf683f7af73cb2c471` | — | — | #23(1) | — | false | PRESERVE-ISSUE-LINKED |
| `fix/issue23-history-selftest-diagnostics-20261105` | `dbec15040756ef82236ff2db17641153321cc54a` | — | — | — | — | false | UNCLASSIFIED |
| `fix/issue4-stale-bundle-notifications-20261018` | `da4df416ce958158b1d819a358f0a86c41300d7e` | #21 | #21:MERGED->main | #4(3), #9(5) | — | false | PRESERVE-MERGED-HISTORY |
| `fix/market-snapshot-schema-timestamps-20261109` | `adce5542db0cec30615c650af72649c2540ecf4e` | #80 | #80:OPEN-DRAFT->tooling/issue22-bwu17-window-0930-1100-20261102 | #22(4), #79(3) | docs/private-project-review-policy-20261109 | false | PRESERVE-OPEN-PR |
| `fix/n2e-db-path-contract-main-20261115` | `f55b69a2946a05692aa3ebe5c1c3db97bcb727af` | #88 | #88:CLOSED-UNMERGED->main | #87(4) | — | false | PRESERVE-CLOSED-UNMERGED |
| `fix/n2e-explicit-operational-db-root-20261113` | `11b7383e15a50c2cbeafc07b5ee6c87f410d1a2a` | — | — | #22(1), #86(11) | — | false | PRESERVE-ISSUE-LINKED |
| `fix/n2e-provider-preflight-20261126` | `dcdf7587168e8bb423f131f49842b86bc84c8485` | #130 | #130:OPEN-DRAFT->feat/n2e-provider-trust-challenge-clean-20261126 | — | — | false | PRESERVE-OPEN-PR |
| `fix/n2e-source-time-fail-closed-20261116` | `d7dcef3de6c8e41d2c6eee8c22107ceb61778f81` | #98 | #98:CLOSED-UNMERGED->fix/pr93-writer-manifest-test-store-fixture-20261116 | #22(2), #87(12) | — | false | PRESERVE-CLOSED-UNMERGED |
| `fix/n2e6-shared-writer-consumer-path-20261111` | `5bbd27e174c3fd0c902d3522d51415467fc04a03` | — | — | — | — | false | UNCLASSIFIED |
| `fix/n2e8-explicit-shared-db-path-20261111` | `80a3f34331ab0a64eef21578190a4b36b4e37b6a` | — | — | #22(13), #86(2), #87(1) | — | false | PRESERVE-ISSUE-LINKED |
| `fix/pr93-writer-manifest-test-store-fixture-20261116` | `31b6e7cc0a06cdd26b62ebf3115bea9d968916ad` | #97 | #97:CLOSED-UNMERGED->integration/n2e-runtime-identity-handshake-20261116 | #87(3) | — | false | PRESERVE-CLOSED-UNMERGED |
| `fix/raw-capture-market-metadata-20261109` | `6d9207fb2f6bd44b61ae89375c2023aadb8bb6c4` | #78 | #78:OPEN-DRAFT->tooling/issue22-bwu17-window-0930-1100-20261102 | #22(2) | — | false | PRESERVE-OPEN-PR |
| `fix/rest-shadow-secret-provider-selector` | `4bcac4922181c463c14a2e0defd63d5d89a5ccde` | #108 | #108:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `fix/safeoffline-clean-checkout-foundation-test-20261015` | `2a632400ec3594cf111b29fcd57a063e6157e113` | #13 | #13:MERGED->fix/safeoffline-pythonpath-restore-20261015 | — | — | false | PRESERVE-MERGED-HISTORY |
| `fix/safeoffline-pythonpath-restore-20261015` | `e12f2135eb869dc9fdfc4b79fd1bdd5018c7deba` | #12 | #12:MERGED->tooling/safe-offline-local-validation-20261014 | — | — | false | PRESERVE-MERGED-HISTORY |
| `fix/source-time-exact-gate-main-20261124` | `1c4e4c7f623b482da083e3ff4f8d1b818098c37f` | #110 | #110:MERGED->main | #87(3) | — | false | PRESERVE-MERGED-HISTORY |
| `fix/stale-bundle-subscriber-notifications-2026-10-12` | `a05e3c651cb37c7f9b85d37c76da7fa3066c3778` | #6 | #6:OPEN-DRAFT->test/stale-bundle-subscriber-contract-2026-10-12 | #4(1) | — | false | PRESERVE-OPEN-PR |
| `governance/repository-preservation-standard-20261112` | `7ad15ca991e00f8309c7ca4d68fce455b31652b0` | #85 | #85:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `governance/scope-lock-deploy-20261110` | `6db0e4cf3bdad7f886f95e1f87ca731bc3767722` | #84 | #84:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `incident-recovery/issue22-post-violation-review-20261019` | `0824b3dd602a9f4425579e01213d031040122726` | — | — | #22(2) | — | false | PRESERVE-ISSUE-LINKED |
| `integration/main-based-gateway-20261112` | `92d4efd4bb1a4b47d82055982b45b94c70248d13` | — | — | #22(6) | — | false | PRESERVE-ISSUE-LINKED |
| `integration/n1-n2-minimal-20261112` | `252c2e78bb72588340964e2729bc9c59bb2a73eb` | — | — | #22(11), #86(10), #87(4) | — | false | PRESERVE-ISSUE-LINKED |
| `integration/n2e-capture-no-raw-readback-20261116` | `5a0e3c04f67e38495ad00e4fdaf962fd155fde98` | #91 | #91:OPEN-DRAFT->integration/n2e-identity-sourcetime-20261116 | #87(5) | — | false | PRESERVE-OPEN-PR |
| `integration/n2e-consumer-dbpath-bridgeoptout-20261115` | `64743d9c56811ceb0145ea5509cce21e81bfa3f0` | #89 | #89:OPEN-DRAFT->main | #87(4) | — | false | PRESERVE-OPEN-PR |
| `integration/n2e-credential-provider-source-time-20261116` | `b915e8748112e6322d5646a3a6bec58d53c75197` | #99 | #99:CLOSED-UNMERGED->fix/n2e-source-time-fail-closed-20261116 | #87(5) | — | false | PRESERVE-CLOSED-UNMERGED |
| `integration/n2e-identity-sourcetime-20261116` | `71435ee16fb0aa445a528512cb547b0642017f00` | #90 | #90:CLOSED-UNMERGED->integration/n2e-consumer-dbpath-bridgeoptout-20261115 | #22(1), #86(1), #87(9) | — | false | PRESERVE-CLOSED-UNMERGED |
| `integration/n2e-operational-root-credential-20261116` | `f907dd38b8e146aee01e1120883760048fc4189d` | — | — | #86(1) | — | false | PRESERVE-ISSUE-LINKED |
| `integration/n2e-operational-root-credential-handshake-20261116` | `cdb6c1b1229d4c40d43c1e01c8993f9e6114fd2c` | — | — | #86(2), #87(1) | — | false | PRESERVE-ISSUE-LINKED |
| `integration/n2e-runtime-identity-handshake-20261116` | `d65ca11516bc1d98344545ebb27309879eecae24` | #93 | #93:CLOSED-UNMERGED->integration/n2e-writer-consumer-identity-test-20261116 | #86(2), #87(13) | — | false | PRESERVE-CLOSED-UNMERGED |
| `integration/n2e-writer-consumer-identity-test-20261116` | `913788b57e8cce28c7c9bf0487b7fa76f185cb67` | #92 | #92:CLOSED-UNMERGED->integration/n2e-capture-no-raw-readback-20261116 | #87(13) | — | false | PRESERVE-CLOSED-UNMERGED |
| `integration/n2e-writer-manifest-identity-20261116` | `52be4345a2bff3ef48bd891ede9dbd7bea802a6d` | — | — | #87(6) | — | false | PRESERVE-ISSUE-LINKED |
| `issue22-budgeted-capture-runner-20261020` | `9981df1097a05c9680f70f269c51aba9038c0305` | — | — | #22(5) | — | false | PRESERVE-ISSUE-LINKED |
| `issue22-capture-hardening-20261020` | `44397c5b92c7c0867802d0061c93a95561d01027` | — | — | #22(10) | — | false | PRESERVE-ISSUE-LINKED |
| `issue22-market-bridge-stage5` | `b291be9c98ea2ee90120bacd6443200553003ca3` | — | — | #22(13) | — | false | PRESERVE-ISSUE-LINKED |
| `issue22-request-budget-guard-20261020` | `d61fc845b115bd6293714bdfe236d4dfb7b0a7dc` | — | — | #22(6) | — | false | PRESERVE-ISSUE-LINKED |
| `main` | `69d64c5fbb0e1043c42a9cee2b4d873b720350a3` | — | — | #4(22), #9(42), #11(1), #22(1122), #23(27), #79(3), #82(24), #86(41), #87(155), #113(43) | — | false | MAIN-BASELINE |
| `ops/intraday-runtime-checkpoint-2026-10-12` | `f22755664392dba374a2782dc19fa158a1d2fcfe` | — | — | — | — | false | UNCLASSIFIED |
| `promote/pr12-pythonpath-test-20261018` | `981235dd65ac2229547c3fc0b094bde037aa574b` | — | — | — | — | false | UNCLASSIFIED |
| `promote/pr13-pythonpath-test-20261018` | `9c21c6821651328b134ac4308e6c117b2a47ea6e` | — | — | — | — | false | UNCLASSIFIED |
| `promote/pr14-pythonpath-test-20261018` | `876b79342f9eaf7f7118344f688f97cd9b826a23` | — | — | — | — | false | UNCLASSIFIED |
| `promote/pr15-pythonpath-test-20261018` | `290f1dbe292c430eb816b8d618d327d53e51247a` | — | — | — | validation/safeoffline-latest-candidate-20261018 | false | UNCLASSIFIED-HEAD-ALIAS |
| `restack/pr12-20261018` | `a62a59f6b48d811f1dd1df092e2289b71f431b61` | — | — | — | backup/pre-pythonpath-promotion-pr12-20261018 | false | UNCLASSIFIED-HEAD-ALIAS |
| `restack/pr13-20261018` | `6c23d813d9403f17d1c21588d8c1e2e337b957e4` | — | — | — | backup/pre-pythonpath-promotion-pr13-20261018 | false | UNCLASSIFIED-HEAD-ALIAS |
| `restack/pr14-20261018` | `112d3d67f9fe92609a861e345cbe79f8b2b0edfb` | — | — | — | backup/pre-pythonpath-promotion-pr14-20261018 | false | UNCLASSIFIED-HEAD-ALIAS |
| `restack/pr15-20261018` | `199cc22e3d3ae857bd5d6acc54db8d857b4797ed` | — | — | — | backup/pre-pythonpath-promotion-pr15-20261018 | false | UNCLASSIFIED-HEAD-ALIAS |
| `review/issue22-feed-lifecycle-acceptance-20261023` | `d88cd97212b72419bd50f6ec544465d8cd206cee` | #36 | #36:OPEN-DRAFT->feat/issue22-bounded-persistent-market-feed-20261022 | #22(2) | — | false | PRESERVE-OPEN-PR |
| `review/pr103-offline-selector-main-20261123` | `c7d080af9be3cf9e9a82c664af8fa51a0f784566` | #105 | #105:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `review/pr106-capture-provider-current-main-20261123` | `483acfe8d51a83c06b3e76a6d732f63b2fd2657b` | #107 | #107:MERGED->main | — | — | false | PRESERVE-MERGED-HISTORY |
| `review/pr12-pythonpath-behavior-tests-20261018` | `132b6315bc5ca2ec73d898c0dc52b355fecda2d5` | — | — | — | — | false | UNCLASSIFIED |
| `review/pr12-pythonpath-behavior-tests-v2-20261018` | `44c07bdc9c40645822a1e4c72befb06747e1e9d7` | — | — | — | — | false | UNCLASSIFIED |
| `review/pr12-pythonpath-behavior-tests-v3-stack-20261018` | `2026d534b46aeaa7d59f3222c7ee750fab1a63bd` | — | — | — | — | false | UNCLASSIFIED |
| `review/pr95-capture-provider-main-20261123` | `0db2e837eccb657f284da3d9b14fe1392b2ad6d4` | #106 | #106:CLOSED-UNMERGED->main | — | — | false | PRESERVE-CLOSED-UNMERGED |
| `test/consumer-bundle-interleaving-2026-10-12` | `95ea2dc645181b034e3f0d2ba23c17f09ac2a929` | #1 | #1:OPEN-DRAFT->main | #4(1) | — | false | PRESERVE-OPEN-PR |
| `test/consumer-fixed-clock-20261109` | `ee1e9272d2e1a62b98bd215a50b44afe69f95fd8` | — | — | #79(1) | — | false | PRESERVE-ISSUE-LINKED |
| `test/consumer-generation-asof-contract-2026-10-12` | `19c6530177f1e51c1b392134c5a250a8115d7d14` | #7 | #7:OPEN-DRAFT->fix/stale-bundle-subscriber-notifications-2026-10-12 | #4(2) | — | false | PRESERVE-OPEN-PR |
| `test/issue22-diagnostics-contract-hardening-20261028` | `302939d355a518ddca5b00aeafe13bb03a3432cb` | #58 | #58:OPEN-DRAFT->fix/issue22-sanitize-runtime-component-status-20261024 | #22(7) | — | false | PRESERVE-OPEN-PR |
| `test/issue22-diagnostics-freshness-boundaries-20261028` | `0628475a6d5d0f378379279a5a8176d9a60e954d` | #59 | #59:OPEN-DRAFT->test/issue22-diagnostics-contract-hardening-20261028 | #22(7) | — | false | PRESERVE-OPEN-PR |
| `test/issue22-explicit-cursor-contract-20261028` | `80902b9edd5a6440c5eedb9fe97fa7a4957fa36d` | #60 | #60:OPEN-DRAFT->test/issue22-diagnostics-freshness-boundaries-20261028 | #22(2) | — | false | PRESERVE-OPEN-PR |
| `test/issue22-poller-restart-schema-20261024` | `955630cadae14e14bb3a7f02782ab36d116d9f5f` | #42 | #42:OPEN-DRAFT->test/issue22-wal-lifecycle-acceptance-20261024 | #22(6) | — | false | PRESERVE-OPEN-PR |
| `test/issue22-runtime-rejection-reason-coverage-20261024` | `2ddd5350c58adc72b7f4c9b637426890649746d6` | #54 | #54:OPEN-DRAFT->feat/issue22-runtime-rejection-reasons-20261024 | #22(21) | — | false | PRESERVE-OPEN-PR |
| `test/issue22-shared-writer-poller-synthetic-20261022` | `1519386d02942633573ab29db2cfe8f0f21b6240` | #30 | #30:OPEN-DRAFT->main | #22(7) | — | false | PRESERVE-OPEN-PR |
| `test/issue22-synthetic-feed-lifecycle-20261024` | `8f964c733f4a9ed53458006256ac8a58523c0113` | #47 | #47:OPEN-DRAFT->feat/issue22-durable-feed-state-synthetic-20261024 | #22(5) | — | false | PRESERVE-OPEN-PR |
| `test/issue22-wal-lifecycle-acceptance-20261024` | `327dfec4f77c4871fa4050e97ae48d0b022fe836` | #41 | #41:OPEN-DRAFT->fix/issue22-ingestor-rejection-reasons-20261022 | #22(7) | — | false | PRESERVE-OPEN-PR |
| `test/issue22-writer-lock-session-finalization-20261024` | `55957e3003fb1e764b4b313e47aaf344ebd4e669` | #43 | #43:OPEN-DRAFT->test/issue22-poller-restart-schema-20261024 | #22(10) | — | false | PRESERVE-OPEN-PR |
| `test/issue82-source-time-synthetic-contract-20261110` | `ad41ecefddc7936ceaa8261a5650dfd54987ce81` | — | — | #82(8), #87(1) | — | false | PRESERVE-ISSUE-LINKED |
| `test/n2e-capture-ack-guard-20261116` | `06dc58c61f0d06d6dded62d621bc375e6a517cba` | #96 | #96:CLOSED-UNMERGED->feature/n2e-capture-secret-provider-selection-20261116 | — | — | false | PRESERVE-CLOSED-UNMERGED |
| `test/offline-provider-consumer-contract-20261122` | `00fb9b5418d4345cf1a90c55e4c711849a3e4b90` | — | — | — | — | false | UNCLASSIFIED |
| `test/stale-bundle-subscriber-contract-2026-10-12` | `5e33be9f20ce594868965306cf4e5348b4ef65ec` | #5 | #5:OPEN-DRAFT->test/consumer-bundle-interleaving-2026-10-12 | #4(1) | — | false | PRESERVE-OPEN-PR |
| `test/stale-market-accept-contract-2026-10-12` | `5450fd91fb96e6ad1c01899a8f6b65c78bc59066` | #2 | #2:OPEN-DRAFT->main | — | — | false | PRESERVE-OPEN-PR |
| `test/stale-subscriber-main-baseline-20261018` | `b92c158b40d625c8b89813d7212cd0f67b90c295` | #19 | #19:CLOSED-UNMERGED->main | #4(4), #9(1) | — | false | PRESERVE-CLOSED-UNMERGED |
| `test/stock-ingestion-runtime-20261013` | `e653d111a1499d41d03ad9e14a2b16b3a192b1cf` | — | — | #9(7) | — | false | PRESERVE-ISSUE-LINKED |
| `tooling/issue22-bwu17-window-0930-1100-20261102` | `c3c8bbda4bfd13991f54e929c37b879540fa3388` | #67 | #67:OPEN-DRAFT->fix/issue22-manifest-numeric-return-code-20261030 | #22(6), #79(1), #82(1) | — | false | PRESERVE-OPEN-PR |
| `tooling/issue22-fresh-input-harness-20261029` | `12518117cc8cace8dd8a2676a504ffdc946c5a81` | #62 | #62:OPEN-DRAFT->fix/issue22-market-freshness-20261029 | #22(11) | — | false | PRESERVE-OPEN-PR |
| `tooling/safe-offline-local-validation-20261014` | `453490fe5c55e5acf16e6f3be1520d0a0ae0f304` | #10 | #10:MERGED->test/stock-ingestion-runtime-20261013 | #9(4), #22(72), #86(2), #87(6) | — | false | PRESERVE-MERGED-HISTORY |
| `validation/issue22-bwu18-source-time-cursor-20261102` | `937e81ec6247b35cb6a1be7f7308c899e5ab43e3` | #68 | #68:OPEN-DRAFT->tooling/issue22-bwu17-window-0930-1100-20261102 | #22(9), #87(1) | — | false | PRESERVE-OPEN-PR |
| `validation/safeoffline-latest-candidate-20261018` | `290f1dbe292c430eb816b8d618d327d53e51247a` | #15 | #15:MERGED->fix/safeoffline-clean-checkout-foundation-test-20261015 | — | promote/pr15-pythonpath-test-20261018 | false | PRESERVE-MERGED-HISTORY |
| `verify/quality-report-extraction-20261124` | `7108ec3a710e6a50fd2b10bfdca526e001303956` | — | — | — | — | false | UNCLASSIFIED |

### Exact same-HEAD alias groups

| SHA | Branches sharing this exact HEAD |
|---|---|
| `948cbea4ebadee06f16fc669f467cda148ef36cf` | `backup/consumer-api-batch1-pass-20260924`; `backup/pre-consumer-api-batch2-master-contract-20260924` |
| `3b82903cf73f13445e8600803e34e68bff00545c` | `backup/consumer-api-batch2-master-contract-pass-20260924`; `backup/pre-market-snapshot-batch1-20260924` |
| `246cafea311cfcb719347ffc72b51600f6ef73ae` | `backup/ka10063-capture-replay-ready-20260924`; `backup/pre-realtime-0b0d-20260924` |
| `d9746a6530f06cd26ab2d997301771f30098f141` | `backup/ka90005-series-runner-ready-20260924`; `backup/pre-ka10063-normalizer-20260924` |
| `78cda569589a3711b12fae0eac631f2aae72e602` | `backup/ka90005-v0.2.0-freshness-gate-20260924`; `backup/pre-ka90005-series-runner-20260924` |
| `90f9d026282bf397b4802f9423b2b924c0426ebb` | `backup/manual-20260924-phase7-preflight-90f9d02`; `backup/phase7-direct-runtime-preflight-pass-20260924` |
| `4b2ffd44f6a9d409d1790f44e7ea52192eb0b783` | `backup/market-snapshot-batch1-pass-20260924`; `backup/pre-market-snapshot-batch2-20260924` |
| `dfb75aef6689c7a3f07b1e9a79254bffb86ef711` | `backup/market-snapshot-batch2-pass-20260924`; `backup/pre-sector-snapshot-batch1-20260924` |
| `b811a39eb05382700143723eb6d6f25d3c21652a` | `backup/openapi-core-bridge-batch3-pass-20260924`; `backup/pre-openapi-futures-normalizer-dq-20260924` |
| `0ced662ef01d3fc159f4f3bffc3010128af278e9` | `backup/openapi-futures-normalizer-dq-pass-20260924`; `backup/pre-snapshot-feature-engine-20260924` |
| `460b96d475b5789f63dc01619602acf2987fdc46` | `backup/phase7-direct-runtime-ready-20260924`; `backup/phase7-preflight-pass-20260924` |
| `8ac3ddc23e1252d09be3cf4dd7445fa66702e4aa` | `backup/pre-consumer-api-batch1-20260924`; `backup/snapshot-feature-batch1-pass-20260924` |
| `4ae87a0042c4a28d8fbeae414a5b3dda78e832df` | `backup/pre-openapi-futures-adapter-20260924`; `backup/realtime-normalizer-dq-pass-20260924` |
| `a62a59f6b48d811f1dd1df092e2289b71f431b61` | `backup/pre-pythonpath-promotion-pr12-20261018`; `restack/pr12-20261018` |
| `6c23d813d9403f17d1c21588d8c1e2e337b957e4` | `backup/pre-pythonpath-promotion-pr13-20261018`; `restack/pr13-20261018` |
| `112d3d67f9fe92609a861e345cbe79f8b2b0edfb` | `backup/pre-pythonpath-promotion-pr14-20261018`; `restack/pr14-20261018` |
| `199cc22e3d3ae857bd5d6acc54db8d857b4797ed` | `backup/pre-pythonpath-promotion-pr15-20261018`; `restack/pr15-20261018` |
| `d5bf59bf8f21e9d09013ce5a2dd7193a10cd4449` | `backup/pre-realtime-normalizer-dq-20260924`; `backup/realtime-runtime-validation-ready-20260924` |
| `0d9b3376cf61fd8597d13e81ae37eddd378698f1` | `backup/pre-realtime-runtime-validation-20260924`; `backup/realtime-batch3-pass-20260924` |
| `aad3dcab20d9ff1c5f6a81413ec6aa437577c6fb` | `backup/pre-shadow-runtime-batch1-20260924`; `backup/sector-snapshot-batch1-pass-20260924` |
| `a2be4d4cd58d69491ff07c85d12233db322daf26` | `backup/pre-shadow-runtime-batch2-master-adapter-20260924`; `backup/shadow-runtime-batch1-pass-20260924` |
| `adce5542db0cec30615c650af72649c2540ecf4e` | `docs/private-project-review-policy-20261109`; `fix/market-snapshot-schema-timestamps-20261109` |
| `290f1dbe292c430eb816b8d618d327d53e51247a` | `promote/pr15-pythonpath-test-20261018`; `validation/safeoffline-latest-candidate-20261018` |

### PR state totals

| State | Count |
|---|---:|
| OPEN Draft | 79 |
| OPEN Ready | 0 |
| CLOSED Merged | 22 |
| CLOSED Unmerged | 20 |
| Total | 121 |

### Checked Issue reference scope
- #22 market capture / market bridge / Issue #22 validations: 1,243 comments.
- #4 stale bundle subscriber lineage: 22 comments.
- #9 stock realtime opt-in / SafeOffline: 43 comments.
- #11 governance recovery: 1 comment.
- #23 history continuation: 33 comments.
- #79 snapshot timestamp contract: 4 comments.
- #82 Source-Time design: 25 comments.
- #86 safe-stop / N1-N2 / N2-E handoff: 49 comments.
- #87 current continuation / N2-E / diagnostic handoff: 171 comments.
- #113 stock bridge diagnostic / P0 / PR #111/#112 references: 55 comments.
- Issue references overlap PRs. A direct Issue reference is not a completion or deletion decision.

### Boundaries
- The 102 branches without a PR head mapping are not automatically orphans. Some are backups, handoff records, test artifacts, and source branches referenced by Issues.
- The 23 duplicate HEAD pairs are exact pointer aliases, not approved deletion candidates.
- PR `refs/pull/N/merge` refs are synthetic merge commits, not ordinary branch HEADs.
- All-branch Main reachability and unique unmerged commit counting, local worktree references, external system references, and Rulesets are not fully verified here.
- No merge, close, branch deletion, rename, force push, Main edit, GitHub Actions, deployment, runtime, credentials, REST/Provider/API, capture, or DB operation was performed.
- N2-E operational acceptance remains **NOT PROVEN**.


## PR #129 / #130 verification ownership and overlap — 2026-11-27

### Change ownership (avoid double-counting)
- PR #129 is the feature baseline: Provider distribution allow-list/name/version/installed-module digest, unique signer Entry Point and owner checks, independently pinned Ed25519 public-key fingerprint, Challenge verification, and fail-closed Writer gates.
- PR #130 is the direct follow-up on exact base `9271ddd46e5826b9b5532a0d0837db8187207979` (PR #129 HEAD). Its source/test changes are a pre-import hardening layer: identify the exact Entry Point target and owning installation metadata, then verify the target module digest before `EntryPoint.load()` or factory execution.
- The shared paths `provider_trust.py` and `test_provider_trust.py` are intentional sequential modifications, not duplicate independent implementations. PR #130's patch modifies the PR #129 files.
- The shared `acceptance_matrix.md`, `summary.md`, and `test_results.txt` paths are cumulative documentation. The canonical result record is `test_results.txt`; preserve PR-specific sections and do not count inherited PR #129 checks as PR #130 executions.
- PR #129 focused pytest 21-pass result is a local Codex-reported result recorded for #129 only; it is not a current-session independent rerun.
- PR #130 27-pass / 0.43s is direct execution evidence for exact baseline commit `ce3c54979f7a5e5432794fee281665fb5ee7ab34`. At current HEAD `0e597806103c1409c0755ef993af74db4b4b7b3d`, Provider source blob `bdd71e9a75abae18f17dfbba9344c5f7a6cdabe5` and test blob `82168de30be65790c0831134bb23ab9a32e778e9` remain identical to that baseline; current HEAD direct pytest/py_compile were NOT RUN.
- PR #129 changed-file set: 7 files. PR #130 changed-file set: 8 files. Shared paths: 5. PR #130 adds the branch inventory, readiness gate and signing-key design artifacts; it does not create a second implementation scope.

### Branch and ancestry facts
- PR #129: `feat/n2e-provider-trust-challenge-clean-20261126` at `9271ddd46e5826b9b5532a0d0837db8187207979`.
- PR #130: `fix/n2e-provider-preflight-20261126` at `0e597806103c1409c0755ef993af74db4b4b7b3d`; base SHA exactly equals #129 HEAD.
- Current compare: #129 -> #130 = 45 ahead / 0 behind.
- Current compare: Main `69d64c5fbb0e1043c42a9cee2b4d873b720350a3` -> #130 = 82 ahead / 4 behind.
- This inventory lists 222 remote branch names, but only a subset has recorded HEAD SHA and PR mapping. It is not a completed all-222 SHA/PR/tag/worktree audit. Do not delete any branch from this partial inventory.

### Disposition
- Keep #129 and #130 OPEN / DRAFT / UNMERGED.
- Keep Main unchanged. No Actions, branch deletion, force update or merge was performed.
- N2-E overall operational acceptance remains NOT PROVEN.


## Latest remote audit snapshot — 2026-11-27 (post-documentation updates)

This snapshot supersedes only the CURRENT-state fields above; older dated snapshots remain historical evidence.

- PR #129: `feat/n2e-provider-trust-challenge-clean-20261126`, HEAD `9271ddd46e5826b9b5532a0d0837db8187207979`, OPEN / DRAFT / UNMERGED.
- PR #130: `fix/n2e-provider-preflight-20261126`, HEAD `b977c065b4d229966f47cfe61c1c28cab219075f`, base exactly PR #129 HEAD `9271ddd46e5826b9b5532a0d0837db8187207979`, OPEN / DRAFT / UNMERGED.
- The previous canonical table value `4f6a917...`, the intermediate documentation snapshot `0e597806...`, and earlier `8fa5d39...` are historical branch heads, not the present PR HEAD.
- PR #130 remains a direct descendant of #129; latest exact ahead/behind count is recorded at the last compare snapshot in the audit log. The #129 base relation is unchanged.
- PR #130 latest branch inventory commits update inventory/evidence text only. Source and focused test blobs remain `bdd71e9a75abae18f17dfbba9344c5f7a6cdabe5` and `82168de30be65790c0831134bb23ab9a32e778e9` at the checked snapshot; they are unchanged from direct-tested baseline `ce3c549...`.
- Directly executed 27-pass result belongs to `ce3c549...` only. No fresh pytest or py_compile is claimed for the latest post-documentation HEAD.
- Current Main remains the separate default branch; no Main update, PR merge/close, branch deletion, force update, or Actions run was performed.
- This is still a subset inventory. The remote count of 222 branch names was collected, but all 222 branch SHAs, PR links, tags/releases and local worktree use have not been exhaustively reconciled.


## 2026-11-27 current-state reconciliation (supersedes older inventory count/HEAD statements)

- Current unfiltered branch listing: page sizes 100 + 100 + 23; terminal cursor returned 0 additional branches. **223 remote branch names** observed in this snapshot. Older 222 counts below are retained as historical snapshots and must not be read as current.
- An attempt to retrieve all 223 individual branch refs in one connector execution exceeded the tool's maximum call count and did not complete. **All-223 HEAD SHA reconciliation: NOT COMPLETE.**
- Full PR ↔ branch ↔ Issue ↔ tag ↔ local worktree mapping is also NOT COMPLETE. This run identified targeted relationships only; local worktrees cannot be verified through GitHub remote metadata.
- Provider Trust PR chain:
  - #129 branch `feat/n2e-provider-trust-challenge-clean-20261126`, HEAD `9271ddd46e5826b9b5532a0d0837db8187207979`, OPEN / DRAFT / UNMERGED.
  - #130 branch `fix/n2e-provider-preflight-20261126`, current queried HEAD `f1f2636c7e2ce87c1813e00a23f97e530744b1ca`, base exactly #129 HEAD, OPEN / DRAFT / UNMERGED.
  - #130 is the sequential follow-up, not a duplicate implementation. Shared source/test/documentation paths are cumulative edits.
- Provider alternatives:
  - `feat/n2e-provider-trust-challenge-20261126` HEAD `b444f35e9a101cecd66ea4ba190e8b7518e5f856`: distinct alternate implementation, source blob `5dd02e4cd62e2962ca0223c42c3ecdfb70c3837b`, test blob `ddbec78d5e5fdfb438610f6591ced1ad7dd04128`. It adds a different distribution-file digest/Entry Point owner flow; not a blob duplicate of #129 clean.
  - `feat/n2e-provider-trust-challenge-clean-20261126` HEAD `9271ddd46e5826b9b5532a0d0837db8187207979`: active PR #129 branch.
  - `feat/n2e-provider-trust-challenge-final-20261126` HEAD `528b935db81cb0b8c21a747a937ce7c43f8afa60`: only the Production capture validator file differs from the common #128 base in the compare result; it is not a separate Provider Trust implementation. It is not confirmed orphaned.
  - No matching Provider-named tags were returned by the tag-ref query. This is not proof no other tags refer to these commits.
- Related historical PRs #120/#122/#123 are OPEN / DRAFT / UNMERGED and share 11 implementation/test/validation paths with each other; #129 shares only the Production capture validator path with those older PRs. Keep these separate from #125–#130 implementation chain.
- No branch deletion, PR merge/close, force update, Main write or GitHub Actions run was performed.
