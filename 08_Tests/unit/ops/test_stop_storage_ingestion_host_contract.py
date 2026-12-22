from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "stop_storage_ingestion_host.ps1"

TEST_PYTHON = r"C:\Python312\python.exe"
TEST_REPOSITORY = r"D:\Gateway"
TEST_ENTRYPOINT = TEST_REPOSITORY + r"\04_Core\src\ai_kiwoom_gateway\runtime\storage_host_service_entrypoint.py"
TEST_ACTIVATION = r"D:\Runtime\activation.json"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def _powershell() -> str | None:
    return shutil.which("pwsh") or shutil.which("powershell")


def _valid_image_path() -> str:
    return (
        f'"{TEST_PYTHON}" "{TEST_ENTRYPOINT}" '
        f'--activation-file "{TEST_ACTIVATION}" '
        + "--activation-sha256 "
        + "a" * 64
        + f' --repository-root "{TEST_REPOSITORY}"'
    )


def _invoke_contract(image_path: str) -> subprocess.CompletedProcess[str]:
    executable = _powershell()
    if executable is None:
        pytest.skip("PowerShell is not installed on this test host")
    source = _source()
    function_start = source.index("function Get-StorageHostScmImagePathContract")
    function_end = source.index("\n$repo = [IO.Path]::GetFullPath($RepositoryRoot)", function_start)
    function_text = source[function_start:function_end]
    escaped = image_path.replace("'", "''")
    command = (
        "$ErrorActionPreference='Stop'; "
        + function_text
        + "; try { $r = Get-StorageHostScmImagePathContract "
        + "-ImagePath '"
        + escaped
        + "' -RepositoryRoot '"
        + TEST_REPOSITORY
        + "' -ExpectedPythonPath '"
        + TEST_PYTHON
        + "' -ExpectedActivationPath '"
        + TEST_ACTIVATION
        + "'; $r | ConvertTo-Json -Compress } catch { "
        + "[Console]::Error.WriteLine($_.Exception.Message); exit 17 }"
    )
    return subprocess.run(
        [executable, "-NoProfile", "-NonInteractive", "-Command", command],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )


def test_stop_script_has_no_powershell_parse_errors() -> None:
    executable = _powershell()
    if executable is None:
        pytest.skip("PowerShell is not installed on this test host")
    script_path = str(SCRIPT).replace("'", "''")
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
    assert result.returncode == 0, result.stderr


def test_stop_script_uses_strict_imagepath_contract_before_stop_service() -> None:
    source = _source()
    body_start = source.index("    $imagePath = [string]$serviceDetails.PathName")
    body = source[body_start:]
    assert "function Get-StorageHostScmImagePathContract" in source
    assert "Get-StorageHostScmImagePathContract -ImagePath $imagePath -RepositoryRoot $repo" in body
    assert "$imageContract.ActivationPath" in body
    assert "$imageContract.ActivationSha256" in body
    assert "$activationMatch" not in body
    assert "Get-FileHash" in body
    assert "SHA-256 does not match the SCM pin" in body
    assert body.index("Get-StorageHostScmImagePathContract") < body.index("Stop-Service")


def test_stop_script_rejects_missing_or_reparse_activation_file() -> None:
    source = _source()
    body = source[source.index("    $imagePath = [string]$serviceDetails.PathName"):]
    assert "pinned activation file is missing" in body
    assert "activation file cannot be a reparse point" in body
    assert body.index("Test-Path -LiteralPath $activationPath") < body.index("Stop-Service")
    assert body.index("ReparsePoint") < body.index("Stop-Service")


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
            '--repository-root "D:\WrongRoot"',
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
