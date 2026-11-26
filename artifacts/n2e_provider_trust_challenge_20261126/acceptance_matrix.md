# N2-E Provider Trust and Challenge Acceptance

| Criterion | Required evidence | Status |
|---|---|---|
| Exact Provider distribution name | Installed metadata matches allow-list | Implemented; test pending execution |
| Exact Provider version | Installed version matches allow-list | Implemented; test pending execution |
| Provider artifact content hash | Installed entry-point package files match SHA-256 allow-list | Implemented; test pending execution |
| Unique Provider entry point | Exactly one entry point in approved distribution | Implemented; test pending execution |
| Public-key fingerprint | Configured SHA-256 matches exact 32 raw key bytes | Implemented; test pending execution |
| Provider signer identity | Key ID maps to independently pinned public key | Implemented; test pending execution |
| Ed25519 challenge verification | Actual 64-byte signature verifies with pinned public key | Implemented; test pending execution |
| Wrong-key same-length signature | Rejected before Writer setup | Test added; execution pending |
| Unapproved package/version/hash | Rejected | Test added; execution pending |
| Duplicate provider entry point | Rejected | Test added; execution pending |
| Production Provider package | Not installed or selected | NOT AUTHORIZED |
| Production signing key | Not generated or used | NOT AUTHORIZED |
| Live Writer–Consumer DB identity | No operational observation | NOT PROVEN |
| Overall N2-E | Synthetic code evidence only | NOT PROVEN |

Note: the package fingerprint currently hashes installed files under the declared entry-point top-level module, not the original wheel archive. The approved SHA-256 must be produced by the same deterministic installed-file hashing procedure. This provides installed code allow-listing but does not replace publisher/build provenance verification. Do not claim wheel provenance attestation from this hash.
