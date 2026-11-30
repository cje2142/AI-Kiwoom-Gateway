"""AWS KMS adapters for the existing N2-E Gateway contracts."""

from .provider import (
    AwsKmsEd25519Signer,
    S3ReceiptV2Source,
    S3InventoryV2Source,
    DynamoDbReceiptV2SequenceState,
    WriterReceiptV2Adapters,
    create_writer_receipt_v2_adapters,
    AwsKmsWriterManifestProvider,
    AwsKmsTrustRegistry,
    AwsKmsReceiptTrust,
    AwsKmsInstallationReceiptIssuer,
    S3InstallationReceiptSource,
    DynamoDbInstallationState,
    WriterReceiptVerificationAdapters,
    create_writer_manifest_trust_registry,
    create_installer_receipt_issuer,
    create_writer_receipt_verification_adapters,
)

__all__ = [
    "AwsKmsEd25519Signer",
    "S3ReceiptV2Source",
    "S3InventoryV2Source",
    "DynamoDbReceiptV2SequenceState",
    "WriterReceiptV2Adapters",
    "create_writer_receipt_v2_adapters",
    "AwsKmsWriterManifestProvider",
    "AwsKmsTrustRegistry",
    "AwsKmsReceiptTrust",
    "AwsKmsInstallationReceiptIssuer",
    "S3InstallationReceiptSource",
    "DynamoDbInstallationState",
    "WriterReceiptVerificationAdapters",
    "create_writer_manifest_trust_registry",
    "create_installer_receipt_issuer",
    "create_writer_receipt_verification_adapters",
]
