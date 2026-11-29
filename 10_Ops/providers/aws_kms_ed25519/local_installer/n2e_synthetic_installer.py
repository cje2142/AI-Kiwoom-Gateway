"""Local-only synthetic Installer prototype for N2-E Provider artifacts.

This module deliberately STOPS BEFORE package installation or execution. It:
1. accepts an already-staged Wheel from the caller;
2. validates release/policy/lock approvals through an injected verifier contract;
3. copies the exact approved Wheel bytes into a transaction-owned staging folder;
4. invokes the existing prepare_provider_installation() Wheel/Receipt contract against that staged file;
5. verifies the copied bytes match both the pre-copy digest and signed Receipt;
6. emits a non-secret, machine-readable local receipt of the preparation result.

No pip invocation, importlib Entry Point loading, AWS client, credential access,
operational database, Gateway/Writer/Consumer process, or production path is used.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tempfile
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from ai_kiwoom_gateway.capture.provider_provenance import (
    PreparedProviderInstallation,
    ProviderArtifactPolicy,
    ProviderInstallationContext,
    ProviderInstallationRequest,
    ProviderInstallationReceiptIssuer,
    ProviderProvenanceError,
    prepare_provider_installation,
)

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_STAGING_PREFIX = "n2e-synthetic-installer-"


class SyntheticInstallerError(RuntimeError):
    """Synthetic Installer refused an unsafe or inconsistent artifact."""


class ReleaseApprovalVerifier(Protocol):
    """Injected local verifier; production roots/keys are deliberately absent."""

    def verify(
        self,
        wheel_path: Path,
        *,
        expected_sha256: str,
        policy: ProviderArtifactPolicy,
        dependency_lock_sha256: str,
        source_id: str,
        build_commit: str,
    ) -> bool: ...


@dataclass(frozen=True, slots=True)
class SyntheticInstallerRequest:
    wheel_path: Path
    approved_sha256: str
    dependency_lock_sha256: str
    source_id: str
    build_id: str
    build_commit: str
    transaction_id: str


@dataclass(frozen=True, slots=True)
class SyntheticInstallResult:
    transaction_id: str
    state: str
    original_filename: str
    staged_path: str
    wheel_sha256: str
    receipt_id: str
    receipt_payload_sha256: str
    prepared_at: str
    installation_performed: bool
    entry_point_loaded: bool
    provider_executed: bool


class LocalSyntheticInstaller:
    """Prepare a transaction-owned local Wheel handoff; never install it."""

    def __init__(
        self,
        *,
        policy: ProviderArtifactPolicy,
        context: ProviderInstallationContext,
        release_verifier: ReleaseApprovalVerifier,
        receipt_issuer: ProviderInstallationReceiptIssuer,
        staging_root: Path,
    ) -> None:
        self._policy = policy
        self._context = context
        self._release_verifier = release_verifier
        self._receipt_issuer = receipt_issuer
        self._staging_root = Path(staging_root).resolve()
        temp_root = Path(tempfile.gettempdir()).resolve()
        try:
            self._staging_root.relative_to(temp_root)
        except ValueError as exc:
            raise SyntheticInstallerError(
                "staging root must remain under the current user's temp directory"
            ) from exc
        if self._staging_root == temp_root:
            raise SyntheticInstallerError("staging root must be a dedicated child directory")

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        try:
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError as exc:
            raise SyntheticInstallerError("artifact could not be read") from exc
        return digest.hexdigest()

    @staticmethod
    def _validate_request(request: SyntheticInstallerRequest) -> None:
        if not isinstance(request, SyntheticInstallerRequest):
            raise SyntheticInstallerError("typed Installer request is required")
        if (
            not isinstance(request.approved_sha256, str)
            or _SHA256.fullmatch(request.approved_sha256) is None
        ):
            raise SyntheticInstallerError("approved Wheel SHA-256 is invalid")
        if (
            not isinstance(request.dependency_lock_sha256, str)
            or _SHA256.fullmatch(request.dependency_lock_sha256) is None
        ):
            raise SyntheticInstallerError("dependency-lock SHA-256 is invalid")
        for name, value in (
            ("source_id", request.source_id),
            ("build_id", request.build_id),
            ("transaction_id", request.transaction_id),
        ):
            if not isinstance(value, str) or not _SAFE_ID.fullmatch(value):
                raise SyntheticInstallerError(f"{name} is invalid")
        if (
            not isinstance(request.build_commit, str)
            or not re.fullmatch(r"[0-9a-f]{40}", request.build_commit)
        ):
            raise SyntheticInstallerError("build_commit must be a 40-character lowercase SHA")

    def prepare(
        self,
        request: SyntheticInstallerRequest,
        *,
        receipt_request: ProviderInstallationRequest,
    ) -> SyntheticInstallResult:
        self._validate_request(request)
        if not isinstance(receipt_request, ProviderInstallationRequest):
            raise SyntheticInstallerError("typed Receipt request is required")
        if (
            receipt_request.build_id != request.build_id
            or receipt_request.build_commit != request.build_commit
            or receipt_request.dependency_lock_sha256 != request.dependency_lock_sha256
            or receipt_request.source_id != request.source_id
        ):
            raise SyntheticInstallerError("Receipt build/source/lock claims differ from Installer approval")

        source = Path(request.wheel_path).resolve(strict=True)
        if not source.is_file() or source.suffix.lower() != ".whl":
            raise SyntheticInstallerError("source must be an existing Wheel file")

        # Verify that the exact source bytes match the separately approved digest
        # before any Receipt request or copy is attempted.
        source_hash = self._sha256(source)
        if source_hash != request.approved_sha256:
            raise SyntheticInstallerError("source Wheel digest does not match approval")

        if request.dependency_lock_sha256 != self._context.dependency_lock_sha256:
            raise SyntheticInstallerError("dependency lock does not match runtime context")
        if request.source_id != self._context.source_id:
            raise SyntheticInstallerError("source identity does not match runtime context")

        try:
            approved = self._release_verifier.verify(
                source,
                expected_sha256=request.approved_sha256,
                policy=self._policy,
                dependency_lock_sha256=request.dependency_lock_sha256,
                source_id=request.source_id,
                build_commit=request.build_commit,
            )
        except Exception as exc:
            raise SyntheticInstallerError("release/policy approval verifier failed") from exc
        if approved is not True:
            raise SyntheticInstallerError("release/policy approval was not accepted")

        # Validate the destination before asking the issuer to sign or publish.
        self._staging_root.mkdir(parents=True, exist_ok=True)
        if not self._staging_root.is_dir():
            raise SyntheticInstallerError("staging root is not a directory")
        transaction_dir = self._staging_root / f"{_STAGING_PREFIX}{request.transaction_id}"
        if transaction_dir.exists():
            raise SyntheticInstallerError("transaction staging directory already exists")

        # Copy first, then verify the source did not change during the copy.
        # Receipt signing occurs only after the destination bytes are verified.
        transaction_dir.mkdir(mode=0o700)
        staged = transaction_dir / source.name
        temp_copy = transaction_dir / f".{source.name}.{uuid.uuid4().hex}.partial"
        try:
            # Copy bytes without invoking pip or extracting/running the Wheel.
            with source.open("rb") as src, temp_copy.open("xb") as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
                dst.flush()
                os.fsync(dst.fileno())
            copied_hash = self._sha256(temp_copy)
            if copied_hash != source_hash:
                raise SyntheticInstallerError("staged Wheel bytes differ from approved source")
            if self._sha256(source) != source_hash:
                raise SyntheticInstallerError("source Wheel changed during staging copy")

            # Atomically promote the verified copy within the transaction folder
            # before asking the Receipt issuer to sign or publish it.
            os.replace(temp_copy, staged)
            if self._sha256(staged) != copied_hash:
                raise SyntheticInstallerError("promoted staged Wheel changed before Receipt issuance")

            # Reuse Gateway Wheel/Receipt contract against the final staged path.
            try:
                prepared: PreparedProviderInstallation = prepare_provider_installation(
                    staged,
                    policy=self._policy,
                    context=self._context,
                    request=receipt_request,
                    issuer=self._receipt_issuer,
                )
            except ProviderProvenanceError as exc:
                raise SyntheticInstallerError("Provider Wheel/Receipt preparation failed") from exc

            if prepared.wheel_sha256 != copied_hash:
                raise SyntheticInstallerError("Receipt-preparation digest differs from staged bytes")
            if prepared.receipt.payload.get("wheel_sha256") != copied_hash:
                raise SyntheticInstallerError("Receipt payload is not bound to staged Wheel bytes")

            payload_bytes = json.dumps(
                prepared.receipt.payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
            receipt_digest = hashlib.sha256(payload_bytes).hexdigest()

            result = SyntheticInstallResult(
                transaction_id=request.transaction_id,
                state="PREPARED_NOT_INSTALLED",
                original_filename=source.name,
                staged_path=str(staged),
                wheel_sha256=copied_hash,
                receipt_id=str(prepared.receipt.payload["receipt_id"]),
                receipt_payload_sha256=receipt_digest,
                prepared_at=datetime.now(timezone.utc).isoformat(),
                installation_performed=False,
                entry_point_loaded=False,
                provider_executed=False,
            )
            manifest = transaction_dir / "preparation_manifest.json"
            manifest.write_text(
                json.dumps(asdict(result), ensure_ascii=False, sort_keys=True, indent=2)
                + "\n",
                encoding="utf-8",
            )
            # Final re-read catches accidental or external replacement before
            # returning the prepared transaction to the caller.
            if self._sha256(staged) != source_hash:
                raise SyntheticInstallerError("staged Wheel changed before handoff")
            return result
        except Exception:
            # Keep failed transaction directory for forensic review. Remove only
            # the temporary partial file owned by this transaction.
            try:
                temp_copy.unlink(missing_ok=True)
            except OSError:
                pass
            raise


class FakeReleaseApprovalVerifier:
    """Test-only approval verifier: deterministic allowlist, no trust root."""

    def verify(
        self,
        wheel_path: Path,
        *,
        expected_sha256: str,
        policy: ProviderArtifactPolicy,
        dependency_lock_sha256: str,
        source_id: str,
        build_commit: str,
    ) -> bool:
        del policy, dependency_lock_sha256, source_id, build_commit
        return LocalSyntheticInstaller._sha256(wheel_path) == expected_sha256
