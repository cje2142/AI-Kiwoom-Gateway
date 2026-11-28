# N2-E — Minimal Local E1–E3 Acceptance Plan

Date: 2026-11-28  
Operating model: User + ChatGPT only  
Approved scope: `environment=local`, `Root=separate`, `approval=design`

## Objective

Complete only the local synthetic verification needed for the personal project. Reuse existing implementation and test fixtures. Do not build a production trust system, durable state service or secret-management infrastructure.

A local PASS means the repository's local trust contracts and failure behavior pass synthetic tests. It is not a production trust, key-custody, durability or operational acceptance.

## Exact reuse baseline

| Gate | Reuse | Existing evidence |
|---|---|---|
| E1 | PR #134/#135 Consumer Snapshot, independent Root resolver interface, Snapshot source interface, policy, Context and fail-closed Runner | 49 passed at PR #135 exact Head `c7a5bfbe72bef3e73e3a4dd2fe792d5ff4981899`, recorded with clean detached worktree in PR #140 |
| E2 | `FakeRevisionState` and current Consumer revision verification/replay tests | In-memory high-water mark, accept-newer/reject-same-or-lower, failure before CAS. This proves synthetic logic only. |
| E3 | PR #132 latest Writer challenge / trust-record implementation and synthetic test suite; PR #133 receipt verifier tests/contracts | Fake Provider, ephemeral Ed25519 keys, independent public trust record, challenge signature verification, unknown/inactive/revoked/wrong key rejection; synthetic receipt and pre-EntryPoint ordering where covered. |

Do not use PR #126's historical 7-test result as the only E3 proof: PR #132 is the later trust-hardening implementation. PR #133 is the later Installer Receipt integration contract. Their production provisioning blockers remain.

## E1 — Consumer Root + Snapshot

Existing local tests already create an ephemeral Ed25519 Root key, provide the public Root through a FakeTrustRoot resolver and supply a typed signed Snapshot through FakeSnapshotSource. They cover:
- Valid signed Consumer Snapshot and active Writer key resolution.
- Signature, registry, authority, audience, time/expiry and revision rejection.
- Duplicate JSON key and invalid scalar rejection.
- Single Snapshot read through ConsumerTrustContext.
- Source outage, invalid Snapshot type, missing Root and missing revision state fail closed.

Acceptance for the current synthetic/local scope:
- [x] Separate Root and Snapshot source interfaces are represented independently by the existing test fakes.
- [x] Ephemeral test Root is generated inside test fixture; no production key is used.
- [x] Existing exact PR #135 local run includes the Consumer Snapshot suite: 49 passed overall.
- [ ] Confirm the exact local command and SHA if rerunning is needed; do not rerun the already-recorded suite solely to duplicate evidence.

No separate local Root/Source production adapter is required for the approved synthetic-only scope. Do not add a repository constant, CLI flag, environment pin or local config trust anchor.

**E1 local disposition:** Existing synthetic contract/verification coverage is sufficient for local design acceptance. Production Root and authenticated source remain NOT CLAIMED.

## E2 — Revision CAS

Approved scope decision for this local-only plan: retain the in-memory fake. No persistent backend is needed to pass the synthetic local scope.

Existing checks demonstrate:
- Revision starts at a known high-water mark.
- A strictly newer revision is accepted.
- Same/lower revision replay is rejected.
- Invalid Manifest / DB path cases do not advance the revision before acceptance.

Acceptance:
- [x] Reuse the existing fake revision-state tests.
- [x] Verify the verifier's pre-CAS ordering using the existing Manifest tests.
- [x] No new JSON/SQLite/database/file backend.
- [x] No use of the operational Market Capture DB.
- [ ] If persistent cross-process/restart durability later becomes a project requirement, create a separate design proposal and obtain User approval before implementation.

**E2 local disposition:** PASS is permitted only as synthetic in-memory anti-replay logic. Durable cross-process persistence is N/A for this scope, not PASS.

## E3 — Writer signer / Provider / receipt

Reuse the latest hardened paths:
- PR #132: `08_Tests/unit/consumer/test_writer_manifest_cli_signer.py`
- PR #132: `08_Tests/specs/n2e_provider_trust_synthetic_test_spec.md`
- PR #133: existing Provider Installation Receipt verifier tests/contracts on its branch.

The PR #132 test file already contains synthetic tests for:
- Valid Provider challenge verified with independent public key.
- Forged 64-byte signature rejection.
- Unknown, revoked and inactive key rejection.
- Wrong public key rejection.
- Zero/multiple Provider Entry Points and non-callable factory rejection.
- Temporary output paths and fake Provider/transport/writer/collector.

Acceptance:
- [ ] Run the PR #132 synthetic Provider trust test at its exact PR #132 Head.
- [ ] Run the existing PR #133 receipt verifier tests at its exact PR #133 Head only if those tests are present in the current checkout and required for local E3 acceptance.
- [ ] Confirm test counts and exact commit SHAs.
- [ ] Reuse existing PR #133/PR #132 evidence where it is already recorded; do not duplicate tests or run unrelated Writer collection.
- [ ] Do not allow test fixtures to touch actual Kiwoom credentials, REST, operational DB/WAL/SHM or runtime_data.

Local E3 can prove Provider interface and challenge/trust-record logic plus the synthetic Receipt verifier path where test coverage exists. It cannot prove production key non-exportability, actual package provenance from a controlled installer, real Installer Receipt issuance, or live Provider installation.

**E3 local disposition:** Pending exact local test result at PR #132/PR #133 heads. Production custody/provenance remains NOT CLAIMED.

## Minimal user-run validation

Because the local Windows device is currently offline to remote tooling, the User runs the commands locally and supplies output. Do not rerun E1's already-completed 49-test suite unless the SHA changes.

From the repository worktree, run only the E3 targeted test file on the PR #132 commit/worktree:

```powershell
python -m pytest -q 08_Tests/unit/consumer/test_writer_manifest_cli_signer.py
```

If PR #133 has a focused receipt test, locate the exact tracked test path from the PR #133 tree and run that one test file only. Do not guess the path, and do not run a full repo suite.

For each result, record:
- exact PR/commit SHA;
- exact pytest command;
- pass/fail/skip/warning count;
- OS/Python version;
- clean/dirty worktree;
- synthetic-only confirmation.

## PASS rules

| Gate | Local pass rule | Excluded from local pass |
|---|---|---|
| E1 | Existing 49-test result at exact PR #135 SHA; Root/Snapshot fake interfaces and signature/policy/fail-closed cases pass | Real Root distribution, source authentication, production Snapshot |
| E2 | Existing fake revision high-water/replay/pre-CAS tests pass | Persistent CAS, cross-process and restart durability |
| E3 | PR #132 independent-key challenge tests pass; PR #133 receipt tests pass if part of local target | Production HSM/key custody, installer issuance, live package provenance |

Overall local E1–E3 can be marked **LOCAL SYNTHETIC PASS** only when E3's exact local run is recorded and no required focused test is missing. The production/operational N2-E status remains **NOT PROVEN**.

## Safety boundaries

- No production keys, API credentials, Credential Manager, secret-store or token access.
- Only test-generated ephemeral keys in isolated test fixtures.
- No actual Writer/Consumer process, live REST, capture, Collector/Scheduler, account or order operation.
- No operational DB/WAL/SHM/runtime_data access.
- No GitHub Actions.
- No changes to `main`, PR #133, PR #134 or PR #135.
- Do not modify the 49-pass E1 evidence or rerun it without a specific reason.
- Keep Market Capture disabled and the Runner default trust provider fail-closed.

## Current status

- E1 local synthetic coverage: PASS evidence exists at PR #135 Head `c7a5bfbe72bef3e73e3a4dd2fe792d5ff4981899`.
- E2 in-memory synthetic anti-replay: existing tests to be reused; durable backend N/A for current local scope.
- E3 hardened Writer Provider challenge: exact focused local run pending; receipt synthetic coverage to be reused where present.
- Production E1/E2/E3: NOT CLAIMED / NOT PROVEN.
