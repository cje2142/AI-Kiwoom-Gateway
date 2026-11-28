# Provider Artifact Provenance — implementation boundary

## Implemented on integration branch

The existing Installation Verifier candidate has been carried forward without
recreating its typed contracts. The Writer integration now:

- Requires a deployment-owned ProviderArtifactPolicy.
- Requires a runtime-observed ProviderInstallationContext.
- Requires an authenticated read-only ProviderInstallationReceiptSource.
- Requires a separately provisioned ProviderInstallationReceiptTrust.
- Requires external monotonic ProviderInstallationState.
- Authenticates and validates the signed installation receipt before enumerating
  the Writer signer Entry Point.
- Checks the installed Entry Point owner, distribution, version and target
  against the receipt and policy before calling EntryPoint.load().
- Calls the Provider factory only after those checks pass.
- Commits the receipt sequence only after the factory and Provider interface
  have passed validation.
- Leaves the independent Writer ManifestTrustRegistry challenge check in place
  before credential, transport, SQLite or collection setup.

The Writer production-readonly CLI now has explicit typed parameters for the
installation policy, context, receipt source, receipt-signing trust and
anti-rollback state. There are no implicit environment/config trust roots or
default production adapters.

## Synthetic integration coverage

The Writer CLI test now exercises the actual load_manifest_signer_provider()
implementation with a fake Entry Point, ephemeral Ed25519 receipt key and
synthetic monotonic state. It asserts the factory is reached only after the
receipt has been authenticated, and that the receipt sequence is consumed only
after the Provider interface is accepted.

A negative integration test supplies an invalid receipt and asserts that
Entry Point discovery does not occur, state is not advanced, and no database
path is created.

## Remaining deployment boundary — NOT IMPLEMENTED / NOT PROVEN

The repository does not supply or select:

- The production Installer that hashes the original Wheel bytes before install.
- The artifact/release signature verification and approved package source.
- The actual signed Installer Receipt issuer and protected signing key.
- The immutable or append-only Receipt store and read-only runtime adapter.
- The independently provisioned Receipt signing public-key root.
- The deployment-owned runtime identity and dependency-lock digest source.
- The protected monotonic sequence storage backend.
- A concrete Writer Manifest Trust Registry deployment adapter.

The code verifies a signed receipt and binds its claims to the externally
provided runtime context. It does not make an untrusted receipt authentic, and
it does not turn an invented synthetic receipt into production provenance.

## Validation status

Remote GitHub source and exact changed-file scope were inspected. Local Windows
pytest/py_compile and diff checks have not been executed in this integration
turn. GitHub Actions were not used. No real Provider package, installer,
credential, signing key, Gateway/Consumer process, operational DB/WAL/SHM,
REST API, or capture operation was accessed.

Do not mark Provider Provenance or overall N2-E operational acceptance PASS
until owner-run synthetic tests pass at the exact integration HEAD and the
separate deployment provenance requirements are evidenced.
