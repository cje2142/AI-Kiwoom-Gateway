from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
POLICY = ROOT / "10_Ops" / "config" / "retention_archive_policy_v0.1.json"
SCRIPT = ROOT / "10_Ops" / "scripts" / "inventory_validation_evidence.ps1"
DOC = ROOT / "01_Docs" / "RETENTION_ARCHIVE_POLICY_v0.1.md"


def _policy() -> dict:
    return json.loads(POLICY.read_text(encoding="utf-8-sig"))


def test_retention_apply_remains_off_by_default() -> None:
    policy = _policy()
    assert policy["retention_apply_default"] is False
    assert policy["retention_days"] == 7
    assert policy["apply_requires_operator_approval"] is True
    assert policy["apply_requires_gateway_stopped"] is True
    assert policy["apply_requires_dry_run_review"] is True
    assert policy["apply_requires_security_audit_pass"] is True


def test_validation_evidence_is_never_auto_deleted() -> None:
    policy = _policy()
    assert policy["validation_automatic_deletion_allowed"] is False
    assert policy["validation_archive_mode"] == "INVENTORY_ONLY"
    assert policy["validation_archive_delete_source_after_archive"] is False


def test_archive_requires_manifest_and_verification() -> None:
    policy = _policy()
    assert policy["validation_archive_requires_checksum_manifest"] is True
    assert policy["validation_archive_requires_source_preserved_until_verify"] is True
    assert policy["validation_archive_requires_destination_verify"] is True
    assert policy["archive_transport_configured"] is False
    assert policy["archive_destination_configured"] is False


def test_inventory_tool_is_non_destructive() -> None:
    source = SCRIPT.read_text(encoding="utf-8-sig")
    assert 'Get-FileHash' in source
    assert '"SHA256"' in source
    assert "production_data_modified = $false" in source
    assert "Remove-Item" not in source
    assert "Move-Item" not in source
    assert "Copy-Item" not in source


def test_policy_doc_separates_runtime_cleanup_from_validation_archive() -> None:
    doc = DOC.read_text(encoding="utf-8-sig")
    assert "short-lived runtime cleanup" in doc
    assert "long-lived validation evidence preservation" in doc
    assert "automatic deletion: prohibited" in doc
    assert "Keep Production Apply OFF." in doc
