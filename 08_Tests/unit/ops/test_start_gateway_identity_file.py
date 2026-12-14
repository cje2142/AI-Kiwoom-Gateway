from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LAUNCHER = ROOT / "10_Ops" / "scripts" / "start_gateway.ps1"
BATCH = ROOT / "Start_Kiwoom_Gateway_Login_Final_StatusCheck.bat"


def test_startup_loads_operator_identity_file_and_fails_closed():
    source = LAUNCHER.read_text(encoding="utf-8-sig")
    for token in (
        "operator-identity\\source-installation-id.json",
        'schema_version -cne "1.0"',
        'purpose -cne "AI-Kiwoom-Gateway Adapter SourceInstallationId"',
        'fingerprint_algorithm -cne "SHA-256"',
        "TryParse($sourceInstallationId",
        "source_installation_id_sha256",
        "PROVISIONED_NOT_APPLIED",
        "refusing Adapter launch",
    ):
        assert token in source


def test_adapter_argument_uses_validated_file_identity():
    source = LAUNCHER.read_text(encoding="utf-8-sig")
    assert '$args += @("--source-installation-id", $parsedSourceInstallationId.ToString("D"))' in source
    assert 'GetEnvironmentVariable("AIKG_SOURCE_INSTALLATION_ID")' not in source


def test_identity_value_and_fingerprint_are_not_written_to_logs():
    source = LAUNCHER.read_text(encoding="utf-8-sig")
    assert "Write-OpsLog $paths $sourceInstallationId" not in source
    assert "Write-OpsLog $paths $computedFingerprint" not in source


def test_batch_start_and_recovery_use_shared_gateway_launcher():
    source = BATCH.read_text(encoding="utf-8-sig")
    assert source.count('powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%START_SCRIPT%"') == 1
    assert "start \"Kiwoom OpenAPI Adapter\"" not in source
    assert "ENSURE_SOURCE_INSTALLATION_ID" not in source
