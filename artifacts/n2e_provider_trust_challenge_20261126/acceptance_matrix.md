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
| PR #130 local fixture-repair tests | Local modified test file, source HEAD `c7a9bb48c218cc43a323c7edded03b62c682e0cfa` | Local report: 27 passed; not a run against the then-current remote test blob |
| PR #130 current remote HEAD tests | Fresh pytest for current HEAD `e5c2e759d97eb5fea5028bf28eec7af5166dd123` | NOT RUN — fresh run required |
| PR #130 local fixture-repair compile | Local modified test file | Local report: PASS (exit 0); not a current remote HEAD run |
| PR #130 current remote HEAD compile | py_compile for current HEAD `e5c2e759d97eb5fea5028bf28eec7af5166dd123` | NOT RUN — fresh run required |
| PR #130 local working diff check | git diff --check after fixture repair | PASS (exit 0); local working tree only |
| Original wheel SHA-256 / publisher provenance | Approved wheel intake binding wheel hash, source commit and build provenance | NOT IMPLEMENTED / NOT PROVEN |
| Approved production Provider deployment | Approved package/policy and host deployment inventory | NOT PROVEN |
| Production Ed25519 key custody | Protected backend, access policy, audit, lifecycle and two-person approval | NOT AUTHORIZED / NOT PROVEN |
| Immutable Writer build identity | Release artifact digest bound to source commit/toolchain and attested running deployment | NOT PROVEN |
| Live Writer–Consumer physical DB identity | Approved contemporaneous read-only identity evidence bundle | NOT PROVEN / NOT AUTHORIZED |
| Overall N2-E operational acceptance | All implementation, deployment and live-evidence gates | NOT PROVEN |

Installed Provider module digest is not the original wheel archive SHA-256 or publisher/build provenance. PR #129 PASS is not inherited by PR #130.
