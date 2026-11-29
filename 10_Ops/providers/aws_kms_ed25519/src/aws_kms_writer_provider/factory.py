"""Zero-argument Entry Point factory for the Writer signer Provider."""

from __future__ import annotations

import os
import boto3

from .provider import AwsKmsWriterManifestProvider


def create_provider() -> AwsKmsWriterManifestProvider:
    """Use the AWS SDK workload credential chain; never load static credentials."""
    key_id = os.environ["GW_N2E_MANIFEST_KEY_ID"].strip()
    key_arn = os.environ["GW_N2E_MANIFEST_KMS_KEY_ARN"].strip()
    fingerprint = os.environ["GW_N2E_MANIFEST_PUBLIC_KEY_SHA256"].strip().lower()
    return AwsKmsWriterManifestProvider(
        kms_client=boto3.client("kms"),
        logical_key_id=key_id,
        kms_key_id=key_arn,
        expected_public_key_sha256=fingerprint,
    )
