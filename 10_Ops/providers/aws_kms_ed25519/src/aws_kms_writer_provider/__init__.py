"""AWS KMS adapters for the existing N2-E Gateway contracts."""

from .provider import (
    AwsKmsEd25519Signer,
    AwsKmsWriterManifestProvider,
    AwsKmsTrustRegistry,
    AwsKmsReceiptTrust,
    AwsKmsInstallationReceiptIssuer,
    S3InstallationReceiptSource,
    DynamoDbInstallationState,
    ConsumerReceiptAdapters,
    create_writer_manifest_trust_registry,
    create_installer_receipt_issuer,
    create_consumer_receipt_adapters,
)

__all__ = [
    "AwsKmsEd25519Signer",
    "AwsKmsWriterManifestProvider",
    "AwsKmsTrustRegistry",
    "AwsKmsReceiptTrust",
    "AwsKmsInstallationReceiptIssuer",
    "S3InstallationReceiptSource",
    "DynamoDbInstallationState",
    "ConsumerReceiptAdapters",
    "create_writer_manifest_trust_registry",
    "create_installer_receipt_issuer",
    "create_consumer_receipt_adapters",
]
