# AWS KMS Ed25519 Provider

Status: code candidate only. No AWS keys, resources, permissions, credentials,
or runtime operations are created or performed by this package.

## Existing Gateway contracts reused

The package registers the exact Writer entry-point group
ai_kiwoom_gateway.writer_manifest_signer_provider and returns an object with
key_id and sign(bytes) -> bytes. The existing Gateway challenge verifier,
manifest signer protocol, Receipt v1 schema, and Installer preparation
function remain authoritative; no alternate signature or Receipt format is added.

AWS KMS uses ECC_NIST_EDWARDS25519 and ED25519_SHA_512 with MessageType RAW.
The 32-byte public key is decoded from KMS GetPublicKey DER and compared against
an independently communicated SHA-256 fingerprint before a signer is returned.
Private-key bytes are never loaded into Python. AWS KMS Sign accepts RAW
messages up to 4,096 bytes. The adapter rejects larger messages rather than
switching to Ed25519 prehash mode, which would be incompatible with the Gateway's
existing pure-Ed25519 verifier. The deployed canonical Writer Manifest must be
measured and shown to remain within this limit.

## Injection adapters

- Writer Provider: AwsKmsWriterManifestProvider
- Writer Trust Registry: AwsKmsTrustRegistry
- Receipt issuer: AwsKmsInstallationReceiptIssuer
- Receipt source: S3InstallationReceiptSource
- Receipt trust in Writer startup: AwsKmsReceiptTrust
- Monotonic Receipt state in Writer startup: DynamoDbInstallationState

The Receipt issuer signs the existing canonical v1 payload with a separate KMS
key and writes the signed object to S3 with If-None-Match=* to prevent overwrite.
DynamoDB uses a conditional UpdateItem to atomically advance the sequence.
The state table must have a String partition key named state_id.

Receipt PUT uses If-None-Match=*; if the response is ambiguous, the adapter
reads the immutable object and accepts the operation only when the complete
stored envelope bytes equal the intended bytes. A conflicting existing object
fails closed. Receipt reads validate the envelope schema, canonical v1 payload,
Ed25519 signature encoding and length, and that the object-key installation ID
matches the signed payload installation_id. The Gateway verifier still performs
cryptographic signature verification and deployment-context binding.

The Writer Manifest trust registry returns a key only while status is ACTIVE
and current UTC time is in the timezone-aware, non-empty [not_before, not_after)
validity interval. The Gateway signer resolver independently enforces this
trust-record interval before challenge verification.

## Required configuration

Public identifiers and pins only; never put AWS credentials in these values.

- GW_N2E_MANIFEST_KEY_ID
- GW_N2E_MANIFEST_KMS_KEY_ARN
- GW_N2E_MANIFEST_PUBLIC_KEY_SHA256
- GW_N2E_MANIFEST_KEY_STATUS (ACTIVE, INACTIVE, or REVOKED)
- GW_N2E_MANIFEST_NOT_BEFORE
- GW_N2E_MANIFEST_NOT_AFTER
- GW_N2E_RECEIPT_KEY_ID
- GW_N2E_RECEIPT_KMS_KEY_ARN
- GW_N2E_RECEIPT_PUBLIC_KEY_SHA256
- GW_N2E_RECEIPT_KEY_STATUS (ACTIVE, INACTIVE, or REVOKED)
- GW_N2E_RECEIPT_BUCKET
- GW_N2E_RECEIPT_PREFIX (optional)
- GW_N2E_RECEIPT_STATE_TABLE

AWS credentials must come from a least-privilege workload identity through the
AWS SDK default credential chain. Do not store access keys or tokens in this
repository or in this package configuration.

## Provisioning prerequisites not performed here

1. Create two separate KMS asymmetric keys with KeySpec
   ECC_NIST_EDWARDS25519, KeyUsage SIGN_VERIFY, and signing algorithm
   ED25519_SHA_512. The Writer role may sign only with the manifest key;
   the Installer role may sign only with the Receipt key.
2. Obtain each public key, decode DER SubjectPublicKeyInfo into raw 32-byte
   Ed25519 form, calculate SHA-256, and verify each fingerprint out of band.
3. Create an S3 bucket with Block Public Access, versioning, restrictive TLS-only
   bucket policy, SSE-KMS default encryption, and approved retention/Object Lock.
4. Give Writer only kms:DescribeKey, kms:GetPublicKey and kms:Sign on the Manifest key, plus kms:DescribeKey/kms:GetPublicKey on the Receipt key, S3 GetObject for Receipt objects, and DynamoDB GetItem/UpdateItem for the sequence CAS. Give Installer kms:DescribeKey/kms:GetPublicKey/kms:Sign only on the Receipt key and S3 PutObject only on the Receipt prefix. No role receives both signing keys. The Provider checks Enabled state, SIGN_VERIFY usage, Ed25519 key spec, signing algorithm, and out-of-band public-key fingerprint. Set key status variables from the approved lifecycle record.
5. Create a DynamoDB table with String partition key state_id and point-in-time
   recovery. Restrict sequence-state reads and conditional updates to the Writer
   identity; Installer does not receive sequence-state permissions.
6. Pin the exact Provider wheel name, version, and SHA-256 in the deployment
   policy; authenticate its existing v1 Receipt before Entry Point loading.
7. Deploy the Consumer trust snapshot through its own independently trusted
   root. A public key fetched only from the Writer's KMS account is not by
   itself independent Consumer trust.


## Windows owner-run synthetic validation and Wheel build

The Provider exists only on this PR branch. First fetch this exact branch in a
separate worktree; do not run these commands in the PR #146
`AI-Kiwoom-Gateway-INSTALLER-VERIFY` worktree.

From the Gateway repository's parent directory:

```powershell
$RepoRoot = "D:\\chatgpr\\AI-Kiwoom-Gateway-AWS-KMS-VERIFY"
git fetch origin codex/n2e-aws-kms-ed25519-provider-20261129
git worktree add --detach $RepoRoot origin/codex/n2e-aws-kms-ed25519-provider-20261129
```

Then run from the new worktree:

```powershell
$RepoRoot = (Get-Location).Path
$ProviderDir = Join-Path $RepoRoot "10_Ops\\providers\\aws_kms_ed25519"
$Venv = Join-Path $env:TEMP "n2e-aws-kms-provider-venv"
py -3.12 -m venv $Venv
$Python = Join-Path $Venv "Scripts\\python.exe"

# Gateway dependency is installed as editable from this exact worktree.
& $Python -m pip install -e $RepoRoot --no-deps

# Move into the Provider project so pip resolves the optional test extra.
Push-Location $ProviderDir
try {
    & $Python -m pip install -e ".[test]"
    if ($LASTEXITCODE -ne 0) { throw "Provider test dependency installation failed" }

    & $Python -m pytest ".\\tests" -q
    if ($LASTEXITCODE -ne 0) { throw "Provider synthetic unit tests failed" }

    $WheelDir = Join-Path $env:TEMP "n2e-aws-kms-provider-wheel"
    New-Item -ItemType Directory -Force -Path $WheelDir | Out-Null
    & $Python -m pip wheel --no-deps --wheel-dir $WheelDir .
    if ($LASTEXITCODE -ne 0) { throw "Provider Wheel build failed" }

    Get-ChildItem $WheelDir -Filter "*.whl" | Get-FileHash -Algorithm SHA256
}
finally {
    Pop-Location
}
```

These tests use local fakes and do not require AWS credentials or make AWS API
calls. Do not install the produced wheel into Writer/Consumer runtime during this
validation. Record test output, exact wheel filename and SHA-256, then verify
them against the signed deployment policy/Receipt process before any use.

This package does not generate, import, export, rotate, or revoke keys; install
packages; verify release signatures or dependency-lock provenance; provision
AWS resources; change IAM; or perform production acceptance. IAM principal/role
separation is enforced by deployment-owned workload identity and IAM policies,
not inferred from the package's Python caller. The deployment must ensure that
the Writer identity cannot sign with the Receipt key and the Installer identity
cannot sign with the Manifest key. Those remain
separate, explicitly authorized deployment steps.
