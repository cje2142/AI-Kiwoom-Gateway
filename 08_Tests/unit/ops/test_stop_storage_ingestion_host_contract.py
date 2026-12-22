from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "10_Ops" / "scripts" / "stop_storage_ingestion_host.ps1"


def _source() -> str:
    return SCRIPT.read_text(encoding="utf-8-sig")


def _powershell() -> str | None:
    return shutil.which("pwsh") or shutil.which("powershell")


def _invoke_contract(image_path: str) -> subprocess.CompletedProcess[str]:
    executable = _powershell()
    if executable is None:
        pytest.skip("PowerShell is not installed on this test host")
    # Dot-source only the function definitions; the script body is guarded by
    # the caller's explicit extraction below, so no SCM or service cmdlet runs.
    source = _source()
    marker = "$ErrorActionPreference = 'Stop'"
    function_start = source.index("function Get-StorageHostScmImagePathContract")
    function_end = source.index("\n$repo =", function_start)
    function_text = source[function_start:function_end]
    escaped = image_path.replace("'", "''")
    command = (
        "$ErrorActionPreference='Stop'; "
        + function_text
        + "; try { $r = Get-StorageHostScmImagePathContract -ImagePath '"
        + escaped
        + "'; $r | ConvertTo-Json -Compress } catch { "
        + " [Console]::Error.WriteLine($_.Exception.Message); exit 17 }"
    )
    return subprocess.run(
        [executable, "-NoProfile", "-NonInteractive", "-Command", command],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )


def test_stop_script_uses_strict_imagepath_contract_before_stop_service() -> None:
    source = _source()
    assert "function Get-StorageHostScmImagePathContract" in source
    assert "Get-StorageHostScmImagePathContract -ImagePath $imagePath" in source
    assert "$imageContract.ActivationPath" in source
    assert "$imageContract.ActivationSha256" in source
    assert "Get-FileHash" in source
    assert "SHA-256 does not match the SCM pin" in source
    assert source.index("$imageContract = Get-StorageHostScmImagePathContract") < source.index("Stop-Service")


def test_stop_script_rejects_missing_or_reparse_activation_file() -> None:
    source = _source()
    assert "pinned activation file is missing" in source
    assert "activation file cannot be a reparse point" in source
    assert source.index("Test-Path -LiteralPath $activationPath") < source.index("Stop-Service")
    assert source.index("ReparsePoint") < source.index("Stop-Service")


@pytest.mark.parametrize(
    "image_path",
    [
        r'"C:\\Python312\\python.exe" -I "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "a" * 64,
        r'"C:\\Python312\\python.exe" -3 -I "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file D:\\Runtime\\activation.json --activation-sha256 ' + "b" * 64,
    ],
)
def test_strict_imagepath_contract_accepts_reviewed_argument_shape(image_path: str) -> None:
    result = _invoke_contract(image_path)
    assert result.returncode == 0, result.stderr
    assert '"ActivationSha256"' in result.stdout


@pytest.mark.parametrize(
    "image_path",
    [
        # Wrong executable / shell wrapper.
        r'cmd.exe /c python.exe "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "a" * 64,
        # EntryPoint as a substring or a path with a different filename.
        r'"C:\\Python312\\python.exe" "D:\\Gateway\\prefix-storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "a" * 64,
        # Missing Activation file value.
        r'"C:\\Python312\\python.exe" "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file --activation-sha256 ' + "a" * 64,
        # Missing hash switch/value.
        r'"C:\\Python312\\python.exe" "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json"',
        r'"C:\\Python312\\python.exe" "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256',
        # Duplicate activation switches or values.
        r'"C:\\Python312\\python.exe" "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-file "D:\\Runtime\\other.json" --activation-sha256 ' + "a" * 64,
        r'"C:\\Python312\\python.exe" "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "a" * 64 + " --activation-sha256 " + "b" * 64,
        # Bad digest and unapproved trailing argument.
        r'"C:\\Python312\\python.exe" "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "z" * 64,
        r'"C:\\Python312\\python.exe" "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "a" * 64 + " --apply",
        # Repeated/unknown interpreter flags.
        r'"C:\\Python312\\python.exe" -I -I "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "a" * 64,
        r'"C:\\Python312\\python.exe" -X dev "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "a" * 64,
        # Unterminated quote and quote-adjacent token.
        r'"C:\\Python312\\python.exe "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "a" * 64,
        r'"C:\\Python312\\python.exe"junk "D:\\Gateway\\storage_host_service_entrypoint.py" --activation-file "D:\\Runtime\\activation.json" --activation-sha256 ' + "a" * 64,
    ],
)
def test_strict_imagepath_contract_rejects_malformed_or_unapproved_arguments(image_path: str) -> None:
    result = _invoke_contract(image_path)
    assert result.returncode == 17
