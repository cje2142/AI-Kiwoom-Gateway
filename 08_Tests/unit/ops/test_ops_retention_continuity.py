from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "10_Ops" / "scripts"
CONFIG = ROOT / "10_Ops" / "config" / "ops_config_v0.1.json"


def _read(name: str) -> str:
    return (SCRIPTS / name).read_text(encoding="utf-8-sig")


def test_retention_policy_is_allowlist_and_protects_validation() -> None:
    source = _read("Retention.Common.ps1")
    assert 'top.Equals("validation"' in source
    assert '"VALIDATION_EVIDENCE_LONG_TERM"' in source
    assert 'top.Equals("raw"' in source
    assert 'top.Equals("ops"' in source
    assert 'top.StartsWith("shadow_"' in source
    assert '"UNAPPROVED_RETENTION_ROOT"' in source


def test_retention_policy_protects_identity_and_state() -> None:
    source = _read("Retention.Common.ps1")
    assert '$second -in @("pids", "state")' in source
    assert '"OPS_IDENTITY_STATE"' in source


def test_cleanup_requires_explicit_enable_and_stopped_gateway() -> None:
    source = _read("cleanup_runtime_data.ps1")
    assert "retention_apply_enabled -ne $true" in source
    assert 'throw "Retention deletion is disabled' in source
    assert 'throw "Retention apply requires Gateway overall=STOPPED"' in source
    assert '"ALLOWLIST_RAW_OPS_SHADOW_PROTECT_VALIDATION"' in source
    assert 'unknown_roots_default = "PROTECT"' in source


def test_production_retention_apply_remains_disabled() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    assert config["runtime"]["retention_days"] == 7
    assert config["runtime"]["retention_apply_enabled"] is False


def test_isolated_retention_validation_never_targets_production_root() -> None:
    source = _read("validate_retention_policy.ps1")
    assert '"retention_policy_tests\\' in source
    assert 'production_data_touched = $false' in source
    assert 'raw_old_deleted' in source
    assert 'validation_old_preserved' in source
    assert 'unknown_old_preserved' in source
    assert 'recent_raw_preserved' in source


def test_continuity_checkpoint_preserves_manual_operating_model() -> None:
    source = _read("continuity_checkpoint.ps1")
    for token in (
        "read_only_mode",
        "auto_start_still_disabled",
        "manual_login_preserved",
        "execution_disabled",
        "orders_unauthorized",
        "auto_recovery_disabled",
        "credential_presence_zero",
        "gateway_stopped_after_boot",
        "adapter_port_not_listening",
        "consumer_port_not_listening",
    ):
        assert token in source


def test_continuity_checkpoint_can_require_real_reboot_or_date_change() -> None:
    source = _read("continuity_checkpoint.ps1")
    assert "[switch]$RequireBootChange" in source
    assert "[switch]$RequireDateChange" in source
    assert 'checks["boot_time_changed"]' in source
    assert 'checks["local_date_changed"]' in source
    assert 'if ($verdict -ne "PASS") { exit 1 }' in source
