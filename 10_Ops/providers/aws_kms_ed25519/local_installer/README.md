# N2-E Local Synthetic Installer Prototype

Status: **local synthetic preparation prototype only**. This tool does not install or execute Python packages.

## Scope

Implements a local transaction boundary that:
1. receives an already-staged Provider Wheel;
2. checks the supplied SHA-256 against the exact source bytes;
3. calls an injected release/policy/lock approval verifier;
4. checks source/build/lock claims against the typed Receipt request;
5. copies the same bytes to a dedicated transaction directory under the current user's temp directory, verifies source and copy hashes, and atomically promotes the verified copy;
6. reuses Gateway `prepare_provider_installation()` against that final staged file for Wheel metadata / Entry Point allowlist checks, context binding, original-byte digest and Receipt v1 issuance;
7. verifies the staged file hash equals the approved source hash and the signed Receipt `wheel_sha256`;
8. writes a non-secret `preparation_manifest.json`;
9. ends in `PREPARED_NOT_INSTALLED`.

## Explicit non-goals

- No `pip install`, subprocess, Entry Point load, module import of the wheel, or Provider execution.
- No AWS API calls. Tests replace boto3 with fake KMS/S3 clients and ephemeral Ed25519 keys.
- No credential, keychain, Credential Manager or secrets access.
- No operational Writer/Consumer/Gateway process, database/WAL/SHM, REST/OAuth/TR, Collector/Scheduler, account or order access.
- No production release root, policy signer, Receipt signing root, identity authority, immutable store or anti-rollback backend is selected.
- The test approval verifier only compares a caller-supplied digest; it is not a release-signature or policy-signature verifier.

## Security boundary and limitations

- A release/policy verifier is injected and must be independently trusted by any real deployment. `FakeReleaseApprovalVerifier` is only a test double.
- Source and lock identity are compared to the injected local context, but the prototype does not authenticate the origin of those values.
- The source is re-read, hashed, copied and the staged copy re-hashed. This demonstrates exact-byte preservation in this local process, but does not protect against a privileged actor modifying the staging directory after the function returns.
- The issuer is injected. Synthetic tests use the Provider's actual Receipt issuer factory with fake boto3 clients only.
- Receipt publication in the test is fake in-memory S3; no read-after-write durability or immutable storage guarantee is established.
- The result is a preparation record, not an installation attestation. Do not pass it to a production Writer or treat it as proof of an installed package.

## Run focused tests

From the Gateway repository root with the N2-E Provider and Core source roots available on `PYTHONPATH`:

```powershell
$Provider = (Get-Location).Path + '\\10_Ops\\providers\\aws_kms_ed25519'
$Core = (Get-Location).Path + '\\04_Core\\src'
$Tests = (Get-Location).Path + '\\10_Ops\\providers\\aws_kms_ed25519\\tests'
$env:PYTHONPATH = "$Provider\\src;$Core;$Provider\\tests"
python -m pytest "$Tests\\test_synthetic_installer.py" -q
```

Use a disposable verification checkout and temp staging directory only. Do not point this prototype at Writer/Consumer installation locations.
