from __future__ import annotations

import hashlib
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "10_Ops" / "scripts"
SCRIPT = SCRIPTS / "stop_storage_ingestion_host.ps1"
MODULE = SCRIPTS / "storage_host_scm_contract.ps1"
START_SCRIPT = SCRIPTS / "start_storage_ingestion_host.ps1"
STATUS_SCRIPT = SCRIPTS / "status_storage_ingestion_host.ps1"

TEST_PYTHON = r"C:\Python312\python.exe"
TEST_REPOSITORY = r"D:\Gateway"
TEST_ENTRYPOINT = TEST_REPOSITORY + r"\04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py"
TEST_ACTIVATION = r"D:\Runtime\activation.json"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def _powershell() -> str | None:
    return shutil.which("pwsh") or shutil.which("powershell")


def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _valid_image_path() -> str:
    return (
        f'"{TEST_PYTHON}" "{TEST_ENTRYPOINT}" '
        f'--activation-file "{TEST_ACTIVATION}" '
        + "--activation-sha256 "
        + "a" * 64
        + f' --repository-root "{TEST_REPOSITORY}"'
    )


def _invoke_powershell_helpers(statements: str) -> subprocess.CompletedProcess[str]:
    executable = _powershell()
    if executable is None:
        pytest.skip("PowerShell is not installed on this test host")
    function_text = MODULE.read_text(encoding="utf-8-sig")
    command = (
        "$ErrorActionPreference='Stop'; "
        + function_text
        + "; try { "
        + statements
        + "; exit 0 } catch { "
        + "[Console]::Error.WriteLine($_.Exception.Message); exit 17 }"
    )
    return subprocess.run(
        [executable, "-NoProfile", "-NonInteractive", "-Command", command],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )


def _invoke_contract(image_path: str) -> subprocess.CompletedProcess[str]:
    statement = (
        "$r = Get-StorageHostScmImagePathContract -ImagePath "
        + _ps_quote(image_path)
        + " -RepositoryRoot "
        + _ps_quote(TEST_REPOSITORY)
        + " -ExpectedPythonPath "
        + _ps_quote(TEST_PYTHON)
        + " -ExpectedActivationPath "
        + _ps_quote(TEST_ACTIVATION)
        + "; $r | ConvertTo-Json -Compress | Write-Output"
    )
    return _invoke_powershell_helpers(statement)


def _invoke_activation_pin(path: Path, digest: str) -> subprocess.CompletedProcess[str]:
    statement = (
        "Get-StorageHostActivationPin -ActivationPath "
        + _ps_quote(str(path))
        + " -ExpectedSha256 "
        + _ps_quote(digest)
        + " | Out-Null"
    )
    return _invoke_powershell_helpers(statement)


def test_stop_script_has_no_powershell_parse_errors() -> None:
    executable = _powershell()
    if executable is None:
        pytest.skip("PowerShell is not installed on this test host")
    script_paths = [SCRIPT, START_SCRIPT, STATUS_SCRIPT, MODULE]
    for script in script_paths:
        script_path = str(script).replace("'", "''")
        command = (
            "$tokens=$null; $errors=$null; "
            + "[System.Management.Automation.Language.Parser]::ParseFile('"
            + script_path
            + "',[ref]$tokens,[ref]$errors) | Out-Null; "
            + "if($errors.Count -gt 0){ "
            + "$errors | ForEach-Object { [Console]::Error.WriteLine($_.Message) }; exit 18 }"
        )
        result = subprocess.run(
            [executable, "-NoProfile", "-NonInteractive", "-Command", command],
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert result.returncode == 0, f"{script.name}: {result.stderr}"


def test_stop_script_uses_strict_contract_and_all_guards_before_stop_service() -> None:
    source = _source()
    body = source[source.index("Assert-StorageHostServiceAccount -StartName ([string]$serviceDetails.StartName)"): ]
    assert ". $contractModule" in source
    assert "function Get-StorageHostScmImagePathContract" not in source
    assert "function Assert-StorageHostServiceAccount" not in source
    assert "function Get-StorageHostActivationPin" not in source
    assert "Activation file SHA-256 does not match the SCM pin." in MODULE.read_text(encoding="utf-8-sig")
    assert "Assert-StorageHostServiceAccount -StartName ([string]$serviceDetails.StartName)" in body
    assert "Get-StorageHostScmImagePathContract -ImagePath $imagePath -RepositoryRoot $repo" in body
    assert "Get-StorageHostActivationPin -ActivationPath $imageContract.ActivationPath" in body
    assert "$activationMatch" not in source
    assert "approved Python runtime must be a regular non-reparse file." in body
    assert "reviewed EntryPoint must be a regular non-reparse file." in body
    assert body.index("Assert-StorageHostServiceAccount") < body.index("Stop-Service")
    assert body.index("Get-StorageHostScmImagePathContract") < body.index("Stop-Service")
    assert body.index("Get-StorageHostActivationPin") < body.index("Stop-Service")


def test_stop_script_has_only_one_named_service_stop_call() -> None:
    source = _source()
    assert source.count("Stop-Service -InputObject $service -ErrorAction Stop") == 1
    assert "process_scan_performed = $false" in source
    assert "process_termination_performed = $false" in source


def test_service_account_helper_accepts_only_local_service() -> None:
    accepted = _invoke_powershell_helpers(
        "Assert-StorageHostServiceAccount -StartName 'NT AUTHORITY\\LocalService'"
    )
    assert accepted.returncode == 0, accepted.stderr

    for account in ("LocalSystem", "NT AUTHORITY\\NetworkService", "Administrator", ""):
        rejected = _invoke_powershell_helpers(
            "Assert-StorageHostServiceAccount -StartName " + _ps_quote(account)
        )
        assert rejected.returncode == 17


def test_activation_pin_helper_accepts_matching_regular_file(tmp_path: Path) -> None:
    activation = tmp_path / "activation.json"
    content = b'{"enabled":true,"execution_enabled":false}'
    activation.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()

    result = _invoke_activation_pin(activation, digest)
    assert result.returncode == 0, result.stderr


def test_activation_pin_helper_rejects_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing-activation.json"
    result = _invoke_activation_pin(missing, "a" * 64)
    assert result.returncode == 17


def test_activation_pin_helper_rejects_hash_mismatch(tmp_path: Path) -> None:
    activation = tmp_path / "activation.json"
    activation.write_bytes(b"approved activation payload")
    result = _invoke_activation_pin(activation, "0" * 64)
    assert result.returncode == 17


def test_activation_pin_helper_rejects_reparse_file(tmp_path: Path) -> None:
    target = tmp_path / "activation-target.json"
    target.write_bytes(b"approved activation payload")
    link = tmp_path / "activation-link.json"
    try:
        link.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"Windows symlink creation is unavailable on this test host: {exc}")

    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    result = _invoke_activation_pin(link, digest)
    assert result.returncode == 17


def test_strict_imagepath_contract_accepts_exact_reviewed_command() -> None:
    result = _invoke_contract(_valid_image_path())
    assert result.returncode == 0, result.stderr
    assert '"ActivationSha256"' in result.stdout
    assert '"TokenCount":8' in result.stdout


@pytest.mark.parametrize(
    "image_path",
    [
        # Wrong executable or shell wrapper.
        _valid_image_path().replace(TEST_PYTHON, r"C:\Other\python.exe"),
        _valid_image_path().replace(TEST_PYTHON, r"C:\Windows\System32\cmd.exe"),
        # Wrong EntryPoint path.
        _valid_image_path().replace(TEST_ENTRYPOINT, r"D:\Gateway\prefix-storage_host_service_entrypoint.py"),
        _valid_image_path().replace(TEST_ENTRYPOINT, r"D:\OtherRepo\04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py"),
        # Missing, duplicated, or reordered switches/values.
        _valid_image_path().replace('--activation-file "', "--activation-file --activation-file "),
        _valid_image_path().replace('--activation-file "' + TEST_ACTIVATION + '"', "--activation-file"),
        _valid_image_path().replace("--activation-sha256 " + "a" * 64, "--activation-sha256"),
        _valid_image_path().replace("--activation-sha256", "--activation-sha256 --activation-sha256"),
        _valid_image_path().replace("--repository-root", "--activation-file"),
        _valid_image_path().replace(' --repository-root "' + TEST_REPOSITORY + '"', ""),
        _valid_image_path().replace(' --repository-root "' + TEST_REPOSITORY + '"', ' --repository-root "' + TEST_REPOSITORY + '" --repository-root "' + TEST_REPOSITORY + '"'),
        # Additional arguments must not be silently accepted.
        _valid_image_path() + " --apply",
        # Wrong Activation path, hash, or repository binding.
        _valid_image_path().replace(TEST_ACTIVATION, r"D:\Other\activation.json"),
        _valid_image_path().replace("a" * 64, "z" * 64),
        _valid_image_path().replace("a" * 64, "A" * 64),
        _valid_image_path().replace(
            '--repository-root "' + TEST_REPOSITORY + '"',
            r'--repository-root "D:\WrongRoot"',
        ),
        # SCM builder always quotes path arguments; reject unquoted forms.
        _valid_image_path().replace('"' + TEST_PYTHON + '"', TEST_PYTHON),
        _valid_image_path().replace('"' + TEST_ENTRYPOINT + '"', TEST_ENTRYPOINT),
        _valid_image_path().replace('"' + TEST_ACTIVATION + '"', TEST_ACTIVATION),
        _valid_image_path().replace('"' + TEST_REPOSITORY + '"', TEST_REPOSITORY),
        # Malformed quoting.
        _valid_image_path().replace('"' + TEST_PYTHON + '"', '"' + TEST_PYTHON),
    ],
)
def test_strict_imagepath_contract_rejects_malformed_or_unapproved_arguments(image_path: str) -> None:
    result = _invoke_contract(image_path)
    assert result.returncode == 17


def test_start_and_status_use_shared_contract_without_private_regex_parsers() -> None:
    start = START_SCRIPT.read_text(encoding="utf-8-sig")
    status = STATUS_SCRIPT.read_text(encoding="utf-8-sig")
    for source in (start, status):
        assert ". $contractModule" in source
        assert "Get-StorageHostScmImagePathContract" in source
        assert "Get-StorageHostActivationPin" in source
        assert "Assert-StorageHostActivationContract" in source
        assert "[regex]::Match" not in source
    assert "Start-Service -InputObject $service" in start
    assert "Stop-Service" not in start
    assert "Start-Service" not in status
    assert "activationValid = $true" in status


def _valid_activation() -> dict[str, object]:
    return {
        "enabled": True,
        "activation_authorized": True,
        "mode": "OPENAPI_FUTURES_READ_ONLY",
        "repository_root": TEST_REPOSITORY,
        "service_name": "AIKiwoomStorageHost",
        "service_identity": "NT AUTHORITY\\LOCAL SERVICE",
        "source_identity": "installation-id/stream-epoch-id",
        "read_only": True,
        "network_start_allowed": True,
        "live_subscription_allowed": True,
        "execution_enabled": False,
        "orders_authorized": False,
        "market_capture_enabled": False,
        "auto_start": False,
    }


def _invoke_activation_contract(activation: dict[str, object]) -> subprocess.CompletedProcess[str]:
    import json

    statement = (
        "$a = ConvertFrom-Json -InputObject "
        + _ps_quote(json.dumps(activation))
        + "; Assert-StorageHostActivationContract -Activation $a -RepositoryRoot "
        + _ps_quote(TEST_REPOSITORY)
        + " -ServiceName 'AIKiwoomStorageHost'"
    )
    return _invoke_powershell_helpers(statement)


def test_shared_activation_contract_accepts_exact_read_only_record() -> None:
    result = _invoke_activation_contract(_valid_activation())
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "mutation",
    [
        lambda data: data.pop("enabled"),
        lambda data: data.pop("source_identity"),
        lambda data: data.update(enabled="true"),
        lambda data: data.update(execution_enabled=0),
        lambda data: data.update(orders_authorized=True),
        lambda data: data.update(market_capture_enabled=True),
        lambda data: data.update(auto_start=True),
        lambda data: data.update(read_only=False),
        lambda data: data.update(network_start_allowed=False),
        lambda data: data.update(mode="OPENAPI_STOCK"),
        lambda data: data.update(repository_root=r"D:\\WrongRoot"),
        lambda data: data.update(service_identity="NT AUTHORITY\\LocalSystem"),
        lambda data: data.update(source_identity=""),
    ],
)
def test_shared_activation_contract_rejects_missing_wrongly_typed_or_unsafe_values(mutation) -> None:
    activation = _valid_activation()
    mutation(activation)
    result = _invoke_activation_contract(activation)
    assert result.returncode == 17
