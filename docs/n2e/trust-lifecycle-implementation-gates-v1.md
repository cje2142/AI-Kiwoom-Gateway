# N2-E Trust Lifecycle — Implementation Gates

Date: 2026-11-27  
Branch: `codex/n2e-trust-lifecycle-design-20261127`  
Design base: `dec483418bdc018cff5285ec71b6696366e77be9`

| Step | Deliverable | Current state | Exit evidence |
|---|---|---|---|
| 1 | Provider provenance source review | PARTIAL PASS | owner-run R7: 37 synthetic tests passed; code review findings recorded |
| 2A | Installer receipt schema and issuing/verification contract | DESIGN COMPLETE | design review; concrete issuer/root and deployment source selected |
| 2B | Actual installer integration | BLOCKED | pre-install wheel hash, verified release metadata, signed receipt and protected immutable publication |
| 3A | Writer registry snapshot contract | DESIGN COMPLETE | authority/root/audience/source/anti-rollback mechanism selected |
| 3B | Writer registry adapter/composition root | BLOCKED | deploy-owned read-only adapter, independent root, protected revision state, freshness/audit tests |
| 4A | Consumer trust snapshot contract | DESIGN COMPLETE | independent authority/root and Consumer audience/source selected |
| 4B | Consumer code integration | NOT STARTED | API call-site inventory, adapter, anti-rollback/freshness and full synthetic tests |
| 5 | Production key custody and physical identity | NOT AUTHORIZED / NOT PROVEN | separate explicit authorization and bounded operational evidence |

## Stop rules

- Do not merge this branch or change `main`.
- Do not mutate PR #125, #126 or #132.
- Do not run GitHub Actions.
- Do not read/use production signing private keys, credentials, Gateway/Consumer processes, operational SQLite DB/WAL/SHM or `runtime_data`.
- Do not run live capture or real orders.
- Do not claim production provenance, HSM custody or physical Writer–Consumer identity from synthetic tests.
- Preserve all local worktrees and evidence.
- No default backend, installer, cloud vault, registry, release root, deployment audience or production values may be invented.

## Next source-code tasks after deployment decisions

1. Add strict canonical receipt models and cryptographic verification independent from Provider package.
2. Add receipt adapter interface and fake synthetic fixtures; actual production adapter remains a separate package/owner deliverable.
3. Add revision/freshness/anti-rollback snapshot model and Writer adapter contract.
4. Inventory every Consumer call site that can reach `verify_writer_manifest()`; centralize Consumer trust source injection without creating a pinned-key production fallback.
5. Add synthetic lifecycle matrix and assert `VerifiedDatabaseIdentity` cannot be minted on any trust failure.
6. Owner-run focused tests using separate fresh worktree and saved evidence.
