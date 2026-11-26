# N2-E Provider Trust and Challenge

- Base: PR #128 HEAD `5e4a6a96465e9a01b6452f03c049520d6be7a885`.
- Adds exact Provider distribution name/version/installed module digest allow-list and unique Entry Point owner verification.
- Requires independently supplied approved SHA-256 fingerprint (`KEY_ID=SHA256=PATH`) for each Ed25519 public key; expected fingerprint is not derived from the key file.
- Performs fixed domain-separated Challenge signing and verifies the actual signature against the pinned key.
- Writer CLI performs trust checks before `asyncio.run(run(...))`, credential provider setup, HTTP transport, SQLite or capture.
- Missing Provider trust policy, missing public key, unknown Key ID, wrong key, malformed signature, unapproved distribution or duplicate Entry Point fails closed.
- Installed module digest is not wheel archive SHA-256 or publisher provenance. Approved wheel intake must bind those separately.
- No production Provider or key supplied or installed.
- Local pytest, py_compile and diff-check: NOT RUN in this GitHub-only session.
- Operating keys and live Writer–Consumer DB Identity remain NOT PROVEN. Overall N2-E: NOT PROVEN.
