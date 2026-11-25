# N2-E Writer CLI Signer Wiring

## Basis

- PR #125 HEAD: `68fa9da19fbc068b7187f405f563de61017c5c83`.
- Main SHA checked before work: `69d64c5fbb0e1043c42a9cee2b4d873b720350a3`.
- Existing `54 PASS / 1 SKIP` result reused; it was not rerun.

## Change

Writer signing now uses the `ManifestSignerProvider` interface in `manifest_signing.py`. The CLI discovers exactly one external provider registered under `ai_kiwoom_gateway.writer_manifest_signer_provider`, constructs it only after the explicit read-only acknowledgment, obtains and self-checks a signer, and injects the provider into `run()`. Missing, ambiguous, malformed, or non-Ed25519-length signers fail closed before credential-provider creation, transport/store creation, or collection. Tests can inject an ephemeral provider factory directly.

When both DB and manifest paths are explicitly supplied, the CLI uses those paths without creating the default `runtime_data` run directory. This permits the fully mocked CLI test to use only its temporary synthetic DB and manifest.

## Changed files

- `04_Core/src/ai_kiwoom_gateway/capture/manifest_signing.py`
- `09_Validation/tools/capture_market_snapshot_production_readonly.py`
- `08_Tests/unit/consumer/test_writer_manifest_cli_signer.py`
- `artifacts/n2e_writer_cli_signer_20261126/{summary.md,commands.txt,test_results.txt,acceptance_matrix.md}`

## Evidence boundary

The CLI execution test replaces Kiwoom credentials, HTTP transport, issuer, collector, and storage writer with synthetic fakes; it writes only a temporary SQLite database and manifest. The signed synthetic manifest verifies and its identity is accepted by the read-only Poller. No production capture, operating key, credential, live DB, Gateway process, or server was used.

Operating signing-key provisioning and live Writer–Consumer database identity remain **NOT PROVEN**. Overall N2-E acceptance remains **NOT PROVEN**.
