from __future__ import annotations

import json

import pytest

from ai_kiwoom_gateway.capture.provider_receipt_v2 import (
    ProviderInstallationReceiptV2Error,
    canonical_receipt_v2_payload,
    load_receipt_v2,
)


def _payload() -> dict:
    digest = "a" * 64
    timestamp = "2026-11-30T10:00:00Z"
    return {
        "schema": "n2e.installation-receipt.v2",
        "receipt_id": "receipt-1",
        "issuer_id": "issuer-1",
        "issued_at": timestamp,
        "approval": {
            "approval_id": "approval-1", "ras_sha256": digest,
            "release_sequence": 1, "trust_bundle_sequence": 1,
        },
        "artifact": {
            "package_name": "example-provider", "package_version": "1.0.0",
            "wheel_sha256": digest, "wheel_size": 10,
            "dependency_lock_sha256": digest,
        },
        "installation": {
            "installation_id": "install-1", "target_id": "target-1",
            "target_context_sha256": digest, "install_sequence": 1,
            "toolchain_sha256": digest,
        },
        "inventory": {
            "schema": "n2e.installed-inventory.v1", "sha256": digest,
            "file_count": 1, "total_bytes": 10,
            "entry_point": {"group": "example", "name": "provider", "value": "pkg:Factory"},
            "generated_at": timestamp,
        },
        "policy": {"policy_id": "policy-1", "revision": 1, "sha256": digest},
        "source": {"source_id": "source-1", "revision": "b" * 40},
        "build": {"build_id": "build-1", "commit": "c" * 40, "provenance_sha256": digest},
        "target": {
            "python_implementation": "CPython", "python_version": "3.12.10",
            "abi": "cp312", "platform": "win_amd64", "install_root_id": "root-1",
        },
        "transaction": {
            "transaction_id": "tx-1", "installer_build_id": "installer-1",
            "toolchain_sha256": digest, "started_at": timestamp,
            "completed_at": timestamp,
        },
        "validity": {"not_before": timestamp, "expires_at": "2026-12-01T10:00:00Z"},
    }


def test_receipt_v2_canonical_payload_is_deterministic() -> None:
    payload = _payload()
    first = canonical_receipt_v2_payload(payload)
    second = canonical_receipt_v2_payload(dict(reversed(list(payload.items()))))
    assert first == second
    assert json.loads(first) == payload


def test_receipt_v2_rejects_unknown_top_level_field() -> None:
    payload = _payload()
    payload["unexpected"] = True
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_unknown_nested_field() -> None:
    payload = _payload()
    payload["approval"]["unexpected"] = "x"
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_duplicate_json_keys() -> None:
    raw = '{"payload":{},"payload":{},"envelope":{"algorithm":"Ed25519","key_id":"k","value":"' + ("A" * 86) + '"}}'
    with pytest.raises(ProviderInstallationReceiptV2Error):
        load_receipt_v2(raw)


def test_receipt_v2_requires_payload_envelope_wire_shape() -> None:
    with pytest.raises(ProviderInstallationReceiptV2Error):
        load_receipt_v2('{"schema":"n2e.installation-receipt.v2"}')


def test_receipt_v2_rejects_toolchain_digest_disagreement() -> None:
    payload = _payload()
    payload["transaction"]["toolchain_sha256"] = "d" * 64
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_naive_timestamp() -> None:
    payload = _payload()
    payload["issued_at"] = "2026-11-30T10:00:00"
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_float_and_boolean_sequence() -> None:
    payload = _payload()
    payload["artifact"]["wheel_size"] = 10.5
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)
    payload = _payload()
    payload["approval"]["release_sequence"] = True
    with pytest.raises(ProviderInstallationReceiptV2Error):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_rejects_malformed_source_revision() -> None:
    payload = _payload()
    payload["source"]["revision"] = "not-a-commit"
    with pytest.raises(ProviderInstallationReceiptV2Error, match="source revision"):
        canonical_receipt_v2_payload(payload)


def test_receipt_v2_requires_source_build_commit_binding() -> None:
    payload = _payload()
    payload["build"]["commit"] = "d" * 40
    with pytest.raises(ProviderInstallationReceiptV2Error, match="source/build"):
        canonical_receipt_v2_payload(payload)
