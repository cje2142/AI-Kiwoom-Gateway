# N2-E Provider Trust and Challenge Acceptance

| Criterion | Required evidence | Current result |
|---|---|---|
| Exact Provider distribution name/version | Installed metadata matches controlled allow-list | Implemented; local execution pending |
| Installed Provider module-content SHA-256 | Hash matches controlled allow-list | Implemented; local execution pending |
| Original wheel SHA-256 / publisher provenance | Independently approved wheel intake record linked to installed distribution | NOT IMPLEMENTED by this code |
| Unique Provider entry point | Exactly one entry point in approved distribution and loaded owner matches it | Implemented; local execution pending |
| Public-key fingerprint | SHA-256 matches exact 32 raw key bytes | Implemented; local execution pending |
| Provider signer identity | Key ID maps to independently pinned public key | Implemented; local execution pending |
| Ed25519 Challenge verification | Actual 64-byte signature verifies against pinned key | Implemented; local execution pending |
| Wrong-key same-length signature | Rejected before Writer setup | Test added; execution pending |
| Unapproved package/version/hash | Rejected before Writer setup | Test added; execution pending |
| Missing controlled policy / public key | Rejected before Writer setup | Test added; execution pending |
| Production Provider package | Not installed or selected | NOT AUTHORIZED |
| Production signing key | Not generated or used | NOT AUTHORIZED |
| Live Writer–Consumer DB identity | No operational observation | NOT PROVEN |
| Overall N2-E | Synthetic implementation evidence only; local tests not run in this authoring session | NOT PROVEN |

Installed module-content hash and original wheel artifact hash are different trust statements. Do not call the installed module hash a wheel hash or publisher provenance attestation.
