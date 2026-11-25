# Writer CLI Signer Acceptance

| Criterion | Result | Evidence / boundary |
|---|---|---|
| External protected Provider interface | PASS | A provider must expose `get_manifest_signer()` and the signer must expose a non-empty key id and callable `sign()`. Private key handling stays external. |
| CLI Provider discovery/injection | PASS | Main discovers exactly one registered provider after explicit read-only acknowledgment and injects it into `run()`. Test factory injection is supported. |
| Missing / invalid Provider fail-closed | PASS | Tests confirm failure before credential provider, HTTP transport, SQLite store, or collection construction; signer self-check rejects non-Ed25519-length output. |
| Manifest signature generation and verification | PASS (synthetic) | CLI run with fake dependencies writes a manifest signed by a throwaway Ed25519 key; pinned public-key verification succeeds. |
| Poller validation link | PASS (synthetic) | The verified identity from the generated manifest is accepted by a read-only Poller connection. |
| Manifest format / Source-Time policy | PASS | Existing manifest schema/signing fields unchanged; no Source-Time code or 300-second contract changed. Existing PR #125 tests reused. |
| Operating signing key provisioned | NOT PROVEN | No production key was created, loaded, or distributed. |
| Live Writer–Consumer DB identity | NOT PROVEN | No operational DB or process was accessed. |
| Overall N2-E acceptance | NOT PROVEN | Requires operating-key provisioning and separately authorized live identity evidence. |
