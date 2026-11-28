# N2-E E1 — Local Design Decision and Synthetic Validation Plan

Date: 2026-11-28  
Decision authority: User  
Status: **DECIDED FOR LOCAL DESIGN ONLY — E1 OPERATIONAL ACCEPTANCE BLOCKED**

## 1. Recorded user decision

The User explicitly selected:

| Decision | Approved value | Boundary |
|---|---|---|
| Environment | `local` | Isolated local development/test environment only |
| Trust Root | `separate` | Consumer-specific Root, distinct from Writer, Provider, Installer and release trust |
| Approval scope | `design` | Architecture/design and synthetic non-operational validation only |
| Production key/secret access | **NOT APPROVED** | Prohibited unless separately authorized |

This is a bounded design decision, not approval to provision or access a production trust service.

## 2. Work permitted by this decision

Permitted:
- Review existing N2-E trust contracts and tests on isolated branches.
- Use ephemeral Ed25519 test keys generated inside unit-test fixtures.
- Use synthetic Consumer Snapshot objects, fake Root resolvers, fake Snapshot sources and in-memory revision-state fakes.
- Run local unit tests and static checks in an isolated worktree, provided the owner runs them in the authorized local environment.
- Record test outcomes with exact commit SHA, command, environment, result and limitations.
- Propose an adapter boundary for a future local-only provider seam, but do not add a production provider or deployment configuration.

Not permitted:
- Read, enumerate, export, generate, import, rotate or revoke production keys.
- Access Windows Credential Manager, environment secrets, secret managers, tokens or credentials.
- Connect to a production or shared Snapshot source, create an issuer, publish a live Snapshot or select a hosted service.
- Access Gateway/Consumer processes, operational DB/WAL/SHM/runtime_data, REST, capture, Collector/Scheduler, accounts or orders.
- Enable Market Capture, change Ops config, alter Runner defaults, or run GitHub Actions.
- Modify `main` or PR #133, #134 or #135; merge or approve any PR.

## 3. Architecture decision

Keep the Consumer trust boundary independent:
- `ConsumerTrustRoot` resolves the Consumer Snapshot signing public key.
- `ConsumerTrustSnapshotSource` retrieves the signed Snapshot as a read-only source.
- The source must not supply, replace or bootstrap the Root.
- The Snapshot signer is separate from Writer Manifest, Provider challenge, Installer Receipt and release signing authorities.
- The Consumer Runner receives the existing `ConsumerTrustContext` through its explicit injection seam. The default remains unavailable/fail-closed.
- No static key, repository constant, ordinary config, CLI flag or guessed environment variable may become a trust fallback.

No new parser, signature verifier, Root pin format or second trust context should be introduced. Reuse the contracts already present in PR #134/#135.

## 4. Existing synthetic evidence to reuse

The following test suites already contain synthetic coverage and should be run/reviewed rather than duplicated:

| Test file | Existing coverage relevant to E1 |
|---|---|
| `08_Tests/unit/consumer/test_consumer_trust_snapshot.py` | Ephemeral Ed25519 Root, fake Root resolver, fake Snapshot source, typed Snapshot verification, signature/claim/freshness/revision rejection, duplicate JSON key rejection, one-read Context behavior, source outage, invalid source type, missing Root/revision state |
| `08_Tests/unit/consumer/test_run_consumer_api_isolation.py` | Runner fail-closed composition and no Poller/App/Uvicorn startup when required trust dependencies are unavailable or invalid |
| `08_Tests/unit/consumer/test_manifest_signing.py` | Signed synthetic Manifest verification, Snapshot/Context binding and Windows-only synthetic SQLite identity checks |

These tests are fixtures, not proof of production Root custody, source authentication, durable CAS, or operational deployment. The existing fake revision state is in-memory and is not accepted as production anti-rollback storage.

## 5. Local validation sequence

Run only in an isolated local worktree with no production services or credentials available to the test process.

1. Confirm the checkout is the intended PR #135 implementation Head or an explicitly reviewed descendant. Record `git rev-parse HEAD`.
2. Confirm the worktree is clean and the test paths match the repository revision.
3. Run the focused synthetic suite:

   ```powershell
   python -m pytest -q 08_Tests/unit/consumer/test_consumer_trust_snapshot.py 08_Tests/unit/consumer/test_run_consumer_api_isolation.py 08_Tests/unit/consumer/test_manifest_signing.py
   ```

4. Run compile validation only for the changed implementation files in that isolated branch, using the repository's established compile command.
5. Run `git diff --check`.
6. Record the exact SHA, Python version, OS, command, pass/fail/skip counts, warnings and worktree state.

The Windows-specific SQLite HANDLE tests may be skipped on non-Windows hosts. A skip is not a pass for physical identity. Do not access the operational database to replace the synthetic test.

## 6. Acceptance criteria for this local design slice

- [ ] User decision is recorded with the exact boundary above.
- [ ] Existing tests are reused; no duplicate parser/verifier or parallel fixture framework is added.
- [ ] Ephemeral test keys remain test-only and are never persisted as production trust material.
- [ ] Fake Root and fake Snapshot source remain test-only.
- [ ] Missing source, unknown Root, invalid signature, wrong registry/authority/audience, stale/expired Snapshot, malformed/duplicate JSON and replay/rollback fail closed.
- [ ] Runner fails before Manifest acceptance, identity minting, Poller construction and Uvicorn startup when trust dependencies are missing or invalid.
- [ ] Market Capture remains disabled and the default provider remains unavailable.
- [ ] Local test evidence is tied to the exact tested SHA and is not represented as operational acceptance.

## 7. Remaining decisions and blockers

This design approval does not decide:
- production deployment boundary/process identity;
- production Root key ID, public-key fingerprint, provisioning channel or issuer custody;
- production Snapshot source/product/endpoint and source authentication;
- registry, authority, audience, maximum Snapshot age, clock-skew or trusted-time policy values;
- durable protected revision CAS implementation;
- rotation, revocation, recovery, audit retention or production evidence authorization.

These remain subject to the parent D1 decision register and separate explicit approval. In particular, no production provisioning or secret access may be inferred from this local design decision.

## 8. Current result

**Design boundary: DECIDED.**  
**Synthetic test strategy: EXISTING COVERAGE IDENTIFIED; LOCAL RERUN REQUIRED AT THE EXACT CURRENT HEAD.**  
**E1 Root/source operational provisioning: NOT APPROVED, NOT PROVISIONED, NOT PROVEN.**  
**N2-E operational acceptance: NOT PROVEN.**

No production resources, keys, secrets, processes, databases or runtime configuration were accessed or changed in preparing this record.
