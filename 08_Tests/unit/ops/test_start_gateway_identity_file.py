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
def test_running_adapter_status_gate_is_before_consumer_lifecycle():
    source = LAUNCHER.read_text(encoding="utf-8-sig")
    gate = source.index('if ($adapterState.State -eq "RUNNING")')
    status_query = source.index('Invoke-LocalJson ($adapterBase + "/status")', gate)
    consumer = source.index('$consumerState = Get-ManagedProcessState $paths "consumer"')
    assert gate < status_query < consumer
    assert 'SourceInstallationId' in source[gate:consumer]
    assert 'refusing Consumer launch' in source[gate:consumer]


def test_identity_is_not_exported_through_process_environment():
    source = LAUNCHER.read_text(encoding="utf-8-sig")
    assert '$env:AIKG_SOURCE_INSTALLATION_ID' not in source
    assert '$args += @("--source-installation-id", $parsedSourceInstallationId.ToString("D"))' in source


def test_running_adapter_status_failures_are_fail_closed():
    source = LAUNCHER.read_text(encoding="utf-8-sig")
    gate = source[source.index('if ($adapterState.State -eq "RUNNING")'):]
    gate = gate[:gate.index('if ($adapterState.State -ne "RUNNING"')]
    assert 'if ($null -eq $adapterStatusResult -or' in gate
    assert 'SourceInstallationId' in gate
    assert '[Guid]::TryParse($reportedSourceInstallationId' in gate
    assert '$reportedGuid -ne $parsedSourceInstallationId' in gate
def test_powershell_identity_and_running_adapter_fail_closed_in_isolation(tmp_path):
    import hashlib
    import json
    import shutil
    import subprocess
    import uuid

    import pytest

    powershell = shutil.which("powershell.exe")
    if not powershell:
        pytest.skip("Windows PowerShell is unavailable")

    common = (ROOT / "10_Ops" / "scripts" / "Ops.Common.ps1").read_text(encoding="utf-8-sig")
    launcher = LAUNCHER.read_text(encoding="utf-8-sig")

    identity_start = launcher.index('$identityPath = Join-Path')
    identity_end = launcher.index('$repo = Get-OpsRepoRoot', identity_start)
    identity_block = launcher[identity_start:identity_end]

    gate_start = launcher.index('if ($adapterState.State -eq "RUNNING")')
    gate_end = launcher.index('if ($adapterState.State -ne "RUNNING"', gate_start)
    gate_block = launcher[gate_start:gate_end]

    helper_start = common.index('function Invoke-LocalJson')
    helper_end = common.index('\nfunction ', helper_start + 1)
    helper_block = common[helper_start:helper_end]

    def run_ps(script, local_appdata):
        env = dict(__import__("os").environ)
        env["LOCALAPPDATA"] = str(local_appdata)
        result = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, text=True, timeout=15, env=env
        )
        assert result.returncode == 0, (
            f"PowerShell isolation test failed ({result.returncode})\n"
            f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )

    # IdentityFile validation: every invalid fixture must stop before launch.
    valid_id = str(uuid.uuid4())
    valid_record = {
        "schema_version": "1.0",
        "purpose": "AI-Kiwoom-Gateway Adapter SourceInstallationId",
        "fingerprint_algorithm": "SHA-256",
        "source_installation_id": valid_id,
        "source_installation_id_sha256": hashlib.sha256(
            valid_id.encode("utf-8")
        ).hexdigest().upper(),
        "status": "PROVISIONED_NOT_APPLIED",
    }

    identity_cases = ["missing", "json", "guid", "sha256", "status"]
    for case in identity_cases:
        local = tmp_path / ("identity-" + case)
        identity_dir = local / "AI-Kiwoom-Gateway" / "operator-identity"
        identity_dir.mkdir(parents=True)

        record = dict(valid_record)
        if case == "json":
            (identity_dir / "source-installation-id.json").write_text(
                "{invalid-json", encoding="utf-8"
            )
        elif case != "missing":
            if case == "guid":
                record["source_installation_id"] = "not-a-guid"
            elif case == "sha256":
                record["source_installation_id_sha256"] = "0" * 64
            elif case == "status":
                record["status"] = "APPLIED"
            (identity_dir / "source-installation-id.json").write_text(
                json.dumps(record), encoding="utf-8"
            )

        script = (
            "$ErrorActionPreference='Stop'\n"
            "$global:adapterLaunches=0; $global:consumerLaunches=0\n"
            "try {\n"
            "  & {\n" + identity_block + "\n"
            "    $global:adapterLaunches++; $global:consumerLaunches++\n"
            "  }\n"
            "  exit 91\n"
            "} catch {\n"
            "  if ($global:adapterLaunches -ne 0 -or "
            "$global:consumerLaunches -ne 0) { exit 92 }\n"
            "  exit 0\n"
            "}\n"
        )
        run_ps(script, local)

    # Extracted production helper + production RUNNING gate; no real HTTP calls.
    for scenario in ["mismatch", "missing-field", "query-failure", "timeout"]:
        reported_id = str(uuid.uuid4()) if scenario == "mismatch" else valid_id
        if scenario == "missing-field":
            mock_response = "[pscustomobject]@{ Other='value' }"
        else:
            mock_response = (
                "[pscustomobject]@{ SourceInstallationId='"
                + reported_id + "' }"
            )

        mock_http = (
            "function Invoke-RestMethod {\n"
            "  param($Uri,$Method,$TimeoutSec)\n"
            f"  if ('{scenario}' -eq 'query-failure') "
            "{ throw 'connection refused' }\n"
            f"  if ('{scenario}' -eq 'timeout') "
            "{ throw 'operation timed out' }\n"
            f"  return {mock_response}\n"
            "}\n"
        )

        script = (
            "$ErrorActionPreference='Stop'\n"
            f"$parsedSourceInstallationId=[Guid]'{valid_id}'\n"
            "$adapterState=[pscustomobject]@{State='RUNNING'}\n"
            "$config=[pscustomobject]@{adapter=[pscustomobject]@{"
            "bind_host='127.0.0.1';port=18765;enabled=$true}}\n"
            "$global:adapterLaunches=0; $global:consumerLaunches=0\n"
            + mock_http + helper_block + "\n"
            "try {\n"
            "  & {\n" + gate_block + "\n"
            "    $global:consumerLaunches++\n"
            "  }\n"
            "  exit 91\n"
            "} catch {\n"
            "  if ($global:adapterLaunches -ne 0 -or "
            "$global:consumerLaunches -ne 0) { exit 92 }\n"
            "  exit 0\n"
            "}\n"
        )
        run_ps(script, tmp_path)

def test_manager_identity_fingerprint_accepts_canonical_uppercase_and_rejects_mismatch(tmp_path):
    import hashlib
    import shutil
    import subprocess
    import uuid

    import pytest

    powershell = shutil.which("powershell.exe")
    if not powershell:
        pytest.skip("Windows PowerShell is unavailable")

    manager = (
        ROOT / "10_Ops" / "scripts" / "manage_storage_ingestion_host.ps1"
    ).read_text(encoding="utf-8-sig")
    # The Manager accepts the canonical uppercase fingerprint and rejects a mismatched digest.
    start = manager.index("$identityHash = [Security.Cryptography.SHA256]::Create()")
    end = manager.index("$sourceIdentity = [string]$adapter.SourceIdentity", start)
    validation_block = manager[start:end]

    installation_id = str(uuid.uuid4())
    canonical = hashlib.sha256(installation_id.encode("utf-8")).hexdigest().upper()
    mismatch = ("0" if canonical[0] != "0" else "1") + canonical[1:]

    def run_validation(expected_fingerprint):
        script = (
            "$ErrorActionPreference = 'Stop'\n"
            f"$installationId = '{installation_id}'\n"
            "$ownerIdentity = [pscustomobject]@{ "
            f"source_installation_id_sha256 = '{expected_fingerprint}' "
            "}\n"
            + validation_block
            + "Write-Output 'FINGERPRINT_ACCEPTED'\n"
        )
        return subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                script,
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )

    accepted = run_validation(canonical)
    assert accepted.returncode == 0, (
        f"Canonical uppercase fingerprint must be accepted.\n"
        f"STDOUT:\n{accepted.stdout}\nSTDERR:\n{accepted.stderr}"
    )
    assert "FINGERPRINT_ACCEPTED" in accepted.stdout

    rejected = run_validation(mismatch)
    assert rejected.returncode != 0
    assert "Owner IdentityFile fingerprint mismatch." in rejected.stderr
