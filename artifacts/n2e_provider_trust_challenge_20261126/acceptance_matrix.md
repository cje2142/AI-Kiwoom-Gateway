# N2-E Provider Trust and Challenge Acceptance

| Criterion | Expected | Status |
|---|---|---|
| Provider name/version/module digest | exact allow-list match | Implemented; local Codex reported PASS |
| Single Provider Entry Point | exactly one | Implemented; local Codex reported PASS |
| Entry Point owner | approved distribution/version | Implemented; local Codex reported PASS |
| Public key | 32 bytes and separately approved SHA-256 fingerprint | Implemented; local Codex reported PASS |
| Challenge | Ed25519 signature verifies under pinned public key | Implemented; local Codex reported PASS |
| Wrong key / unknown Key ID | fail closed | Tests added; local Codex reported PASS |
| Missing public-key policy | fail before Writer setup | Test added; local Codex reported PASS |
| Original wheel publisher provenance | separate approved wheel intake record | NOT IMPLEMENTED |
| Production key | no key provisioned | NOT AUTHORIZED |
| Live Writer–Consumer DB Identity | no live observation | NOT PROVEN |
| Overall N2-E | all implementation gates and live evidence | NOT PROVEN |

Installed module digest is not wheel archive SHA-256 or publisher provenance.
