# Provider Artifact Provenance — implementation boundary

## Implemented contract

The isolated Provider-provenance branch introduces a typed policy, installer
attestation, verifier protocol, and fail-closed validation function.

The validation function checks, before any Entry Point is loaded:

- Exact Entry Point group, name, and target value.
- Exact canonicalized distribution name and exact installed version.
- Matching identity fields in the installer attestation.
- A lowercase 64-character SHA-256 digest.
- Non-empty source and installation identifiers.
- A positive integer policy revision (booleans are rejected).
- Successful authentication by an externally supplied verifier.

Distribution-name comparison follows the PEP 503 normalization pattern. Version
comparison is exact string equality against the deployment policy.

## Critical trust boundary

Installed Python metadata is not a wheel integrity proof. A deployment-owned
installer must verify the wheel SHA-256 before installation and issue an
authenticated attestation containing that digest, source identity, installation
identity, and policy revision. The runtime verifier must authenticate that
statement against a trust root provisioned independently of the Provider package.

The runtime code intentionally does not invent a signing root, deployment
identity, allowed package version, artifact digest, package source, or installer.
It also does not inspect private keys or production credentials.

## Integration still required

The current `load_manifest_signer_provider()` path has not yet been rewired to
require the policy, attestation, and verifier or to call
`verify_provider_entry_point_provenance()` before `EntryPoint.load()`.

This branch therefore contains the typed verification contract and synthetic
unit tests, but is not yet an enforced runtime gate. Do not treat this step as
complete until integration tests demonstrate that an invalid/missing attestation
prevents `EntryPoint.load()` and provider factory invocation.

## Validation status

Synthetic tests are authored but have not yet been executed in a local Windows
environment. No GitHub Actions were run. No live Provider package was installed
or loaded. No production credentials, signing keys, running Gateway/Consumer
processes, operational SQLite files, or capture operations were accessed.
