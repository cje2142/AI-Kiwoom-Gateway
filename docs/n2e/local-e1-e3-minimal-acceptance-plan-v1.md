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
- [x] PR #132 test at exact Head `b29a14d001835840cd325d0e37218296395f9a86` initially reported 18 passed / 1 failed due solely to an assertion message-pattern mismatch; the isolated test-only correction is PR #144.
- [x] Corrected PR #144 exact Head `7a2e7de2c43cb5389dab5fad5a8c889a16d216d5`: `19 passed, 0 failed` for `test_writer_manifest_cli_signer.py`; clean detached worktree; Python 3.12; one non-fatal pytest-asyncio warning.
- [x] PR #133 exact current Head `c55b5e859e945ab2bebd555b002b4ead157586ef`: `54 passed, 0 failed` across `test_provider_provenance.py` and `test_writer_manifest_cli_signer.py`; clean detached worktree; Python 3.12; one non-fatal pytest-asyncio warning.
- [x] Confirm exact test counts and commit SHAs; historical PR #132 19-pass at `f8d048de...` and PR #133 54-pass at `01b675...` remain separate older evidence and are not substituted for current results.
- [ ] Reuse existing PR #133/PR #132 evidence where it is already recorded; do not duplicate tests or run unrelated Writer collection.
- [ ] Do not allow test fixtures to touch actual Kiwoom credentials, REST, operational DB/WAL/SHM or runtime_data.

Local E3 can prove Provider interface and challenge/trust-record logic plus the synthetic Receipt verifier path where test coverage exists. It cannot prove production key non-exportability, actual package provenance from a controlled installer, real Installer Receipt issuance, or live Provider installation.

**E3 local disposition:** PASS for the bounded synthetic Writer Provider challenge and Installer Receipt/provenance test scope, using PR #144 exact Head for the corrected challenge suite and PR #133 exact Head for the paired provenance/receipt suite. This does not prove an actual controlled Installer, production Trust Registry, Provider installation, package-source authenticity, or production key custody. Those remain NOT CLAIMED / NOT PROVEN.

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

Overall local E1–E3 synthetic verification is **LOCAL SYNTHETIC PASS** for the explicitly bounded scope: E1 existing PR #135 Consumer Snapshot/Runner coverage, E2 in-memory revision replay/pre-CAS tests, and E3 PR #144 corrected Writer challenge suite plus PR #133 provenance/Receipt suite. This is not production trust acceptance. Durable CAS, actual Installer issuance and authenticated source, production trust roots/registries, key custody, and live Writer–Consumer HANDLE proof remain **NOT PROVEN**.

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
- E3 Writer Provider challenge: **19 passed** at PR #144 exact Head `7a2e7de2c43cb5389dab5fad5a8c889a16d216d5`.
- E3 Provider provenance + installation Receipt synthetic tests: **54 passed** at PR #133 exact Head `c55b5e859e945ab2bebd555b002b4ead157586ef`.
- PR #132/#133/#134/#135 and `main` remain unmodified by this evidence reconciliation.
- Local E1–E3 synthetic scope: **PASS**; Production E1/E2/E3: NOT CLAIMED / NOT PROVEN.

## Evidence reconciliation addendum — 2026-11-29

This addendum supersedes only the pending E3 checkboxes and current-status summary above. It does not alter source code or broaden the approved local synthetic scope.

| Evidence | Exact commit | Command scope | Result |
|---|---|---|---|
| E1 Consumer Snapshot / Runner | PR #135 `c7a5bfbe72bef3e73e3a4dd2fe792d5ff4981899` | Existing focused Consumer/Runner suite recorded in prior evidence | 49 passed (existing evidence; not rerun) |
| E2 revision anti-replay | PR #135 `c7a5bfbe72bef3e73e3a4dd2fe792d5ff4981899` | Existing `FakeRevisionState`, replay and pre-CAS coverage within the focused suite | Synthetic in-memory behavior only; no durable backend claimed |
| E3 Writer Provider challenge | PR #144 `7a2e7de2c43cb5389dab5fad5a8c889a16d216d5` | `python -m pytest -q 08_Tests/unit/consumer/test_writer_manifest_cli_signer.py` | 19 passed, 0 failed; clean detached worktree; Python 3.12; one non-fatal pytest-asyncio warning |
| E3 provenance + signed installation Receipt | PR #133 `c55b5e859e945ab2bebd555b002b4ead157586ef` | `python -m pytest -q 08_Tests/unit/consumer/test_provider_provenance.py 08_Tests/unit/consumer/test_writer_manifest_cli_signer.py` | 54 passed, 0 failed; clean detached worktree; Python 3.12; one non-fatal pytest-asyncio warning |

The initial PR #132 run at exact Head `b29a14d001835840cd325d0e37218296395f9a86` was 18 passed / 1 failed because an expected exception-message regex omitted the implementation's challenge-verification error text. PR #144 contains the one-line test-only correction and its exact-head 19-pass run. PR #132 Head itself was not changed.

### Remaining non-local / operational blockers

1. Actual controlled Installer must hash wheel bytes before installation and issue an authenticated Receipt; current code validates synthetic Receipt contracts but does not itself prove Installer operation.
2. Writer Trust Registry and Consumer Snapshot source/Root require actual independently authenticated deployment adapters and approved trust-root material; repository protocols and test fakes are not those adapters.
3. Protected monotonic revision state needs durable atomic CAS across restart/concurrency; the approved synthetic scope uses in-memory test doubles only.
4. Production private-key custody/access/rotation/revocation/audit evidence is not available.
5. Live Writer and Consumer open-handle identity comparison on the approved main SQLite file has not been performed.

No production credentials/keys, Credential Manager, Gateway/Consumer processes, operational DB/WAL/SHM, REST/capture, Collector/Scheduler, accounts/orders or GitHub Actions were accessed. Market Capture remains disabled. Do not rerun the passing local tests without a source SHA change or a specific reason. Do not merge or alter `main`, PR #132–#135, or PR #144 as part of this documentation reconciliation.
