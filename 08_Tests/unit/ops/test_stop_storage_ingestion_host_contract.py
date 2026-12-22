from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "stop_storage_ingestion_host.ps1"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def test_stop_script_checks_reviewed_entrypoint_before_stop_service() -> None:
    source = _source()
    assert r"storage_host_service_entrypoint\.py" in source
    assert "--activation-file" in source
    assert "--activation-sha256" in source
    assert "Get-FileHash" in source
    assert "SHA-256 does not match the SCM pin" in source
    assert source.index("$activationMatch.Success") < source.index("Stop-Service")


def test_stop_script_rejects_missing_or_reparse_activation_file() -> None:
    source = _source()
    assert "pinned activation file is missing" in source
    assert "activation file cannot be a reparse point" in source
    assert source.index("Test-Path -LiteralPath $activationPath") < source.index("Stop-Service")
    assert source.index("ReparsePoint") < source.index("Stop-Service")
