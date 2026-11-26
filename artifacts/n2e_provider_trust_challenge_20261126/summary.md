# N2-E Provider Trust and Challenge

## Code implementation
- PR #129 adds Provider distribution name/version and installed-module digest allow-list, unique Entry Point and owner verification, independently approved Ed25519 public-key fingerprint, and domain-separated Challenge verification against that pinned key.
- PR #130 hardens pre-import checks for the exact discovered Entry Point target and owning distribution installation identity/digest before EntryPoint.load() or factory execution.
- Installed-module digest is NOT the original wheel archive SHA-256, release artifact hash, or publisher/build provenance.
- Code-level fail-closed controls do not prove production deployment, key custody, immutable running build identity, or live DB identity.

## Verification — keep PR baselines separate
- PR #129: local Codex reported focused pytest **21 passed**, py_compile **PASS**, git diff --check **PASS (exit code 0)**. This result applies only to PR #129.
- PR #130 target HEAD `8ab1021541204903b61b61e76501a32bb81e29d4`: pytest **NOT RUN / BLOCKED** (0 collected / 0 passed / 0 failed / 0 skipped); py_compile **NOT RUN / BLOCKED**; latest git diff --check **NOT RUN**. Python 3.12 and 3.13 executables returned Access Denied.
- No GitHub Actions were used.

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
