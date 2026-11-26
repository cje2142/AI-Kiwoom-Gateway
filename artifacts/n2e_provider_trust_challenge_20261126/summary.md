# N2-E Provider Trust and Challenge

## Code implementation
- PR #129 adds Provider distribution name/version and installed-module digest allow-list, unique Entry Point and owner verification, independently approved Ed25519 public-key fingerprint, and domain-separated Challenge verification against that pinned key.
- PR #130 hardens pre-import checks for the exact discovered Entry Point target and owning distribution installation identity/digest before EntryPoint.load() or factory execution.
- Installed-module digest is NOT the original wheel archive SHA-256, release artifact hash, or publisher/build provenance.
- Code-level fail-closed controls do not prove production deployment, key custody, immutable running build identity, or live DB identity.

## Verification — keep PR baselines separate
- PR #129: local Codex reported focused pytest **21 passed**, py_compile **PASS**, git diff --check **PASS (exit code 0)**. This result applies only to PR #129.
- PR #130 initial local fixture-repair run: focused pytest **27 passed in 0.40s**, py_compile **PASS (exit 0)**, git diff --check **PASS (exit 0)** on the locally modified test file; it did not test the remote blob at that time.
- Latest focused verification: remote test blob `82168de30be65790c0831134bb23ab9a32e778e9` at commit `9abfc0d037213b46b8bc6be4db730266c5237f91` exactly matched the local test file. In VERIFY Worktree source HEAD `92a0eb314777bf097893e3fe8bdfbd07566bc926`, focused pytest **27 passed in 0.39s**, py_compile **PASS (exit 0)**, and git diff --check **PASS (exit 0)**.
- This is focused test-file evidence combined with the stated local source checkout; it is **not** a full checkout/test of the complete remote commit `9abfc0d037213b46b8bc6be4db730266c5237f91`.
- The redundant fixture `.dist-info mkdir()` calls were removed from the remote test file in commit `9abfc0d037213b46b8bc6be4db730266c5237f91`.
- GitHub Actions: **NOT USED**.

## Operational acceptance
- Original wheel SHA-256 and publisher/build provenance intake: **NOT IMPLEMENTED / NOT PROVEN**.
- Approved production Provider package and deployment trust policy: **NOT PROVEN**.
- Protected Production Ed25519 key custody and two-person approvals: **NOT AUTHORIZED / NOT PROVEN**.
- Immutable Writer build identity and independently attested running artifact: **NOT PROVEN**.
- Live Writer–Consumer physical DB identity: **NOT PROVEN / NOT AUTHORIZED**.
- Overall N2-E operational acceptance: **NOT PROVEN**.

## Owners and prerequisites
- Wheel provenance — Provider release/build owner; approved wheel filename+SHA-256, source commit, build provenance, dependency record and independent intake approval.
- Provider deployment — Writer release/deployment owner and security approver; approved package/version/hash, signed-off deployment policy and host package inventory.
- Production key — key custodian/security owner, independent approver, Writer operator and Consumer trust administrator; backend decision, non-exportability/access policy, audit/lifecycle evidence and separate two-person production approval. No key provisioning is authorized here.
- Writer identity — Writer build/release owner; immutable artifact digest tied to source commit/toolchain and independent running-deployment attestation.
- DB identity — Writer/Consumer operators and independent evidence reviewer; separately approved read-only evidence tying manifest identity, canonical DB path/file identity and contemporaneous physical-handle observation. No runtime DB access is authorized here.


## PR #130 latest remote revision verification — 2026-11-26

Remote PR branch HEAD: `9abfc0d037213b46b8bc6be4db730266c5237f91`.
Test file blob at that HEAD: `82168de30be65790c0831134bb23ab9a32e778e9`.

User-provided PowerShell evidence from isolated verification Worktree `D:\\chatgpr\\AI-Kiwoom-Gateway-PR130-VERIFY-20261126`:
- Worktree checkout HEAD remained `92a0eb314777bf097893e3fe8bdfbd07566bc926`; it was not advanced to the remote commit `9abfc0d037213b46b8bc6be4db730266c5237f91`.
- The test file working-tree Git blob matched the remote test-file blob `82168de30be65790c0831134bb23ab9a32e778e9` exactly.
- Focused pytest: **27 passed in 0.39s**, exit 0.
- `py_compile` for Provider trust source and focused test file: **PASS**, exit 0.
- `git diff --check`: **PASS**, exit 0; Git emitted an LF-to-CRLF working-copy warning only.
- The test run therefore exercised the exact remote test-file content, with the source code from the local Worktree checkout at `92a0eb314777bf097893e3fe8bdfbd07566bc926`. It is **not** a full checkout/test of the complete remote commit `9abfc0d037213b46b8bc6be4db730266c5237f91`.
- The successful local fixture repair removed redundant `.dist-info` directory creation calls in two tests. Those three calls were then removed from the remote test file in commit `9abfc0d037213b46b8bc6be4db730266c5237f91`.
- GitHub Actions: **NOT USED**.

Evidence boundary: PR #130 focused test-file verification is PASS for the tested remote test-file blob and local source checkout combination described above. A fresh run with the complete remote commit `9abfc0d037213b46b8bc6be4db730266c5237f91` checked out remains **NOT RUN**. Do not describe the result as a full-HEAD verification.

Operational status remains unchanged:
- Original wheel archive SHA-256 and publisher/build provenance: **NOT IMPLEMENTED / NOT PROVEN**.
- Approved production Provider deployment: **NOT PROVEN**.
- Production key custody/provisioning: **NOT AUTHORIZED / NOT PROVEN**.
- Immutable Writer build identity: **NOT PROVEN**.
- Live Writer–Consumer physical DB identity: **NOT PROVEN / NOT AUTHORIZED**.
- Overall N2-E operational acceptance: **NOT PROVEN**.
