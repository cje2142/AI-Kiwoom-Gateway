"""AWS KMS Ed25519 and S3/DynamoDB adapters for the existing N2-E interfaces.

No key, AWS resource, IAM policy, credential, trust root, or runtime state is
created here. AWS credentials are resolved only by the AWS SDK default chain.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from dataclasses import dataclass
from decimal import Decimal
from datetime import datetime, timezone
from typing import Any, Callable

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from ai_kiwoom_gateway.capture.manifest_signing import ManifestTrustRecord
from ai_kiwoom_gateway.capture.provider_provenance import (
    ProviderInstallationReceipt,
    canonical_installation_receipt_payload,
)

_KEY_SPEC = "ECC_NIST_EDWARDS25519"
_SIGN_ALGORITHM = "ED25519_SHA_512"
_MAX_RAW_MESSAGE_BYTES = 4096
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class AwsKmsProviderError(RuntimeError):
    """AWS KMS signer or deployment Receipt adapter failed closed."""


def _public_key(kms: Any, key_arn: str, fingerprint: str) -> bytes:
    if not isinstance(fingerprint, str) or not _SHA256.fullmatch(fingerprint):
        raise AwsKmsProviderError("out-of-band Ed25519 public-key fingerprint is required")
    try:
        metadata = kms.describe_key(KeyId=key_arn).get("KeyMetadata", {})
        if (
            metadata.get("KeySpec") != _KEY_SPEC
            or metadata.get("KeyUsage") != "SIGN_VERIFY"
            or metadata.get("KeyState") != "Enabled"
        ):
            raise AwsKmsProviderError("KMS key must be enabled ECC_NIST_EDWARDS25519 SIGN_VERIFY")
        result = kms.get_public_key(KeyId=key_arn)
        if result.get("KeySpec") != _KEY_SPEC or _SIGN_ALGORITHM not in result.get("SigningAlgorithms", []):
            raise AwsKmsProviderError("KMS key is not configured for Ed25519 signing")
        der = result.get("PublicKey")
        if not isinstance(der, (bytes, bytearray)):
            raise AwsKmsProviderError("KMS returned no public key")
        key = serialization.load_der_public_key(bytes(der))
        if not isinstance(key, Ed25519PublicKey):
            raise AwsKmsProviderError("KMS public key is not Ed25519")
        raw = key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        if hashlib.sha256(raw).hexdigest() != fingerprint:
            raise AwsKmsProviderError("KMS public-key fingerprint mismatch")
        return raw
    except AwsKmsProviderError:
        raise
    except Exception as exc:
        raise AwsKmsProviderError("KMS public-key verification failed") from exc


@dataclass(frozen=True, slots=True)
class AwsKmsEd25519Signer:
    """ManifestSigner-compatible object; private-key bytes never enter Python."""

    kms: Any
    key_id: str
    key_arn: str

    def sign(self, payload: bytes) -> bytes:
        if not isinstance(payload, bytes):
            raise TypeError("Ed25519 payload must be bytes")
        if not payload or len(payload) > _MAX_RAW_MESSAGE_BYTES:
            raise AwsKmsProviderError("AWS KMS Ed25519 RAW message must be 1..4096 bytes")
        try:
            result = self.kms.sign(
                KeyId=self.key_arn,
                Message=payload,
                MessageType="RAW",
                SigningAlgorithm=_SIGN_ALGORITHM,
            )
            signature = result.get("Signature")
        except Exception as exc:
            raise AwsKmsProviderError("KMS Ed25519 signing failed") from exc
        if not isinstance(signature, (bytes, bytearray)) or len(signature) != 64:
            raise AwsKmsProviderError("KMS returned an invalid Ed25519 signature")
        return bytes(signature)


class AwsKmsWriterManifestProvider:
    """Existing Writer Entry Point contract backed by a pinned KMS key."""

    def __init__(self, *, kms_client: Any, logical_key_id: str, kms_key_id: str,
                 expected_public_key_sha256: str) -> None:
        if not isinstance(logical_key_id, str) or not _ID.fullmatch(logical_key_id):
            raise ValueError("logical Writer key ID is invalid")
        if not isinstance(kms_key_id, str) or not kms_key_id.strip():
            raise ValueError("Writer manifest KMS key ARN/ID is required")
        if not isinstance(expected_public_key_sha256, str) or not _SHA256.fullmatch(
            expected_public_key_sha256
        ):
            raise ValueError("Writer manifest public-key fingerprint is invalid")
        self._kms = kms_client
        self._logical_id = logical_key_id
        self._key_arn = kms_key_id
        self._fingerprint = expected_public_key_sha256

    def get_manifest_signer(self) -> AwsKmsEd25519Signer:
        _public_key(self._kms, self._key_arn, self._fingerprint)
        return AwsKmsEd25519Signer(self._kms, self._logical_id, self._key_arn)


class AwsKmsTrustRegistry:
    """Read-only Writer trust registry backed by an out-of-band public-key pin."""

    def __init__(self, *, kms_client: Any, logical_key_id: str, kms_key_id: str,
                 fingerprint: str, not_before: datetime, not_after: datetime,
                 status: str, clock: Any = None) -> None:
        if not isinstance(logical_key_id, str) or not _ID.fullmatch(logical_key_id):
            raise ValueError("Writer manifest key ID is invalid")
        if not isinstance(kms_key_id, str) or not kms_key_id.strip():
            raise ValueError("Writer manifest KMS key ARN/ID is required")
        if not isinstance(fingerprint, str) or not _SHA256.fullmatch(fingerprint):
            raise ValueError("Writer manifest public-key fingerprint is invalid")
        if status not in {"ACTIVE", "INACTIVE", "REVOKED"}:
            raise ValueError("Writer manifest key status is invalid")
        if not isinstance(not_before, datetime) or not isinstance(not_after, datetime):
            raise ValueError("Writer manifest key validity bounds must be datetimes")
        if (not_before.tzinfo is None or not_after.tzinfo is None
                or not_before.utcoffset() is None or not_after.utcoffset() is None):
            raise ValueError("Writer manifest key validity bounds must be timezone-aware")
        if not_before.astimezone(timezone.utc) >= not_after.astimezone(timezone.utc):
            raise ValueError("Writer manifest key validity window is invalid")
        self._kms, self._id, self._arn = kms_client, logical_key_id, kms_key_id
        self._fingerprint, self._before, self._after = fingerprint, not_before, not_after
        self._status = status
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def get_record(self, key_id: str) -> ManifestTrustRecord | None:
        if key_id != self._id or self._status != "ACTIVE":
            return None
        now = self._clock()
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
            raise AwsKmsProviderError("Writer trust clock must return a timezone-aware datetime")
        now = now.astimezone(timezone.utc)
        before = self._before.astimezone(timezone.utc)
        after = self._after.astimezone(timezone.utc)
        if now < before or now >= after:
            return None
        return ManifestTrustRecord(
            key_id=self._id,
            algorithm="Ed25519",
            public_key=_public_key(self._kms, self._arn, self._fingerprint),
            status=self._status,
            not_before=self._before,
            not_after=self._after,
        )


class AwsKmsReceiptTrust:
    """Out-of-band pinned public key for validating installation Receipts."""

    def __init__(self, *, kms_client: Any, key_id: str, kms_key_id: str,
                 fingerprint: str, status: str) -> None:
        if not isinstance(key_id, str) or not _ID.fullmatch(key_id):
            raise ValueError("Receipt key ID is invalid")
        if not isinstance(kms_key_id, str) or not kms_key_id.strip():
            raise ValueError("Receipt KMS key ARN/ID is required")
        if not isinstance(fingerprint, str) or not _SHA256.fullmatch(fingerprint):
            raise ValueError("Receipt public-key fingerprint is invalid")
        if status not in {"ACTIVE", "INACTIVE", "REVOKED"}:
            raise ValueError("Receipt key status is invalid")
        self._kms, self._id, self._arn = kms_client, key_id, kms_key_id
        self._fingerprint, self._status = fingerprint, status

    def get_public_key(self, key_id: str, purpose: str | None = None) -> bytes | None:
        if key_id != self._id or self._status != "ACTIVE":
            return None
        if purpose is not None and purpose != "INSTALLATION_RECEIPT":
            return None
        return _public_key(self._kms, self._arn, self._fingerprint)


class AwsKmsInstallationReceiptIssuer:
    """Sign the existing v1 Receipt payload and publish it once to S3."""

    def __init__(self, *, kms_client: Any, s3_client: Any, kms_key_id: str,
                 logical_key_id: str, fingerprint: str, bucket: str, prefix: str,
                 status: str) -> None:
        if status != "ACTIVE":
            raise AwsKmsProviderError("Receipt signing is disabled unless the key status is ACTIVE")
        if not isinstance(logical_key_id, str) or not _ID.fullmatch(logical_key_id):
            raise ValueError("Receipt signing key ID is invalid")
        if not isinstance(kms_key_id, str) or not kms_key_id.strip():
            raise ValueError("Receipt signing KMS key ARN/ID is required")
        if not isinstance(fingerprint, str) or not _SHA256.fullmatch(fingerprint):
            raise ValueError("Receipt signing public-key fingerprint is invalid")
        if not isinstance(bucket, str) or not bucket.strip():
            raise ValueError("Receipt S3 bucket is required")
        if not isinstance(prefix, str):
            raise ValueError("Receipt S3 prefix must be a string")
        self._kms, self._s3, self._arn = kms_client, s3_client, kms_key_id
        self._id, self._fingerprint = logical_key_id, fingerprint
        self._bucket, self._prefix = bucket.strip(), prefix.strip("/")

    def issue(self, payload: dict[str, object]) -> ProviderInstallationReceipt:
        canonical = canonical_installation_receipt_payload(payload)
        if not canonical or len(canonical) > _MAX_RAW_MESSAGE_BYTES:
            raise AwsKmsProviderError("AWS KMS Receipt payload must be 1..4096 canonical bytes")
        _public_key(self._kms, self._arn, self._fingerprint)
        installation_id = str(payload["installation_id"])
        if not _ID.fullmatch(installation_id or ""):
            raise AwsKmsProviderError("Receipt installation ID is invalid")
        try:
            signed = self._kms.sign(
                KeyId=self._arn, Message=canonical, MessageType="RAW",
                SigningAlgorithm=_SIGN_ALGORITHM,
            )
            signature = signed.get("Signature")
            if not isinstance(signature, (bytes, bytearray)) or len(signature) != 64:
                raise AwsKmsProviderError("KMS returned an invalid Receipt signature")
            receipt = ProviderInstallationReceipt(
                payload=payload,
                signature_algorithm="Ed25519",
                signing_key_id=self._id,
                signature=base64.b64encode(bytes(signature)).decode("ascii"),
            )
            key = f"{self._prefix}/{installation_id}.json" if self._prefix else f"{installation_id}.json"
            body = json.dumps({
                "payload": receipt.payload,
                "signature_algorithm": receipt.signature_algorithm,
                "signing_key_id": receipt.signing_key_id,
                "signature": receipt.signature,
            }, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
            try:
                self._s3.put_object(
                    Bucket=self._bucket, Key=key, Body=body, ContentType="application/json",
                    ServerSideEncryption="aws:kms", IfNoneMatch="*",
                )
            except Exception as put_error:
                # A timeout may occur after S3 committed the conditional PUT. Read
                # the immutable key and accept only byte-identical envelope content.
                try:
                    existing = self._s3.get_object(Bucket=self._bucket, Key=key)
                    existing_body = existing["Body"].read()
                except Exception:
                    raise put_error
                if not isinstance(existing_body, (bytes, bytearray)) or bytes(existing_body) != body:
                    raise AwsKmsProviderError(
                        "installation Receipt key already exists with different content"
                    ) from put_error
            return receipt
        except AwsKmsProviderError:
            raise
        except Exception as exc:
            raise AwsKmsProviderError("signed Receipt was not durably published") from exc


class S3ReceiptV2Source:
    """Read-only immutable Receipt v2 object source; exact body digest is checked by verifier."""

    def __init__(self, *, s3_client: Any, bucket: str, prefix: str) -> None:
        if not isinstance(bucket, str) or not bucket.strip() or not isinstance(prefix, str):
            raise ValueError("Receipt v2 bucket and prefix are required")
        self._s3, self._bucket, self._prefix = s3_client, bucket.strip(), prefix.strip("/")

    def read_receipt_v2(self, installation_id: str) -> bytes:
        if not _ID.fullmatch(installation_id or ""):
            raise AwsKmsProviderError("Receipt v2 installation ID is invalid")
        key = f"{self._prefix}/{installation_id}.json" if self._prefix else f"{installation_id}.json"
        try:
            body = self._s3.get_object(Bucket=self._bucket, Key=key)["Body"].read()
            if not isinstance(body, (bytes, bytearray)) or not body:
                raise ValueError("Receipt v2 body is empty")
            return bytes(body)
        except Exception as exc:
            raise AwsKmsProviderError("immutable Receipt v2 is unavailable") from exc


class S3InventoryV2Source:
    """Read-only Inventory source that verifies the requested canonical digest."""

    def __init__(self, *, s3_client: Any, bucket: str, prefix: str) -> None:
        if not isinstance(bucket, str) or not bucket.strip() or not isinstance(prefix, str):
            raise ValueError("Inventory bucket and prefix are required")
        self._s3, self._bucket, self._prefix = s3_client, bucket.strip(), prefix.strip("/")

    def read_inventory(self, manifest_ref: str, expected_sha256: str) -> bytes:
        if not isinstance(manifest_ref, str) or not manifest_ref or not _SHA256.fullmatch(expected_sha256 or ""):
            raise AwsKmsProviderError("Inventory reference or digest is invalid")
        parts = manifest_ref.split("/")
        if (
            manifest_ref.startswith("/")
            or "\\" in manifest_ref
            or any(part in {"", ".", ".."} for part in parts)
            or any(ord(char) < 32 for char in manifest_ref)
            or len(manifest_ref) > 1024
        ):
            raise AwsKmsProviderError("Inventory reference is not a safe object key")
        key = "/".join(part for part in (self._prefix, manifest_ref) if part)
        try:
            body = self._s3.get_object(Bucket=self._bucket, Key=key)["Body"].read()
            if not isinstance(body, (bytes, bytearray)) or not body:
                raise ValueError("Inventory object is empty")
            return bytes(body)
        except Exception as exc:
            raise AwsKmsProviderError("authenticated Inventory object is unavailable") from exc


class S3TrustBundleSource:
    """Read-only immutable Trust Bundle source addressed by root and sequence."""

    def __init__(self, *, s3_client: Any, bucket: str, prefix: str) -> None:
        if not isinstance(bucket, str) or not bucket.strip() or not isinstance(prefix, str):
            raise ValueError("Trust Bundle bucket and prefix are required")
        self._s3, self._bucket, self._prefix = s3_client, bucket.strip(), prefix.strip("/")

    def read_trust_bundle(self, root_id: str, sequence: int) -> bytes:
        if not _ID.fullmatch(root_id or "") or isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
            raise AwsKmsProviderError("Trust Bundle root or sequence is invalid")
        key = "/".join(part for part in (self._prefix, root_id, f"{sequence}.json") if part)
        try:
            body = self._s3.get_object(Bucket=self._bucket, Key=key)["Body"].read()
            if not isinstance(body, (bytes, bytearray)) or not body:
                raise ValueError("Trust Bundle object is empty")
            return bytes(body)
        except Exception as exc:
            raise AwsKmsProviderError("immutable Trust Bundle is unavailable") from exc


class S3ReleaseApprovalSource:
    """Read-only content-addressed Release Approval source."""

    def __init__(self, *, s3_client: Any, bucket: str, prefix: str) -> None:
        if not isinstance(bucket, str) or not bucket.strip() or not isinstance(prefix, str):
            raise ValueError("RAS bucket and prefix are required")
        self._s3, self._bucket, self._prefix = s3_client, bucket.strip(), prefix.strip("/")

    def read_release_approval(self, ras_sha256: str) -> bytes:
        if not _SHA256.fullmatch(ras_sha256 or ""):
            raise AwsKmsProviderError("RAS object digest is invalid")
        key = "/".join(part for part in (self._prefix, f"{ras_sha256}.json") if part)
        try:
            body = self._s3.get_object(Bucket=self._bucket, Key=key)["Body"].read()
            if not isinstance(body, (bytes, bytearray)) or not body:
                raise ValueError("RAS object is empty")
            return bytes(body)
        except Exception as exc:
            raise AwsKmsProviderError("immutable Release Approval is unavailable") from exc


class DynamoDbReceiptV2SequenceState:
    """Atomic three-scope high-water marks plus globally unique Receipt identity.

    Uses a distinct item for Trust Bundle root, release channel/package,
    installation/target, and receipt_id. All writes are one DynamoDB transaction.
    """

    def __init__(self, *, client: Any, table_name: str) -> None:
        if not isinstance(table_name, str) or not table_name.strip():
            raise ValueError("Receipt v2 sequence table name is required")
        self._client = client
        self._table_name = table_name.strip()

    def get_trust_bundle_checkpoint(self, root_id: str) -> tuple[int, str | None]:
        if not _ID.fullmatch(root_id or ""):
            raise AwsKmsProviderError("Trust Bundle root ID is invalid")
        try:
            response = self._client.get_item(
                TableName=self._table_name,
                Key={"state_id": {"S": f"v2#trust#{root_id}"}},
                ConsistentRead=True,
            )
            item = response.get("Item") or {}
            if not item:
                return 0, None
            sequence_text = item.get("sequence", {}).get("N")
            digest = item.get("sha256", {}).get("S")
            if sequence_text is None or not isinstance(digest, str) or not _SHA256.fullmatch(digest):
                raise AwsKmsProviderError("Trust Bundle sequence checkpoint is malformed")
            sequence = int(sequence_text)
            if sequence < 1:
                raise AwsKmsProviderError("Trust Bundle sequence checkpoint is invalid")
            return sequence, digest
        except AwsKmsProviderError:
            raise
        except Exception as exc:
            raise AwsKmsProviderError("Trust Bundle sequence checkpoint read failed") from exc

    def accept_verified(
        self, *, root_id: str, trust_bundle_sequence: int, trust_bundle_sha256: str,
        release_scope: str, release_sequence: int, release_approval_sha256: str,
        install_scope: str, install_sequence: int, receipt_id: str, receipt_sha256: str,
    ) -> bool:
        values = (trust_bundle_sequence, release_sequence, install_sequence)
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 1 for value in values):
            raise AwsKmsProviderError("Receipt v2 sequences must be positive integers")
        if not all(isinstance(value, str) and value.strip() for value in (
            root_id, release_scope, install_scope, receipt_id
        )):
            raise AwsKmsProviderError("Receipt v2 sequence scopes are required")
        if any(not _ID.fullmatch(value) for value in (root_id, receipt_id)):
            raise AwsKmsProviderError("Receipt v2 root or receipt ID is invalid")
        digests = (trust_bundle_sha256, release_approval_sha256, receipt_sha256)
        if any(not _SHA256.fullmatch(value or "") for value in digests):
            raise AwsKmsProviderError("Receipt v2 evidence digest is invalid")

        scope_values = (
            (f"v2#trust#{root_id}", trust_bundle_sequence, trust_bundle_sha256),
            (
                f"v2#release#{hashlib.sha256(release_scope.encode('utf-8')).hexdigest()}",
                release_sequence, release_approval_sha256,
            ),
            (
                f"v2#install#{hashlib.sha256(install_scope.encode('utf-8')).hexdigest()}",
                install_sequence, receipt_sha256,
            ),
        )
        transact_items = []
        for state_id, sequence, digest in scope_values:
            transact_items.append({
                "Put": {
                    "TableName": self._table_name,
                    "Item": {
                        "state_id": {"S": state_id},
                        "sequence": {"N": str(sequence)},
                        "sha256": {"S": digest},
                    },
                    "ConditionExpression": (
                        "attribute_not_exists(#sequence) OR #sequence < :sequence "
                        "OR (#sequence = :sequence AND #digest = :digest)"
                    ),
                    "ExpressionAttributeNames": {"#sequence": "sequence", "#digest": "sha256"},
                    "ExpressionAttributeValues": {
                        ":sequence": {"N": str(sequence)}, ":digest": {"S": digest},
                    },
                }
            })
        transact_items.append({
            "Put": {
                "TableName": self._table_name,
                "Item": {
                    "state_id": {"S": f"v2#receipt#{receipt_id}"},
                    "sha256": {"S": receipt_sha256},
                },
                "ConditionExpression": "attribute_not_exists(#digest) OR #digest = :digest",
                "ExpressionAttributeNames": {"#digest": "sha256"},
                "ExpressionAttributeValues": {":digest": {"S": receipt_sha256}},
            }
        })
        try:
            self._client.transact_write_items(TransactItems=transact_items)
            return True
        except Exception as exc:
            response = getattr(exc, "response", {})
            error = response.get("Error", {}).get("Code")
            if error == "ConditionalCheckFailedException":
                return False
            if error == "TransactionCanceledException":
                reasons = response.get("CancellationReasons") or []
                codes = [item.get("Code") for item in reasons if item]
                if codes and all(code in {"None", "ConditionalCheckFailed"} for code in codes):
                    return False
            raise AwsKmsProviderError("Receipt v2 atomic sequence transaction failed") from exc



class S3InstallationReceiptSource:
    """Read-only source for the immutable S3 Receipt objects."""

    def __init__(self, *, s3_client: Any, bucket: str, prefix: str) -> None:
        self._s3, self._bucket, self._prefix = s3_client, bucket, prefix.strip("/")

    def read_receipt(self, installation_id: str) -> ProviderInstallationReceipt:
        if not _ID.fullmatch(installation_id or ""):
            raise AwsKmsProviderError("Receipt installation ID is invalid")
        key = f"{self._prefix}/{installation_id}.json" if self._prefix else f"{installation_id}.json"
        try:
            response = self._s3.get_object(Bucket=self._bucket, Key=key)
            raw_body = response["Body"].read()
            if not isinstance(raw_body, (bytes, bytearray)) or not raw_body:
                raise ValueError("Receipt object body is empty or invalid")
            value = json.loads(bytes(raw_body))
            if not isinstance(value, dict) or set(value) != {
                "payload", "signature_algorithm", "signing_key_id", "signature"
            }:
                raise ValueError("Receipt object envelope fields are invalid")
            payload = value["payload"]
            if not isinstance(payload, dict):
                raise ValueError("Receipt object payload is invalid")
            canonical_installation_receipt_payload(payload)
            if payload.get("installation_id") != installation_id:
                raise ValueError("Receipt object key does not match installation identity")
            if value["signature_algorithm"] != "Ed25519":
                raise ValueError("Receipt signature algorithm is invalid")
            if not isinstance(value["signing_key_id"], str) or not _ID.fullmatch(value["signing_key_id"]):
                raise ValueError("Receipt signing key ID is invalid")
            if not isinstance(value["signature"], str):
                raise ValueError("Receipt signature encoding is invalid")
            try:
                decoded_signature = base64.b64decode(value["signature"], validate=True)
            except Exception as exc:
                raise ValueError("Receipt signature encoding is invalid") from exc
            if len(decoded_signature) != 64:
                raise ValueError("Receipt signature length is invalid")
            return ProviderInstallationReceipt(
                payload=payload, signature_algorithm=value["signature_algorithm"],
                signing_key_id=value["signing_key_id"], signature=value["signature"],
            )
        except Exception as exc:
            raise AwsKmsProviderError("authenticated installation Receipt is unavailable") from exc


class DynamoDbInstallationState:
    """Atomic monotonic Receipt sequence; table partition key is state_id (String)."""

    def __init__(self, *, table: Any) -> None:
        self._table = table

    @staticmethod
    def _state_id(issuer: str, deployment: str) -> str:
        if not _ID.fullmatch(issuer or "") or not _ID.fullmatch(deployment or ""):
            raise AwsKmsProviderError("Receipt issuer/deployment identity is invalid")
        return f"{issuer}#{deployment}"

    def highest_sequence(self, issuer_id: str, deployment_id: str) -> int:
        try:
            item = self._table.get_item(
                Key={"state_id": self._state_id(issuer_id, deployment_id)},
                ConsistentRead=True,
            ).get("Item") or {}
            value = item.get("highest_sequence", 0)
            if isinstance(value, bool) or not isinstance(value, (int, Decimal)) or value < 0:
                raise AwsKmsProviderError("DynamoDB sequence state is malformed")
            integer_value = int(value)
            if value != integer_value:
                raise AwsKmsProviderError("DynamoDB sequence state is not integral")
            return integer_value
        except AwsKmsProviderError:
            raise
        except Exception as exc:
            raise AwsKmsProviderError("DynamoDB sequence read failed") from exc

    def accept_if_newer(self, issuer_id: str, deployment_id: str,
                        sequence: int, receipt_id: str) -> bool:
        if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
            raise AwsKmsProviderError("Receipt sequence must be positive")
        if not _ID.fullmatch(receipt_id or ""):
            raise AwsKmsProviderError("Receipt ID is invalid")
        try:
            self._table.update_item(
                Key={"state_id": self._state_id(issuer_id, deployment_id)},
                UpdateExpression="SET highest_sequence = :sequence, receipt_id = :receipt_id",
                ConditionExpression="attribute_not_exists(highest_sequence) OR highest_sequence < :sequence",
                ExpressionAttributeValues={":sequence": sequence, ":receipt_id": receipt_id},
            )
            return True
        except Exception as exc:
            code = getattr(exc, "response", {}).get("Error", {}).get("Code")
            if code == "ConditionalCheckFailedException":
                return False
            raise AwsKmsProviderError("DynamoDB sequence compare-and-set failed") from exc


def _utc_env(name: str) -> datetime:
    value = datetime.fromisoformat(os.environ[name].strip().replace("Z", "+00:00"))
    if value.tzinfo is None or value.utcoffset() is None:
        raise RuntimeError(f"{name} must be timezone-aware")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class WriterReceiptVerificationAdapters:
    receipt_source: S3InstallationReceiptSource
    receipt_trust: AwsKmsReceiptTrust
    installation_state: DynamoDbInstallationState


@dataclass(frozen=True, slots=True)
class WriterReceiptV2Adapters:
    receipt_source: S3ReceiptV2Source
    inventory_source: S3InventoryV2Source
    sequence_state: DynamoDbReceiptV2SequenceState
    trust_bundle_verifier: Any
    ras_verifier: Any


def create_writer_receipt_v2_adapters(
    *,
    trust_root_id: str,
    trust_root_key_id: str,
    trust_root_public_key: bytes,
    trust_root_public_key_sha256: str,
    trust_bundle_public_key_decoder: Callable[[str], bytes],
) -> WriterReceiptV2Adapters:
    """Compose concrete Trust Bundle/RAS verifiers and read-only v2 sources.

    Root key material and its fingerprint must be supplied out-of-band by the
    deployment owner. Public-key encoding inside Trust Bundle records is decoded
    only by the explicitly supplied decoder; this factory does not guess it.
    """
    from ai_kiwoom_gateway.capture.provider_receipt_v2 import (
        SignedReleaseApprovalVerifier,
        SignedTrustBundleVerifier,
    )
    import boto3

    s3 = boto3.client("s3")
    dynamodb = boto3.client("dynamodb")
    state = DynamoDbReceiptV2SequenceState(
        client=dynamodb,
        table_name=os.environ["GW_N2E_RECEIPT_V2_STATE_TABLE"].strip(),
    )
    trust_source = S3TrustBundleSource(
        s3_client=s3,
        bucket=os.environ["GW_N2E_TRUST_BUNDLE_BUCKET"].strip(),
        prefix=os.environ.get("GW_N2E_TRUST_BUNDLE_PREFIX", "trust-bundles"),
    )
    ras_source = S3ReleaseApprovalSource(
        s3_client=s3,
        bucket=os.environ["GW_N2E_RELEASE_APPROVAL_BUCKET"].strip(),
        prefix=os.environ.get("GW_N2E_RELEASE_APPROVAL_PREFIX", "release-approvals"),
    )
    trust_verifier = SignedTrustBundleVerifier(
        source=trust_source,
        state=state,
        root_id=trust_root_id,
        root_key_id=trust_root_key_id,
        root_public_key=trust_root_public_key,
        root_public_key_sha256=trust_root_public_key_sha256,
        public_key_decoder=trust_bundle_public_key_decoder,
    )
    ras_verifier = SignedReleaseApprovalVerifier(source=ras_source)
    return WriterReceiptV2Adapters(
        receipt_source=S3ReceiptV2Source(
            s3_client=s3,
            bucket=os.environ["GW_N2E_RECEIPT_V2_BUCKET"].strip(),
            prefix=os.environ.get("GW_N2E_RECEIPT_V2_PREFIX", "provider-installation-receipts-v2"),
        ),
        inventory_source=S3InventoryV2Source(
            s3_client=s3,
            bucket=os.environ["GW_N2E_INVENTORY_V2_BUCKET"].strip(),
            prefix=os.environ.get("GW_N2E_INVENTORY_V2_PREFIX", "installed-inventories"),
        ),
        sequence_state=state,
        trust_bundle_verifier=trust_verifier,
        ras_verifier=ras_verifier,
    )



def create_writer_manifest_trust_registry() -> AwsKmsTrustRegistry:
    """Construct only the Writer trust lookup; requires KMS GetPublicKey, not Sign."""
    import boto3

    return AwsKmsTrustRegistry(
        kms_client=boto3.client("kms"),
        logical_key_id=os.environ["GW_N2E_MANIFEST_KEY_ID"].strip(),
        kms_key_id=os.environ["GW_N2E_MANIFEST_KMS_KEY_ARN"].strip(),
        fingerprint=os.environ["GW_N2E_MANIFEST_PUBLIC_KEY_SHA256"].strip().lower(),
        not_before=_utc_env("GW_N2E_MANIFEST_NOT_BEFORE"),
        not_after=_utc_env("GW_N2E_MANIFEST_NOT_AFTER"),
        status=os.environ["GW_N2E_MANIFEST_KEY_STATUS"].strip().upper(),
    )


def create_installer_receipt_issuer() -> AwsKmsInstallationReceiptIssuer:
    """Construct only the Installer Receipt issuer; it cannot sign Writer manifests."""
    import boto3

    return AwsKmsInstallationReceiptIssuer(
        kms_client=boto3.client("kms"),
        s3_client=boto3.client("s3"),
        kms_key_id=os.environ["GW_N2E_RECEIPT_KMS_KEY_ARN"].strip(),
        logical_key_id=os.environ["GW_N2E_RECEIPT_KEY_ID"].strip(),
        fingerprint=os.environ["GW_N2E_RECEIPT_PUBLIC_KEY_SHA256"].strip().lower(),
        bucket=os.environ["GW_N2E_RECEIPT_BUCKET"].strip(),
        prefix=os.environ.get("GW_N2E_RECEIPT_PREFIX", "provider-installation-receipts"),
        status=os.environ["GW_N2E_RECEIPT_KEY_STATUS"].strip().upper(),
    )


def create_writer_receipt_verification_adapters() -> WriterReceiptVerificationAdapters:
    """Construct Writer-side Receipt read/verify/CAS adapters; no Receipt-signing capability."""
    import boto3

    kms = boto3.client("kms")
    s3 = boto3.client("s3")
    return WriterReceiptVerificationAdapters(
        receipt_source=S3InstallationReceiptSource(
            s3_client=s3,
            bucket=os.environ["GW_N2E_RECEIPT_BUCKET"].strip(),
            prefix=os.environ.get("GW_N2E_RECEIPT_PREFIX", "provider-installation-receipts"),
        ),
        receipt_trust=AwsKmsReceiptTrust(
            kms_client=kms,
            key_id=os.environ["GW_N2E_RECEIPT_KEY_ID"].strip(),
            kms_key_id=os.environ["GW_N2E_RECEIPT_KMS_KEY_ARN"].strip(),
            fingerprint=os.environ["GW_N2E_RECEIPT_PUBLIC_KEY_SHA256"].strip().lower(),
            status=os.environ["GW_N2E_RECEIPT_KEY_STATUS"].strip().upper(),
        ),
        installation_state=DynamoDbInstallationState(
            table=boto3.resource("dynamodb").Table(
                os.environ["GW_N2E_RECEIPT_STATE_TABLE"].strip()
            )
        ),
    )


@dataclass(frozen=True, slots=True)
class WriterComposition:
    """Explicit Writer-side dependency bundle; construction does not start a runtime."""

    manifest_signer_provider_factory: Any
    manifest_trust_registry: AwsKmsTrustRegistry
    receipt_adapters: WriterReceiptVerificationAdapters | None
    receipt_v2_adapters: WriterReceiptV2Adapters | None = None

    def load_manifest_signer_provider_v2(
        self, *, provider_policy: Any, installation_id: str, target_id: str,
        install_root: str, deployment_id: str, environment_id: str,
        expected_target: Any, expected_install_root_id: str,
        expected_inventory_target: Any, trust_root_id: str,
        filesystem_root_binding: Any,
    ):
        from ai_kiwoom_gateway.capture.manifest_signing import load_manifest_signer_provider
        from ai_kiwoom_gateway.capture.provider_receipt_v2 import (
            load_receipt_v2, verify_receipt_v2,
        )
        from ai_kiwoom_gateway.capture.windows_security import (
            AuthenticatedWindowsRootBinding,
            identity_matches,
            verify_windows_install_root,
        )
        from ai_kiwoom_gateway.capture.windows_target_context import (
            WindowsTargetContextError,
            observe_windows_target,
        )

        adapters = self.receipt_v2_adapters
        if adapters is None:
            raise AwsKmsProviderError("Receipt v2 adapters are not configured")
        if not isinstance(installation_id, str) or not _ID.fullmatch(installation_id):
            raise AwsKmsProviderError("Receipt v2 installation ID is invalid")
        if not isinstance(filesystem_root_binding, AuthenticatedWindowsRootBinding):
            raise AwsKmsProviderError(
                "independently authenticated Windows filesystem root binding is required"
            )

        def verify_authenticated_windows_root() -> None:
            try:
                if filesystem_root_binding.install_root_id != expected_install_root_id:
                    raise AwsKmsProviderError(
                        "authenticated filesystem root ID differs from Receipt target binding"
                    )
                expected_inventory = dict(expected_inventory_target)
                if (
                    expected_inventory.get("filesystem_identity")
                    != filesystem_root_binding.inventory_filesystem_identity
                ):
                    raise AwsKmsProviderError(
                        "authenticated filesystem identity differs from Inventory target binding"
                    )
                observed_host = observe_windows_target(install_root)
                if dict(expected_target) != observed_host.expected_target:
                    raise AwsKmsProviderError(
                        "Receipt v2 Python/ABI/platform target differs from the running Writer"
                    )
                for key, value in observed_host.expected_inventory_target.items():
                    if key == "filesystem_identity":
                        continue
                    if expected_inventory.get(key) != value:
                        raise AwsKmsProviderError(
                            f"Receipt v2 host inventory target differs from running Writer: {key}"
                        )
                observed_root = verify_windows_install_root(
                    install_root, filesystem_root_binding.acl_policy
                )
                if not identity_matches(
                    filesystem_root_binding.expected_identity,
                    observed_root.identity,
                ):
                    raise AwsKmsProviderError(
                        "Windows install-root volume/file identity differs from authenticated bootstrap"
                    )
            except AwsKmsProviderError:
                raise
            except (WindowsTargetContextError, Exception) as exc:
                raise AwsKmsProviderError(
                    "Receipt v2 Windows filesystem identity/ACL verification failed closed"
                ) from exc

        def verify_before_provider_load() -> None:
            # First check is before any Receipt/Trust/Inventory source is read.
            verify_authenticated_windows_root()
            raw = adapters.receipt_source.read_receipt_v2(installation_id)
            receipt = load_receipt_v2(raw)
            verify_receipt_v2(
                receipt,
                trust_bundle_verifier=adapters.trust_bundle_verifier,
                ras_verifier=adapters.ras_verifier,
                provider_policy=provider_policy,
                install_root=install_root,
                expected_deployment_id=deployment_id,
                expected_environment_id=environment_id,
                expected_target=expected_target,
                expected_installation_id=installation_id,
                expected_target_id=target_id,
                expected_install_root_id=expected_install_root_id,
                expected_inventory_target=expected_inventory_target,
                state=adapters.sequence_state,
                trust_root_id=trust_root_id,
                inventory_source=adapters.inventory_source,
                commit_state=True,
            )

        return load_manifest_signer_provider(
            policy=provider_policy,
            receipt_version=2,
            receipt_v2_verifier=verify_before_provider_load,
            # Re-check after Entry Point metadata validation and immediately
            # before EntryPoint.load(); never rely on the earlier path observation.
            receipt_v2_preload_guard=verify_authenticated_windows_root,
        )

    def load_manifest_signer_provider(self, *, policy: Any, installation_context: Any):
        """Load the unique approved Provider using this deployment bundle's Receipt adapters."""
        from ai_kiwoom_gateway.capture.manifest_signing import load_manifest_signer_provider

        if self.receipt_v2_adapters is not None:
            raise AwsKmsProviderError(
                "Receipt v1 Provider loading is disabled in a Receipt v2 Writer composition"
            )
        if self.receipt_adapters is None:
            raise AwsKmsProviderError("Receipt v1 adapters are not configured in this Writer composition")
        return load_manifest_signer_provider(
            policy=policy,
            installation_context=installation_context,
            receipt_source=self.receipt_adapters.receipt_source,
            receipt_trust=self.receipt_adapters.receipt_trust,
            installation_state=self.receipt_adapters.installation_state,
        )

    def resolve_manifest_signer(self, provider: Any):
        """Resolve the Provider signer against this bundle's independent Manifest trust."""
        from ai_kiwoom_gateway.capture.manifest_signing import resolve_manifest_signer

        return resolve_manifest_signer(
            provider,
            trust_registry=self.manifest_trust_registry,
        )


def create_writer_composition(
    *,
    receipt_version: int = 1,
    trust_root_id: str | None = None,
    trust_root_key_id: str | None = None,
    trust_root_public_key: bytes | None = None,
    trust_root_public_key_sha256: str | None = None,
    trust_bundle_public_key_decoder: Callable[[str], bytes] | None = None,
) -> WriterComposition:
    """Compose only the selected Writer Receipt path; no runtime is started."""
    from .factory import create_provider

    if isinstance(receipt_version, bool) or receipt_version not in (1, 2):
        raise AwsKmsProviderError("unsupported Writer Receipt version")

    trust_values = (
        trust_root_id, trust_root_key_id, trust_root_public_key,
        trust_root_public_key_sha256, trust_bundle_public_key_decoder,
    )
    if receipt_version == 1:
        if any(value is not None for value in trust_values):
            raise AwsKmsProviderError(
                "Trust Bundle bootstrap inputs are valid only for Receipt v2"
            )
        receipt_v2_adapters = None
        receipt_adapters = create_writer_receipt_verification_adapters()
    else:
        if any(value is None for value in trust_values):
            raise AwsKmsProviderError(
                "all pinned Trust Bundle bootstrap inputs are required for Receipt v2"
            )
        receipt_v2_adapters = create_writer_receipt_v2_adapters(
            trust_root_id=trust_root_id,
            trust_root_key_id=trust_root_key_id,
            trust_root_public_key=trust_root_public_key,
            trust_root_public_key_sha256=trust_root_public_key_sha256,
            trust_bundle_public_key_decoder=trust_bundle_public_key_decoder,
        )
        receipt_adapters = None

    return WriterComposition(
        manifest_signer_provider_factory=create_provider,
        manifest_trust_registry=create_writer_manifest_trust_registry(),
        receipt_adapters=receipt_adapters,
        receipt_v2_adapters=receipt_v2_adapters,
    )
