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
- No live AWS API calls. Tests replace boto3 with fake KMS/S3 clients and ephemeral Ed25519 keys.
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

## Owner-run Windows validation

Run from the **Gateway repository root** in a new disposable worktree at the exact PR head. The test imports the module as `local_installer.n2e_synthetic_installer`, so the repository root must be on `PYTHONPATH`.

The script below fails immediately on any failed command and prints PASS only after both pytest invocations complete successfully. It intentionally does not delete or reuse an existing worktree.

```powershell
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$SourceRepo = 'D:\chatgpr\AI-Kiwoom-Gateway-N2E-STARTUP-VERIFY'
$Worktree = 'D:\chatgpr\AI-Kiwoom-Gateway-SYNTHETIC-INSTALLER-VERIFY-4'
$Branch = 'codex/n2e-local-synthetic-installer-20261129'
$Base = 'f1816d11399f16662f728abecc6a188fdd84ea17'

if (-not (Test-Path (Join-Path $SourceRepo '.git'))) {
    throw "SOURCE_REPOSITORY_NOT_FOUND: $SourceRepo"
}
if (Test-Path $Worktree) {
    throw "WORKTREE_ALREADY_EXISTS: $Worktree (choose a new unused path; do not delete existing worktrees)"
}

Set-Location $SourceRepo
git fetch origin $Branch
if ($LASTEXITCODE -ne 0) { throw 'GIT_FETCH_FAILED' }

$ExpectedHead = (git rev-parse "origin/$Branch").Trim()
if ($ExpectedHead -notmatch '^[0-9a-f]{40}$') {
    throw 'REMOTE_HEAD_RESOLUTION_FAILED'
}
Write-Host "EXPECTED_REMOTE_HEAD: $ExpectedHead"

git worktree add --detach $Worktree "origin/$Branch"
if ($LASTEXITCODE -ne 0) { throw 'WORKTREE_CREATE_FAILED' }

Set-Location $Worktree
$Head = (git rev-parse HEAD).Trim()
Write-Host "VALIDATING_HEAD: $Head"
if ($Head -ne $ExpectedHead) { throw "UNEXPECTED_HEAD: $Head" }

$Python = Join-Path $env:TEMP 'n2e-provider-wheel-isolated-verify\.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) { throw "ISOLATED_PYTHON_NOT_FOUND: $Python" }

$Provider = Join-Path $Worktree '10_Ops\providers\aws_kms_ed25519'
$Core = Join-Path $Worktree '04_Core\src'
$Tests = Join-Path $Provider 'tests'
$env:PYTHONPATH = "$Provider\src;$Core"
$env:PYTHONDONTWRITEBYTECODE = '1'

git diff --check "$Base..$Head"
if ($LASTEXITCODE -ne 0) { throw 'DIFF_CHECK_FAILED' }

& $Python -m py_compile `
    "$Provider\local_installer\n2e_synthetic_installer.py" `
    "$Tests\test_synthetic_installer.py"
if ($LASTEXITCODE -ne 0) { throw 'PYTHON_COMPILE_FAILED' }

& $Python -m pytest "$Tests\test_synthetic_installer.py" -q -p no:cacheprovider
if ($LASTEXITCODE -ne 0) { throw 'SYNTHETIC_INSTALLER_TESTS_FAILED' }

& $Python -m pytest "$Tests" -q -p no:cacheprovider
if ($LASTEXITCODE -ne 0) { throw 'PROVIDER_REGRESSION_TESTS_FAILED' }

Write-Host "`nSYNTHETIC_INSTALLER_VALIDATION: PASS"
Write-Host "VALIDATED_HEAD: $Head"
```

Report the actual focused and Provider-suite totals. Do not infer test totals from expected counts. If the isolated Python executable is blocked or a dependency is missing, report that separately; do not install packages into the production environment or access operational services.

## Explicit limits

- This prototype **does not install** a package and is not a production Installer.
- No `pip install`, subprocess, Entry Point loading, Wheel extraction or Provider execution.
- No authentic release signature, signed policy, dependency-lock provenance, approved source registry or independent release root is implemented. The verifier must be supplied by a trusted caller; the included fake verifier is not cryptographic.
- It does not guarantee staging-directory immutability against a privileged actor after return.
- Receipt signing and storage are local fake KMS/S3 adapters only; no read-after-write durability or immutable storage guarantee.
- It does not provision/use production keys, credentials, IAM, AWS services, production identities, Writer/Consumer/Gateway processes, operational database/WAL/SHM, REST/OAuth/TR, Collector/Scheduler, accounts or orders.
- It creates files only under the explicitly supplied temp staging root.
- The output is a preparation receipt, not proof of installation and must not be consumed by production Writer.

## Governance

- Separate branch from PR #148 exact HEAD `f1816d11399f16662f728abecc6a188fdd84ea17`.
- Does not edit or retarget PR #152 or #153.
- No `main` changes, PR merges, GitHub Actions, production installs or operational acceptance.
- Draft/Open until owner-run focused and full Provider tests pass.

`SYNTHETIC_INSTALLER: IMPORT_FIX_COMMITTED_PENDING_OWNER_VALIDATION`
) { throw 'REMOTE_HEAD_RESOLUTION_FAILED' }
Write-Host "EXPECTED_REMOTE_HEAD: $ExpectedHead"

git worktree add --detach $Worktree "origin/$Branch"
if ($LASTEXITCODE -ne 0) { throw 'WORKTREE_CREATE_FAILED' }

Set-Location $Worktree
$Head = (git rev-parse HEAD).Trim()
Write-Host "HEAD: $Head"
if ($Head -ne $ExpectedHead) { throw "UNEXPECTED_HEAD: $Head" }

$Python = Join-Path $env:TEMP 'n2e-provider-wheel-isolated-verify\\.venv\\Scripts\\python.exe'
if (-not (Test-Path $Python)) { throw "ISOLATED_PYTHON_NOT_FOUND: $Python" }

$Provider = Join-Path $Worktree '10_Ops\\providers\\aws_kms_ed25519'
$Core = Join-Path $Worktree '04_Core\\src'
$Tests = Join-Path $Provider 'tests'
$env:PYTHONPATH = "$Worktree;$Provider\\src;$Core"
$env:PYTHONDONTWRITEBYTECODE = '1'

git diff --check "$Base..$Head"
if ($LASTEXITCODE -ne 0) { throw 'DIFF_CHECK_FAILED' }

& $Python -m py_compile `
    "$Provider\\local_installer\\n2e_synthetic_installer.py" `
    "$Tests\\test_synthetic_installer.py"
if ($LASTEXITCODE -ne 0) { throw 'PYTHON_COMPILE_FAILED' }

& $Python -m pytest "$Tests\\test_synthetic_installer.py" -q -p no:cacheprovider
if ($LASTEXITCODE -ne 0) { throw 'SYNTHETIC_INSTALLER_TESTS_FAILED' }

& $Python -m pytest "$Tests" -q -p no:cacheprovider
if ($LASTEXITCODE -ne 0) { throw 'PROVIDER_REGRESSION_TESTS_FAILED' }

Write-Host "`nSYNTHETIC_INSTALLER_VALIDATION: PASS"
Write-Host "VALIDATED_HEAD: $Head"
```

Report the actual focused and Provider-suite totals. Do not infer test totals from expected counts. If the isolated Python executable is blocked or a dependency is missing, report that separately; do not install packages into the production environment or access operational services.

## Explicit limits

- This prototype **does not install** a package and is not a production Installer.
- No `pip install`, subprocess, Entry Point loading, Wheel extraction or Provider execution.
- No authentic release signature, signed policy, dependency-lock provenance, approved source registry or independent release root is implemented. The verifier must be supplied by a trusted caller; the included fake verifier is not cryptographic.
- It does not guarantee staging-directory immutability against a privileged actor after return.
- Receipt signing and storage are local fake KMS/S3 adapters only; no read-after-write durability or immutable storage guarantee.
- It does not provision/use production keys, credentials, IAM, AWS services, production identities, Writer/Consumer/Gateway processes, operational database/WAL/SHM, REST/OAuth/TR, Collector/Scheduler, accounts or orders.
- It creates files only under the explicitly supplied temp staging root.
- The output is a preparation receipt, not proof of installation and must not be consumed by production Writer.

## Governance

- Separate branch from PR #148 exact HEAD `f1816d11399f16662f728abecc6a188fdd84ea17`.
- Does not edit or retarget PR #152 or #153.
- No `main` changes, PR merges, GitHub Actions, production installs or operational acceptance.
- Draft/Open until owner-run focused and full Provider tests pass.

`SYNTHETIC_INSTALLER: IMPORT_FIX_COMMITTED_PENDING_OWNER_VALIDATION`
