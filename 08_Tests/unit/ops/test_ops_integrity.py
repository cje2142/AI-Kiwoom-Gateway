from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
BASELINE = ROOT / "10_Ops" / "config" / "ops_integrity_baseline_v0.1.json"
SCRIPT = ROOT / "10_Ops" / "scripts" / "validate_ops_integrity.ps1"


def _baseline() -> dict:
    return json.loads(BASELINE.read_text(encoding="utf-8-sig"))


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def test_integrity_baseline_uses_sha256_and_expected_scope() -> None:
    baseline = _baseline()
    assert baseline["algorithm"] == "SHA256"
    assert len(baseline["files"]) >= 10
    paths = {entry["path"] for entry in baseline["files"]}
    assert "10_Ops/config/ops_config_v0.1.json" in paths
    assert "10_Ops/scripts/start_gateway.ps1" in paths
    assert "10_Ops/scripts/stop_gateway.ps1" in paths
    assert "10_Ops/scripts/status_gateway.ps1" in paths
    assert any(path.endswith("AI.Kiwoom.OpenApi.WindowsAdapter.exe") for path in paths)
    assert any(path.endswith("AI.Kiwoom.OpenApi.WindowsAdapter.dll") for path in paths)
    assert any(path.endswith("KHOpenApi.NET.dll") for path in paths)
    assert any(path.endswith("AI.Kiwoom.OpenApi.WindowsAdapter.deps.json") for path in paths)
    assert any(path.endswith("AI.Kiwoom.OpenApi.WindowsAdapter.runtimeconfig.json") for path in paths)


def test_integrity_validator_is_observation_only() -> None:
    source = _source()
    for token in (
        "values_emitted = $false",
        "action_performed = $false",
        "process_control_performed = $false",
        "network_changed = $false",
        "execution_used = $false",
        "orders_used = $false",
    ):
        assert token in source
    assert "Start-Process" not in source
    assert "Stop-Process" not in source


def test_integrity_validator_fail_closes_on_missing_or_mismatch() -> None:
    source = _source()
    assert "$missingCount -eq 0" in source
    assert "$hashMismatchCount -eq 0" in source
    assert "$sizeMismatchCount -eq 0" in source
    assert '"PASS"' in source
    assert '"REVIEW_REQUIRED"' in source


def test_integrity_validator_does_not_emit_expected_hashes() -> None:
    source = _source()
    assert "expected_hash" not in source
    assert "actual_hash" not in source
    assert "hash_match" in source
