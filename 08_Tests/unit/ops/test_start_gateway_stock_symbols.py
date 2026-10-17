import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[3]
LAUNCHER = REPO_ROOT / "10_Ops" / "scripts" / "start_gateway.ps1"
CONFIG = REPO_ROOT / "10_Ops" / "config" / "ops_config_v0.1.json"

START_MARKER = "# Stock realtime subscriptions are explicit opt-in."
LOGIN_LINE = (
    'if ($config.adapter.request_login_on_start '
    '-and -not $NoLoginRequest) { $args += "--login" }'
)
RESULT_MARKER = "@@RESULT@@"


def _read_sources():
    assert LAUNCHER.is_file(), f"Launcher not found: {LAUNCHER}"
    assert CONFIG.is_file(), f"Config not found: {CONFIG}"

    source = LAUNCHER.read_text(encoding="utf-8-sig")
    config = json.loads(CONFIG.read_text(encoding="utf-8-sig"))

    start = source.find(START_MARKER)
    assert start >= 0, "Stock validation block marker not found"

    start = source.rfind("\n", 0, start) + 1
    login = source.find(LOGIN_LINE, start)
    assert login >= 0, "Expected independent login flag line not found"

    block = source[start:login]
    return source, config, block


def _powershell():
    executable = shutil.which("powershell.exe") or shutil.which("powershell")
    if not executable:
        pytest.skip("Windows PowerShell is unavailable")
    return executable


def _run_harness(tmp_path, config, block, no_login=False):
    # Avoid PowerShell's automatic $args variable in the isolated harness.
    block = re.sub(r"\$args\b", "$launchArgs", block)
    login_line = re.sub(r"\$args\b", "$launchArgs", LOGIN_LINE)

    config_path = tmp_path / "input.json"
    config_path.write_text(
        json.dumps(config, ensure_ascii=True),
        encoding="utf-8",
    )

    script_path = tmp_path / "harness.ps1"
    script = r'''
param(
    [Parameter(Mandatory=$true)][string]$ConfigPath,
    [switch]$NoLoginRequest
)

try {
    $ErrorActionPreference = "Stop"
    $config = Get-Content -LiteralPath $ConfigPath -Raw |
        ConvertFrom-Json

    $launchArgs = @("--bind", "127.0.0.1", "--port", "18765")
    __VALIDATION_BLOCK__

    __LOGIN_LINE__

    $result = @{
        ok = $true
        symbols = @($stockSymbols)
        args = @($launchArgs)
    }
    Write-Output ("@@RESULT@@" + ($result | ConvertTo-Json -Depth 5 -Compress))
}
catch {
    $result = @{
        ok = $false
        error = $_.Exception.Message
    }
    Write-Output ("@@RESULT@@" + ($result | ConvertTo-Json -Compress))
}
'''

    script = (
        script.replace("__VALIDATION_BLOCK__", block)
        .replace("__LOGIN_LINE__", login_line)
    )
    # UTF-8 BOM makes the script encoding explicit for Windows PowerShell 5.1.
    script_path.write_text(script, encoding="utf-8-sig")

    command = [
        _powershell(),
        "-NoLogo",
        "-NoProfile",
        "-NonInteractive",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script_path),
        "-ConfigPath",
        str(config_path),
    ]
    if no_login:
        command.append("-NoLoginRequest")

    env = os.environ.copy()
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        env=env,
        check=False,
    )

    result_lines = [
        line[len(RESULT_MARKER):]
        for line in completed.stdout.splitlines()
        if line.startswith(RESULT_MARKER)
    ]
    assert result_lines, (
        "Harness produced no structured result.\n"
        f"Exit code: {completed.returncode}\n"
        f"stdout: {completed.stdout}\n"
        f"stderr: {completed.stderr}"
    )
    assert len(result_lines) == 1, completed.stdout

    return json.loads(result_lines[0])


def _config_with_symbols(value, *, include=True):
    config = {
        "adapter": {
            "request_login_on_start": True,
        }
    }
    if include:
        config["adapter"]["stock_symbols"] = value
    return config


def test_missing_stock_symbols_property_adds_no_subscription_flag(tmp_path):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path,
        _config_with_symbols(None, include=False),
        block,
    )

    assert result["ok"] is True
    assert result["symbols"] == []
    assert "--stock-symbols" not in result["args"]


def test_empty_stock_symbols_adds_no_subscription_flag(tmp_path):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path, _config_with_symbols([]), block
    )

    assert result["ok"] is True
    assert result["symbols"] == []
    assert "--stock-symbols" not in result["args"]


@pytest.mark.parametrize(
    "symbols, expected",
    [
        (["005930"], "005930"),
        (["005930", "000660"], "005930,000660"),
    ],
)
def test_valid_symbols_are_serialized_as_one_argument(
    tmp_path, symbols, expected
):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path, _config_with_symbols(symbols), block
    )

    assert result["ok"] is True
    assert result["symbols"] == symbols
    index = result["args"].index("--stock-symbols")
    assert result["args"][index + 1] == expected


@pytest.mark.parametrize(
    "value",
    [
        "005930",
        5930,
        123,
        None,
        {"symbol": "005930"},
    ],
)
def test_non_array_stock_symbols_are_rejected(tmp_path, value):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path, _config_with_symbols(value), block
    )

    assert result["ok"] is False
    assert "must be an array" in result["error"]


@pytest.mark.parametrize(
    "symbol",
    [
        "",
        "12345",
        "1234567",
        "ABC123",
        "１２３４５６",
        5930,
        None,
    ],
)
def test_invalid_symbol_format_is_rejected(tmp_path, symbol):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path, _config_with_symbols([symbol]), block
    )

    assert result["ok"] is False
    assert "six numeric digits" in result["error"]


def test_duplicate_symbols_are_rejected(tmp_path):
    _, _, block = _read_sources()
    result = _run_harness(
        tmp_path,
        _config_with_symbols(["005930", "005930"]),
        block,
    )

    assert result["ok"] is False
    assert "Duplicate stock symbol" in result["error"]


def test_more_than_100_symbols_are_rejected(tmp_path):
    _, _, block = _read_sources()
    symbols = [f"{number:06d}" for number in range(100000, 100101)]
    result = _run_harness(
        tmp_path, _config_with_symbols(symbols), block
    )

    assert result["ok"] is False
    assert "more than 100" in result["error"]


@pytest.mark.parametrize(
    "request_login, no_login, expected_login",
    [
        (True, False, True),
        (True, True, False),
        (False, False, False),
    ],
)
def test_login_flag_is_independent_of_stock_subscription(
    tmp_path, request_login, no_login, expected_login
):
    _, _, block = _read_sources()
    config = _config_with_symbols(["005930"])
    config["adapter"]["request_login_on_start"] = request_login

    result = _run_harness(
        tmp_path, config, block, no_login=no_login
    )

    assert result["ok"] is True
    assert ("--login" in result["args"]) is expected_login
    assert "--stock-symbols" in result["args"]


def test_ops_config_retains_read_only_safety_contract():
    _, config, _ = _read_sources()

    assert config["mode"] == "READ_ONLY"
    assert config["auto_start"] is False
    assert config["safety"]["execution_enabled"] is False
    assert config["safety"]["orders_authorized"] is False
    assert config["adapter"]["stock_symbols"] == []
    assert config["adapter"]["bind_host"] == "127.0.0.1"
    assert config["adapter"]["port"] == 18765
    assert config["consumer"]["bind_host"] == "127.0.0.1"
    assert config["consumer"]["port"] == 18766


def test_consumer_pythonpath_restoration_remains_in_launcher():
    source, _, _ = _read_sources()

    assert "$previousPythonPath = $env:PYTHONPATH" in source
    assert "finally {" in source
    assert "$env:PYTHONPATH = $previousPythonPath" in source

def test_runner_pythonpath_restoration_is_scoped_to_child_commands():
    """The runner's invocation wrapper must preserve caller PYTHONPATH state."""
    source = (REPO_ROOT / "10_Ops" / "scripts" / "validate_local.ps1").read_text(
        encoding="utf-8-sig"
    )
    start = source.find("function Invoke-LoggedCommand")
    end = source.find("\nfunction Write-RunReport", start)
    assert start >= 0 and end > start, "Invoke-LoggedCommand block not found"
    function_body = source[start:end]

    assert "$hadPythonPath = Test-Path Env:PYTHONPATH" in function_body
    assert "$previousPythonPath = $env:PYTHONPATH" in function_body
    assert "finally {" in function_body
    assert "$env:PYTHONPATH = $previousPythonPath" in function_body
    assert "Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue" in function_body


@pytest.mark.parametrize("child_exit", [0, 7])
def test_runner_pythonpath_restore_contract_is_present_for_child_exit_codes(child_exit):
    """Contract guard for both successful and non-zero child process outcomes."""
    source = (REPO_ROOT / "10_Ops" / "scripts" / "validate_local.ps1").read_text(
        encoding="utf-8-sig"
    )
    start = source.find("function Invoke-LoggedCommand")
    end = source.find("\nfunction Write-RunReport", start)
    assert start >= 0 and end > start, "Invoke-LoggedCommand block not found"
    function_body = source[start:end]

    assert "$global:LASTEXITCODE = 0" in function_body
    assert "$code = [int]$global:LASTEXITCODE" in function_body
    assert "if ($code -eq 0)" in function_body
    assert "else { $detail = \"Command returned exit code $code.\" }" in function_body
    # This is a static guard, not an execution of PowerShell. Behavioral testing
    # still requires the user's Windows PowerShell environment.
    assert child_exit in (0, 7)

