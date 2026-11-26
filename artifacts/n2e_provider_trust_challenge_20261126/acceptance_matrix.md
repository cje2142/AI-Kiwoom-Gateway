# N2-E Provider Trust and Challenge Acceptance

| Criterion | Expected evidence / acceptance | Status |
|---|---|---|
| Provider distribution allow-list | Exact normalized name, version and installed-module SHA-256 | IMPLEMENTED in PR #129; local Codex reported PASS |
| Single Provider Entry Point | Exactly one matching signer Entry Point | IMPLEMENTED in PR #129; local Codex reported PASS |
| Entry Point owner | Owner matches approved distribution metadata | IMPLEMENTED in PR #129; local Codex reported PASS |
| Exact target preflight | Discovered Entry Point target and owner installation identity/digest checked before load/factory | IMPLEMENTED in PR #130; fresh tests NOT RUN |
| Public-key pin | 32-byte Ed25519 public key and independently supplied SHA-256 fingerprint | IMPLEMENTED in PR #129; local Codex reported PASS |
| Challenge | Signature verifies under independently pinned public key | IMPLEMENTED in PR #129; local Codex reported PASS |
| Wrong key / unknown Key ID / missing policy | Fail closed before Writer side effects | IMPLEMENTED in PR #129; local Codex reported PASS |
| PR #130 focused tests | Fresh pytest for target HEAD `8ab1021541204903b61b61e76501a32bb81e29d4` | NOT RUN / BLOCKED — Python 3.12/3.13 Access Denied |
| PR #130 compile | py_compile against target HEAD | NOT RUN / BLOCKED |
| PR #130 diff check | git diff --check against target HEAD | NOT RUN in latest execution |
| Original wheel SHA-256 / publisher provenance | Approved wheel intake binding wheel hash, source commit and build provenance | NOT IMPLEMENTED / NOT PROVEN |
| Approved production Provider deployment | Approved package/policy and host deployment inventory | NOT PROVEN |
| Production Ed25519 key custody | Protected backend, access policy, audit, lifecycle and two-person approval | NOT AUTHORIZED / NOT PROVEN |
| Immutable Writer build identity | Release artifact digest bound to source commit/toolchain and attested running deployment | NOT PROVEN |
| Live Writer–Consumer physical DB identity | Approved contemporaneous read-only identity evidence bundle | NOT PROVEN / NOT AUTHORIZED |
| Overall N2-E operational acceptance | All implementation, deployment and live-evidence gates | NOT PROVEN |

Installed Provider module digest is not the original wheel archive SHA-256 or publisher/build provenance. PR #129 PASS is not inherited by PR #130.
